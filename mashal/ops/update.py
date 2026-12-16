"""Signed offline updates, carried to schools on a USB stick.

The district hub builds and signs an update bundle; a school hub installs it only if it is
signed by a key listed in MASHAL_HOME/keys/*.pub. Every install keeps the previous release and
a backup taken just before, so one command rolls it back.

Bundle (`mashal-update-<version>.mup`, a tar file):

    manifest.json   {"format", "product", "version", "created", "payload_sha256",
                     "payload_bytes", "notes"}
    manifest.sig    {"key": <public key hex>, "sig": <Ed25519 signature of manifest.json, hex>}
    payload.tar.gz  the release folder (app code, wheels, content packs, optional bin/migrate)

Only manifest.json is signed; it pins the payload by SHA-256, so the payload is covered too.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from . import ed25519
from .backup import backup
from .config import OpsError, Paths, now, read_state, write_state

FORMAT = 1
PRODUCT = "mashal"
SUFFIX = ".mup"


# ---- keys -----------------------------------------------------------------------------------


def keygen(out: Path) -> tuple[Path, Path]:
    """Make a signing key for a district hub. The .key file is secret; the .pub goes on every
    school hub (MASHAL_HOME/keys/)."""
    out = Path(out)
    if out.exists():
        raise OpsError(f"{out} exists already; refusing to overwrite a signing key.")
    secret = ed25519.generate_secret()
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(secret.hex() + "\n")
    pub = out.with_suffix(".pub")
    pub.write_text(ed25519.public_key(secret).hex() + "\n")
    return out, pub


def _read_hex(path: Path, size: int) -> bytes:
    try:
        b = bytes.fromhex(Path(path).read_text().strip())
    except (OSError, ValueError) as exc:
        raise OpsError(f"{path} is not a key file.") from exc
    if len(b) != size:
        raise OpsError(f"{path} is not a key file.")
    return b


def trusted_keys(p: Paths) -> dict[str, bytes]:
    if not p.keys.is_dir():
        return {}
    return {f.name: _read_hex(f, 32) for f in sorted(p.keys.glob("*.pub"))}


# ---- versions ---------------------------------------------------------------------------------


def parse_version(v: str) -> tuple[int, ...]:
    try:
        parts = tuple(int(x) for x in v.split("."))
    except ValueError as exc:
        raise OpsError(f"Bad version {v!r}: use numbers like 1.4.0") from exc
    if not parts or len(parts) > 4:
        raise OpsError(f"Bad version {v!r}: use numbers like 1.4.0")
    return parts


def current_version(p: Paths) -> str | None:
    if not p.current.is_symlink():
        return None
    return Path(os.readlink(p.current)).name


# ---- build (district hub) ---------------------------------------------------------------------


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(source: Path, version: str, key: Path, out_dir: Path, notes: str = "") -> Path:
    source, out_dir = Path(source), Path(out_dir)
    parse_version(version)
    if not source.is_dir():
        raise OpsError(f"{source} is not a folder.")
    secret = _read_hex(key, 32)
    out = out_dir / f"{PRODUCT}-update-{version}{SUFFIX}"
    with tempfile.TemporaryDirectory(prefix="mashal-build-") as tmp:
        payload = Path(tmp) / "payload.tar.gz"
        with tarfile.open(payload, "w:gz") as tar:
            for f in sorted(source.rglob("*")):
                if f.is_symlink():
                    raise OpsError(f"Links are not allowed in an update: {f}")
                tar.add(f, arcname=f.relative_to(source).as_posix(), recursive=False)
        manifest = json.dumps(
            {
                "format": FORMAT,
                "product": PRODUCT,
                "version": version,
                "created": now().isoformat(timespec="seconds"),
                "payload_sha256": _sha256(payload),
                "payload_bytes": payload.stat().st_size,
                "notes": notes,
            },
            indent=2,
            ensure_ascii=False,
        ).encode()
        sig = json.dumps(
            {"key": ed25519.public_key(secret).hex(), "sig": ed25519.sign(secret, manifest).hex()}
        ).encode()
        part = out.with_name(out.name + ".part")
        with tarfile.open(part, "w") as tar:
            for name, data in (("manifest.json", manifest), ("manifest.sig", sig)):
                info = tarfile.TarInfo(name)
                info.size, info.mtime = len(data), int(now().timestamp())
                tar.addfile(info, io.BytesIO(data))
            tar.add(payload, arcname="payload.tar.gz")
        part.replace(out)
    return out


# ---- verify and install (school hub) ------------------------------------------------------------


def _member_bytes(tar: tarfile.TarFile, name: str, limit: int = 1 << 20) -> bytes:
    try:
        m = tar.getmember(name)
    except KeyError as exc:
        raise OpsError(f"The update has no {name}.") from exc
    if not m.isfile() or m.size > limit:
        raise OpsError(f"The update's {name} is not valid.")
    f = tar.extractfile(m)
    if f is None:
        raise OpsError("The update is not valid.")
    return f.read()


def verify(p: Paths, bundle: Path) -> dict:
    """Check the signature and payload checksum. Returns the manifest; raises OpsError if
    anything is wrong. Nothing on the hub changes."""
    keys = trusted_keys(p)
    if not keys:
        raise OpsError(f"No trusted district keys in {p.keys}; cannot check any update.")
    try:
        with tarfile.open(bundle, "r") as tar:
            raw = _member_bytes(tar, "manifest.json")
            sig = json.loads(_member_bytes(tar, "manifest.sig"))
            signer = next((n for n, k in keys.items() if k.hex() == sig.get("key")), None)
            if signer is None:
                raise OpsError("The update is signed by a key this hub does not trust.")
            if not ed25519.verify(keys[signer], raw, bytes.fromhex(sig.get("sig", ""))):
                raise OpsError("The update's signature is wrong. Do not install it.")
            manifest = json.loads(raw)
            payload = tar.extractfile(tar.getmember("payload.tar.gz"))
            if payload is None:
                raise OpsError("The update is not valid.")
            h = hashlib.sha256()
            for chunk in iter(lambda: payload.read(1 << 20), b""):
                h.update(chunk)
    except (tarfile.TarError, ValueError, KeyError) as exc:
        raise OpsError(f"{Path(bundle).name} is not a readable update ({exc}).") from exc
    if manifest.get("format") != FORMAT or manifest.get("product") != PRODUCT:
        raise OpsError("This file is not a Masha'l update.")
    if h.hexdigest() != manifest["payload_sha256"]:
        raise OpsError("The update is damaged: its contents do not match the signed checksum.")
    parse_version(manifest["version"])
    manifest["signed_by"] = signer
    return manifest


def build_venv(release: Path) -> None:
    """A release carries wheels/, not a virtual environment (those cannot be moved between
    folders). Build release/venv from the wheels, offline, with this hub's Python."""
    wheels = release / "wheels"
    if not wheels.is_dir() or (release / "venv").exists():
        return
    python = getattr(sys, "_base_executable", None) or sys.executable
    steps = [
        [python, "-m", "venv", str(release / "venv")],
        [
            str(release / "venv" / "bin" / "python"),
            "-m",
            "pip",
            "install",
            "--quiet",
            "--no-index",
            "--find-links",
            str(wheels),
            "mashal",
        ],
    ]
    for cmd in steps:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)  # noqa: S603
        if r.returncode != 0:
            shutil.rmtree(release / "venv", ignore_errors=True)
            raise OpsError(
                f"Could not install the update's packages: {(r.stderr or r.stdout)[-500:]}"
            )


