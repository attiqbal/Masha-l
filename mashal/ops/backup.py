"""Back up the hub to a USB stick, check a backup, and restore one.

A backup is one file, `mashal-backup-<hub>-<UTC time>.tar`, holding:

    manifest.json     what is inside, with a SHA-256 for every file
    mashal.db         a consistent copy of the database (SQLite online backup, so the app can
                      keep running while it is taken)
    media/...         teacher recordings and story audio (pupil reading recordings are left out
                      unless --with-pupil-audio is given; see docs/BACKUP_RESTORE.md)
    deletions.jsonl   ids deleted by the retention job, replayed after a restore

If the hub has a backup key (`mashal-ops backup-key init`), the tar is encrypted before it
reaches the stick and the file is named `.tar.enc` (mashal/security/backup_crypto.py). The
plain tar is only ever written to the hub's own temporary folder.

`restore` never overwrites without a safety copy: the live database is first backed up to
data/backups/, then the restored file replaces it in one rename. The old file is also kept as
mashal.db.before-restore until the next restore.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import socket
import sqlite3
import tarfile
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from mashal.security import backup_crypto

from .config import OpsError, Paths, now, stamp, write_state
from .config import paths as default_paths

FORMAT = 1
PREFIX = "mashal-backup-"
PUPIL_AUDIO_DIR = "pupil_recordings"  # media/pupil_recordings: children's reading recordings


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_db(src: Path, dest: Path) -> None:
    """Copy a live SQLite database consistently with the online backup API."""
    if not src.exists():
        raise OpsError(f"No database at {src}")
    with sqlite3.connect(f"file:{src}?mode=ro", uri=True) as s, sqlite3.connect(dest) as d:
        s.backup(d)
    d.close()
    s.close()


def integrity(db: Path) -> str:
    """'ok' or SQLite's first complaint."""
    try:
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c:
            row = c.execute("PRAGMA integrity_check").fetchone()
        c.close()
        return str(row[0]) if row else "no answer"
    except sqlite3.DatabaseError as exc:
        return f"not a database: {exc}"


def table_counts(db: Path) -> dict[str, int]:
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c:
        names = [
            r[0]
            for r in c.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
        ]
        out = {n: c.execute(f'SELECT count(*) FROM "{n}"').fetchone()[0] for n in names}  # noqa: S608 - names from sqlite_master
    c.close()
    return out


def _media_files(media: Path, with_pupil_audio: bool) -> Iterable[Path]:
    if not media.is_dir():
        return []
    files = []
    for f in sorted(media.rglob("*")):
        if not f.is_file() or f.is_symlink():
            continue
        rel = f.relative_to(media)
        if not with_pupil_audio and rel.parts and rel.parts[0] == PUPIL_AUDIO_DIR:
            continue
        files.append(f)
    return files


def free_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free


@dataclass
class BackupResult:
    file: Path
    bytes: int
    tables: int
    rows: int


