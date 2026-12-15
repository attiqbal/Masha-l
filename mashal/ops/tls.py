"""Optional HTTPS on the school Wi-Fi, with a certificate authority that only this hub has.

Why: browsers only let a page keep working offline (a service worker and its cache) when it
was loaded over HTTPS. A school hub has no public domain name, so it cannot get a public
certificate. Instead each hub makes its own small certificate authority (CA), and each tablet
is told once to trust it (docs/operations/HTTPS.md).

To limit the harm if a hub is stolen, the CA is name-constrained: it can only vouch for this
hub's own names (<host>, <host>.local, mashal.local) and private network addresses. It cannot
be used to impersonate any website on the internet.

    mashal-ops tls init [--ip 192.168.4.1 ...]   make the CA and the hub's certificate
    mashal-ops tls renew                         a new hub certificate from the same CA
    mashal-ops tls show                          the CA fingerprint to check on each tablet

Files in MASHAL_HOME/tls/: ca.key (secret, 0600), ca.crt (given to tablets), server.key,
server.crt. Uses the `openssl` command (LibreSSL on macOS, OpenSSL on Linux).
"""

from __future__ import annotations

import hashlib
import ipaddress
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from .config import OpsError, Paths

CA_DAYS = 3650
# Apple accepts at most 825 days for certificates under a user-installed CA.
SERVER_DAYS = 800
PRIVATE_NETS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")
SHARED_NAME = "mashal.local"


def _openssl() -> str:
    exe = shutil.which("openssl")
    if not exe:
        raise OpsError("The openssl command is missing; it comes with macOS and Linux.")
    return exe