def _run_migrate(release: Path, p: Paths) -> None:
    migrate = release / "bin" / "migrate"
    if not migrate.exists():
        return
    env = {
        **os.environ,
        "MASHAL_HOME": str(p.home),
        "MASHAL_DATA_DIR": str(p.data),
        "MASHAL_DATABASE_URL": f"sqlite:///{p.db}",
    }
    r = subprocess.run(  # noqa: S603 - inside the signed, checked release
        [str(migrate)], cwd=release, env=env, capture_output=True, text=True, timeout=1800
    )
    if r.returncode != 0:
        raise OpsError(f"The update's database step failed: {(r.stderr or r.stdout)[-500:]}")


def _point_current(p: Paths, release: Path) -> None:
    tmp = p.home / ".current.new"
    if tmp.is_symlink() or tmp.exists():
        tmp.unlink()
    tmp.symlink_to(release.relative_to(p.home))
    os.replace(tmp, p.current)  # atomic on the same filesystem


def install(p: Paths, bundle: Path, allow_older: bool = False) -> dict:
    """Verify, back up, unpack, migrate and switch to the new release. Stop the app first.

    The bundle is copied onto the hub first, and the signature is checked on that copy, the
    same bytes that are unpacked. Checking the file on the stick and then reading it again
    would let a doctored stick (or a swap in between) install something nobody signed."""
    p.releases.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".incoming-", dir=p.releases) as tmp:
        copy = Path(tmp) / Path(bundle).name
        shutil.copyfile(bundle, copy)
        return _install_checked(p, copy, allow_older)