def backup(
    p: Paths,
    dest_dir: Path,
    keep: int = 10,
    with_pupil_audio: bool = False,
    hub: str | None = None,
    record_as: str = "backup",
) -> BackupResult:
    """Write a backup file into dest_dir (a USB stick, or data/backups) and keep the newest
    `keep` backups there. record_as names the state file the health page reads: "backup" is
    the operator's USB backup; the nightly and safety copies use other names, because a copy on
    the hub's own disk does not survive losing the hub."""
    dest_dir = Path(dest_dir)
    if not dest_dir.is_dir():
        raise OpsError(f"{dest_dir} is not a folder. Is the USB stick plugged in?")
    hub = hub or socket.gethostname().split(".")[0]
    name = f"{PREFIX}{hub}-{stamp()}.tar"
    with tempfile.TemporaryDirectory(prefix="mashal-bk-") as tmp:
        tmp = Path(tmp)
        db_copy = tmp / "mashal.db"
        snapshot_db(p.db, db_copy)
        check = integrity(db_copy)
        if check != "ok":
            raise OpsError(f"The database copy failed its check ({check}). Nothing was written.")
        counts = table_counts(db_copy)
        members: list[tuple[str, Path]] = [("mashal.db", db_copy)]
        for f in _media_files(p.media, with_pupil_audio):
            members.append((f"media/{f.relative_to(p.media).as_posix()}", f))
        if p.ledger.exists():
            members.append(("deletions.jsonl", p.ledger))
        need = sum(f.stat().st_size for _, f in members) + (1 << 20)
        if free_bytes(dest_dir) < need:
            raise OpsError(f"Not enough space on {dest_dir}: need {need // (1 << 20) + 1} MB.")
        manifest = {
            "format": FORMAT,
            "hub": hub,
            "created": now().isoformat(timespec="seconds"),
            "with_pupil_audio": with_pupil_audio,
            "tables": counts,
            "files": {arc: {"sha256": _sha256(f), "bytes": f.stat().st_size} for arc, f in members},
        }
        key = _backup_key(p.home)
        part = tmp / name if key else dest_dir / (name + ".part")
        with tarfile.open(part, "w") as tar:
            data = json.dumps(manifest, indent=2, ensure_ascii=False).encode()
            info = tarfile.TarInfo("manifest.json")
            info.size, info.mtime = len(data), int(now().timestamp())
            tar.addfile(info, io.BytesIO(data))
            for arc, f in members:
                tar.add(f, arcname=arc, recursive=False)
        if key:
            final = dest_dir / (name + ".enc")
            enc_part = dest_dir / (name + ".enc.part")
            backup_crypto.encrypt_file(part, enc_part, key)
            enc_part.replace(final)
        else:
            with part.open("rb") as fh:
                os.fsync(fh.fileno())
            final = dest_dir / name
            part.replace(final)
    _prune(dest_dir, keep)
    result = BackupResult(final, final.stat().st_size, len(counts), sum(counts.values()))
    write_state(
        p,
        record_as,
        {
            "ok": True,
            "file": str(final),
            "encrypted": key is not None,
            "bytes": result.bytes,
            "tables": result.tables,
            "rows": result.rows,
        },
    )
    return result


def _backup_key(home: Path) -> backup_crypto.BackupKey | None:
    try:
        return backup_crypto.load_key(home)
    except (OSError, ValueError) as exc:
        raise OpsError(f"The hub's backup key cannot be read ({exc}).") from exc


def list_backups(folder: Path) -> list[Path]:
    files = [*Path(folder).glob(f"{PREFIX}*.tar"), *Path(folder).glob(f"{PREFIX}*.tar.enc")]
    return sorted(files, key=lambda f: f.name)


def _prune(folder: Path, keep: int) -> None:
    if keep <= 0:
        return
    for old in list_backups(folder)[:-keep]:
        old.unlink()