def _run(*args: str, cwd: Path) -> str:
    r = subprocess.run(  # noqa: S603 - fixed openssl arguments, no shell
        [_openssl(), *args], cwd=cwd, capture_output=True, text=True, timeout=60
    )
    if r.returncode != 0:
        raise OpsError(f"openssl failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def hub_names(hostname: str | None = None) -> list[str]:
    host = (hostname or socket.gethostname()).split(".")[0].lower()
    names = [host, f"{host}.local", SHARED_NAME, "localhost"]
    return list(dict.fromkeys(n for n in names if n))


def detect_ips() -> list[str]:
    """The hub's address on the school network, if any, and 127.0.0.1. Sends nothing."""
    found = {"127.0.0.1"}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # UDP connect picks a route; no packet is sent
        found.add(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    return sorted(ip for ip in found if _private(ip))


def _private(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return any(addr in ipaddress.ip_network(n) for n in PRIVATE_NETS)


def _mask(net: str) -> str:
    n = ipaddress.ip_network(net)
    return f"{n.network_address}/{n.netmask}"


def _ca_config(names: list[str]) -> str:
    permitted = [f"permitted;DNS:{n}" for n in names]
    permitted += [f"permitted;IP:{_mask(n)}" for n in PRIVATE_NETS]
    return "\n".join(
        [
            "[req]",
            "distinguished_name = dn",
            "[dn]",
            "[v3_ca]",
            "basicConstraints = critical, CA:TRUE, pathlen:0",
            "keyUsage = critical, keyCertSign, cRLSign",
            "subjectKeyIdentifier = hash",
            "nameConstraints = critical, " + ", ".join(permitted),
            "",
        ]
    )


def _server_config(names: list[str], ips: list[str]) -> str:
    alts = [f"DNS:{n}" for n in names] + [f"IP:{ip}" for ip in ips]
    return "\n".join(
        [
            "[v3_srv]",
            "basicConstraints = critical, CA:FALSE",
            "keyUsage = critical, digitalSignature, keyEncipherment",
            "extendedKeyUsage = serverAuth",
            "subjectKeyIdentifier = hash",
            "authorityKeyIdentifier = keyid",
            "subjectAltName = " + ", ".join(alts),
            "",
        ]
    )


def _private_file(path: Path) -> None:
    os.chmod(path, 0o600)


def _new_key(path: Path, cwd: Path) -> None:
    _run("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(path), cwd=cwd)
    _private_file(path)


def _issue_server(p: Paths, names: list[str], ips: list[str]) -> None:
    d = p.tls
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        t = Path(tmp)
        _new_key(t / "server.key", t)
        _run(
            "req",
            "-new",
            "-key",
            "server.key",
            "-subj",
            f"/CN={names[0]}",
            "-out",
            "server.csr",
            cwd=t,
        )
        (t / "srv.cnf").write_text(_server_config(names, ips))
        serial = str(secrets.randbits(63))
        _run(
            "x509",
            "-req",
            "-in",
            "server.csr",
            "-CA",
            str(d / "ca.crt"),
            "-CAkey",
            str(d / "ca.key"),
            "-set_serial",
            serial,
            "-days",
            str(SERVER_DAYS),
            "-sha256",
            "-extfile",
            "srv.cnf",
            "-extensions",
            "v3_srv",
            "-out",
            "server.crt",
            cwd=t,
        )
        os.replace(t / "server.key", d / "server.key")
        os.replace(t / "server.crt", d / "server.crt")
    (d / "names.txt").write_text("\n".join(names + ips) + "\n")


def init(
    p: Paths, ips: list[str] | None = None, hostname: str | None = None, force: bool = False
) -> dict:
    """Make the hub's CA and HTTPS certificate. Refuses to replace an existing CA unless
    force=True, because every tablet would have to be set up again."""
    d = p.tls
    if (d / "ca.crt").exists() and not force:
        raise OpsError(
            "This hub already has its certificate authority. Use `tls renew` for a "
            "new hub certificate; replacing the authority means setting up every "
            "tablet again (--force)."
        )
    names = hub_names(hostname)
    ips = sorted(set(ips or detect_ips()) | {"127.0.0.1"})
    for ip in ips:
        if not _private(ip):
            raise OpsError(f"{ip} is not a private network address.")
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        t = Path(tmp)
        _new_key(t / "ca.key", t)
        (t / "ca.cnf").write_text(_ca_config(names))
        _run(
            "req",
            "-x509",
            "-new",
            "-key",
            "ca.key",
            "-sha256",
            "-days",
            str(CA_DAYS),
            "-subj",
            f"/O=Masha'l/CN=Masha'l hub {names[0]}",
            "-config",
            "ca.cnf",
            "-extensions",
            "v3_ca",
            "-out",
            "ca.crt",
            cwd=t,
        )
        os.replace(t / "ca.key", d / "ca.key")
        os.replace(t / "ca.crt", d / "ca.crt")
    os.chmod(d / "ca.crt", 0o644)
    _issue_server(p, names, ips)
    return info(p)


def renew(p: Paths, ips: list[str] | None = None, hostname: str | None = None) -> dict:
    if not (p.tls / "ca.key").exists():
        raise OpsError("No certificate authority on this hub yet. Run `tls init` first.")
    names = hub_names(hostname)
    ips = sorted(set(ips or detect_ips()) | {"127.0.0.1"})
    _issue_server(p, names, ips)
    return info(p)


def _not_after(cert: Path) -> datetime:
    out = _run("x509", "-in", str(cert), "-noout", "-enddate", cwd=cert.parent).strip()
    raw = out.split("=", 1)[1]
    return datetime.strptime(raw, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)


def ca_der(p: Paths) -> bytes:
    pem = (p.tls / "ca.crt").read_text()
    import base64

    body = "".join(line for line in pem.splitlines() if line and not line.startswith("-----"))
    return base64.b64decode(body)


def fingerprint(p: Paths) -> str:
    h = hashlib.sha256(ca_der(p)).hexdigest().upper()
    return ":".join(h[i : i + 2] for i in range(0, len(h), 2))


def enabled(p: Paths) -> bool:
    return all((p.tls / f).exists() for f in ("ca.crt", "server.crt", "server.key"))


def info(p: Paths) -> dict:
    if not enabled(p):
        return {"enabled": False}
    names = (p.tls / "names.txt").read_text().split() if (p.tls / "names.txt").exists() else []
    return {
        "enabled": True,
        "fingerprint": fingerprint(p),
        "ca_expires": _not_after(p.tls / "ca.crt").isoformat(),
        "server_expires": _not_after(p.tls / "server.crt").isoformat(),
        "names": names,
    }


def mobileconfig(p: Paths) -> bytes:
    """An Apple configuration profile that installs the hub CA on an iPad."""
    import plistlib
    import uuid

    host = hub_names()[0]
    payload_id = f"local.mashal.{host}.ca"
    profile = {
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": f"local.mashal.{host}",
        "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{host}.profile.mashal.local")),
        "PayloadDisplayName": f"Masha'l hub {host}",
        "PayloadDescription": "Lets this tablet open the school hub securely, also offline.",
        "PayloadContent": [
            {
                "PayloadType": "com.apple.security.root",
                "PayloadVersion": 1,
                "PayloadIdentifier": payload_id,
                "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{host}.ca.mashal.local")),
                "PayloadDisplayName": f"Masha'l hub {host} certificate authority",
                "PayloadContent": ca_der(p),
            }
        ],
    }
    return plistlib.dumps(profile)