def _install_checked(p: Paths, bundle: Path, allow_older: bool) -> dict:
    manifest = verify(p, bundle)
    version = manifest["version"]
    previous = current_version(p)
    if previous and not allow_older and parse_version(version) <= parse_version(previous):
        raise OpsError(
            f"The hub already runs {previous}; this update is {version}. "
            "Use rollback to go back a version."
        )
    p.releases.mkdir(parents=True, exist_ok=True)
    target = p.releases / version
    safety = None
    if p.db.exists():
        p.local_backups.mkdir(parents=True, exist_ok=True)
        safety = backup(
            p, p.local_backups, keep=0, hub=f"before-{version}", record_as="safety_backup"
        ).file
    with tempfile.TemporaryDirectory(prefix=".unpack-", dir=p.releases) as tmp:
        staging = Path(tmp) / version
        with tarfile.open(bundle, "r") as outer:
            payload = outer.extractfile(outer.getmember("payload.tar.gz"))
            if payload is None:
                raise OpsError("The update is not valid.")
            with tarfile.open(fileobj=payload, mode="r:gz") as inner:
                inner.extractall(staging, filter="data")
        if target.exists():
            shutil.rmtree(target)
        os.replace(staging, target)
    build_venv(target)  # fails before any data is touched
    try:
        _run_migrate(target, p)
    except OpsError:
        if safety is not None:
            from .backup import restore

            restore(p, safety, allow_unencrypted=True)  # made by this hub a moment ago
        raise
    _point_current(p, target)
    record = {
        "ok": True,
        "version": version,
        "previous": previous,
        "signed_by": manifest["signed_by"],
        "safety_backup": str(safety) if safety else None,
    }
    write_state(p, "update", record)
    return record


def rollback(p: Paths, with_data: bool = False) -> dict:
    """Go back to the release that ran before the last update. With with_data, also restore
    the backup taken just before that update (everything since is lost)."""
    last = read_state(p, "update")
    if not last or not last.get("previous"):
        raise OpsError("There is no earlier release to roll back to.")
    prev = p.releases / last["previous"]
    if not prev.is_dir():
        raise OpsError(f"The earlier release {last['previous']} is no longer on this hub.")
    if with_data:
        if not last.get("safety_backup") or not Path(last["safety_backup"]).exists():
            raise OpsError("The backup taken before the update is missing; code only rolled back.")
        from .backup import restore

        restore(p, Path(last["safety_backup"]), allow_unencrypted=True)  # this hub's own
    _point_current(p, prev)
    record = {
        "ok": True,
        "version": last["previous"],
        "previous": last["version"],
        "rolled_back": True,
        "with_data": with_data,
        "safety_backup": None,
    }
    write_state(p, "update", record)
    return record


def find(folder: Path) -> list[Path]:
    return sorted(Path(folder).glob(f"{PRODUCT}-update-*{SUFFIX}"))