def _safe_members(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    out = []
    for m in tar.getmembers():
        parts = Path(m.name).parts
        if m.name.startswith("/") or ".." in parts or not (m.isfile() or m.isdir()):
            raise OpsError(f"The backup holds an unsafe entry ({m.name}); refusing to use it.")
        out.append(m)
    return out


def unpack(file: Path, into: Path, home: Path | None = None) -> dict:
    """Unpack and check every checksum. Returns the manifest. An encrypted backup is first
    decrypted (and authenticated) into a temporary file next to `into`."""
    file = Path(file)
    if file.is_file() and backup_crypto.is_encrypted(file):
        with tempfile.TemporaryDirectory(prefix="mashal-dec-", dir=Path(into).parent) as dtmp:
            plain = Path(dtmp) / "backup.tar"
            try:
                key = backup_crypto.find_key(file, home or default_paths().home)
                backup_crypto.decrypt_file(file, plain, key)
            except backup_crypto.BackupKeyError as exc:
                raise OpsError(str(exc)) from exc
            return _unpack_tar(plain, into, file.name)
    return _unpack_tar(file, into, file.name)


def _unpack_tar(tar_file: Path, into: Path, shown: str) -> dict:
    file = Path(shown)
    try:
        with tarfile.open(tar_file, "r") as tar:
            members = _safe_members(tar)
            tar.extractall(into, members=members, filter="data")
    except tarfile.TarError as exc:
        raise OpsError(f"{file.name} is not a readable backup ({exc}).") from exc
    try:
        manifest = json.loads((into / "manifest.json").read_text())
    except (OSError, ValueError) as exc:
        raise OpsError(f"{file.name} has no readable manifest.") from exc
    if manifest.get("format") != FORMAT:
        raise OpsError(
            f"{file.name} is backup format {manifest.get('format')}, "
            f"this tool reads format {FORMAT}."
        )
    for arc, meta in manifest["files"].items():
        f = into / arc
        if not f.is_file() or _sha256(f) != meta["sha256"]:
            raise OpsError(f"{file.name} is damaged: {arc} does not match its checksum.")
    return manifest


def verify(file: Path, home: Path | None = None) -> dict:
    """Check a backup without touching the hub: checksums, database integrity, row counts."""
    with tempfile.TemporaryDirectory(prefix="mashal-verify-") as tmp:
        tmp = Path(tmp)
        manifest = unpack(Path(file), tmp, home)
        check = integrity(tmp / "mashal.db")
        if check != "ok":
            raise OpsError(f"The database in {Path(file).name} failed its check ({check}).")
        counts = table_counts(tmp / "mashal.db")
        if counts != manifest["tables"]:
            raise OpsError(f"{Path(file).name}: row counts differ from its manifest.")
        return manifest


def restore_test(p: Paths, folder: Path) -> dict:
    """Prove the newest backup in `folder` can be restored, without touching the live data."""
    files = list_backups(folder)
    try:
        if not files:
            raise OpsError(f"No backup found in {folder}.")
        manifest = verify(files[-1], p.home)
    except OpsError as exc:
        write_state(p, "restore_test", {"ok": False, "error": str(exc)})
        raise
    rows = sum(manifest["tables"].values())
    write_state(
        p,
        "restore_test",
        {"ok": True, "file": str(files[-1]), "tables": len(manifest["tables"]), "rows": rows},
    )
    return manifest


def check_restorable(p: Paths, file: Path, allow_unencrypted: bool = False) -> None:
    """A hub with a backup key restores only encrypted backups, unless told otherwise.

    A plain backup has checksums but no key, so anyone can make one: a forged file on a stick
    could add a head teacher with a PIN they know. Plain backups from before the school made its
    key can still be restored with ``--allow-unencrypted``."""
    if allow_unencrypted or _backup_key(p.home) is None:
        return
    if not (Path(file).is_file() and backup_crypto.is_encrypted(file)):
        raise OpsError(
            f"{Path(file).name} is not encrypted, but this hub has a backup key, so anyone could "
            "have made or changed it. If you are sure it is this school's own backup from before "
            "the key was made, restore it with --allow-unencrypted."
        )


def restore(
    p: Paths,
    file: Path,
    replay: Callable[[Paths], int] | None = None,
    allow_unencrypted: bool = False,
) -> dict:
    """Replace the hub's database and media with a backup. The app must be stopped first
    (the CLI does that). Returns the manifest.

    The file is copied onto the hub first and only that copy is checked and unpacked, so a
    USB stick cannot hand over one file to be checked and another to be restored."""
    file = Path(file)
    check_restorable(p, file, allow_unencrypted)
    p.data.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mashal-restore-", dir=p.data) as tmp:
        tmp = Path(tmp)
        copy = tmp / ("incoming" + "".join(file.suffixes[-2:]))
        shutil.copyfile(file, copy)
        check_restorable(p, copy, allow_unencrypted)
        tmp = tmp / "unpacked"
        tmp.mkdir()
        manifest = unpack(copy, tmp, p.home)
        check = integrity(tmp / "mashal.db")
        if check != "ok":
            raise OpsError(f"The database in {file.name} failed its check ({check}).")
        # Safety copy of what is there now, so a wrong restore can itself be undone.
        if p.db.exists():
            p.local_backups.mkdir(parents=True, exist_ok=True)
            backup(p, p.local_backups, keep=0, hub="before-restore", record_as="safety_backup")
            shutil.copy2(p.db, p.db.with_name(p.db.name + ".before-restore"))
        for side in ("-wal", "-shm"):
            stale = p.db.with_name(p.db.name + side)
            if stale.exists():
                stale.unlink()
        p.db.parent.mkdir(parents=True, exist_ok=True)
        os.replace(tmp / "mashal.db", p.db)
        restored_media = tmp / "media"
        if restored_media.is_dir():
            for f in restored_media.rglob("*"):
                if f.is_file():
                    target = p.media / f.relative_to(restored_media)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(f, target)
        # Merge the deletion ledger: ours (newer) plus the backup's.
        old_ledger = tmp / "deletions.jsonl"
        if old_ledger.exists():
            p.state.mkdir(parents=True, exist_ok=True)
            lines = set(old_ledger.read_text().splitlines())
            if p.ledger.exists():
                lines |= set(p.ledger.read_text().splitlines())
            p.ledger.write_text("".join(sorted(x + "\n" for x in lines if x.strip())))
    replayed = replay(p) if replay else 0
    write_state(p, "restore", {"ok": True, "file": str(file), "replayed_deletions": replayed})
    return manifest
