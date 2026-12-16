import plistlib
import shutil
import socket
import ssl
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest

from mashal.ops import health, tls
from mashal.ops.config import OpsError

pytestmark = pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")


@pytest.fixture
def ca(hub):
    tls.init(hub, ips=["192.168.4.1"], hostname="khyber-hub-1")
    return hub


def openssl(*args, cwd):
    return subprocess.run(  # noqa: S603
        ["openssl", *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_init_makes_a_private_key_and_a_valid_chain(ca):
    d = ca.tls
    assert (d / "ca.key").stat().st_mode & 0o077 == 0
    assert (d / "server.key").stat().st_mode & 0o077 == 0
    r = openssl("verify", "-CAfile", "ca.crt", "server.crt", cwd=d)
    assert r.returncode == 0, r.stderr
    text = openssl("x509", "-in", "server.crt", "-noout", "-text", cwd=d).stdout
    for name in (
        "DNS:khyber-hub-1",
        "DNS:khyber-hub-1.local",
        "DNS:mashal.local",
        "IP Address:192.168.4.1",
        "IP Address:127.0.0.1",
    ):
        assert name in text
    info = tls.info(ca)
    days = (datetime.fromisoformat(info["server_expires"]) - datetime.now(UTC)).days
    assert 790 <= days <= 800  # under Apple's 825-day limit
    assert len(info["fingerprint"]) == 95


def test_ca_cannot_vouch_for_internet_sites(ca, tmp_path):
    """Even with the CA key, a certificate for a real website fails name constraints."""
    d = ca.tls
    (tmp_path / "x.cnf").write_text(
        "[v]\nsubjectAltName = DNS:www.google.com\nextendedKeyUsage = serverAuth\n"
    )
    openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "x.key", cwd=tmp_path)
    openssl(
        "req", "-new", "-key", "x.key", "-subj", "/CN=www.google.com", "-out", "x.csr", cwd=tmp_path
    )
    r = openssl(
        "x509",
        "-req",
        "-in",
        "x.csr",
        "-CA",
        str(d / "ca.crt"),
        "-CAkey",
        str(d / "ca.key"),
        "-set_serial",
        "7",
        "-days",
        "10",
        "-extfile",
        "x.cnf",
        "-extensions",
        "v",
        "-out",
        "x.crt",
        cwd=tmp_path,
    )
    assert r.returncode == 0
    v = openssl("verify", "-CAfile", str(d / "ca.crt"), "x.crt", cwd=tmp_path)
    assert v.returncode != 0 and "subtree" in (v.stdout + v.stderr).lower()


def test_init_refuses_to_replace_the_authority(ca):
    fp = tls.fingerprint(ca)
    with pytest.raises(OpsError, match="every\\s+tablet"):
        tls.init(ca)
    tls.renew(ca, ips=["10.0.0.2"], hostname="khyber-hub-1")
    assert tls.fingerprint(ca) == fp  # tablets keep working after a renewal
    assert "10.0.0.2" in (ca.tls / "names.txt").read_text()


def test_public_ips_are_refused(hub):
    with pytest.raises(OpsError, match="private"):
        tls.init(hub, ips=["8.8.8.8"])


def test_apple_profile_carries_the_ca(ca):
    prof = plistlib.loads(tls.mobileconfig(ca))
    (payload,) = prof["PayloadContent"]
    assert payload["PayloadType"] == "com.apple.security.root"
    assert payload["PayloadContent"] == tls.ca_der(ca)


def test_health_warns_before_expiry(ca):
    def https(at):
        return {c["name"]: c for c in health.report(ca, at=at)["checks"]}["HTTPS"]["status"]

    now = datetime.now(UTC)
    assert https(now) == "ok"
    assert https(now + timedelta(days=780)) == "warn"
    assert https(now + timedelta(days=900)) == "fail"


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_real_https_handshake_with_the_hub_ca(ca, tmp_path, monkeypatch):
    """Start the real app over HTTP and HTTPS, and connect as a tablet that trusts the CA."""
    import uvicorn

    from mashal.ops import serve

    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path / "appdata"))
    monkeypatch.setenv("MASHAL_SECRET_KEY", "test")
    http_port, https_port = _free_port(), _free_port()
    cfgs = serve.configs(ca, "127.0.0.1", http_port, https_port)
    assert len(cfgs) == 2
    servers = [uvicorn.Server(c) for c in cfgs]
    for s in servers:
        s.install_signal_handlers = lambda: None
        threading.Thread(target=s.run, daemon=True).start()
    try:
        for _ in range(100):
            if all(s.started for s in servers):
                break
            time.sleep(0.05)
        ctx = ssl.create_default_context(cafile=str(ca.tls / "ca.crt"))
        with socket.create_connection(("127.0.0.1", https_port), timeout=5) as raw:
            with ctx.wrap_socket(raw, server_hostname="mashal.local") as s:
                s.sendall(
                    b"GET /healthz HTTP/1.1\r\nHost: mashal.local\r\nConnection: close\r\n\r\n"
                )
                reply = s.recv(4096).decode()
        assert reply.startswith("HTTP/1.1 200")
        # A tablet that does not trust the hub is refused, not silently accepted.
        with socket.create_connection(("127.0.0.1", https_port), timeout=5) as raw:
            with pytest.raises(ssl.SSLCertVerificationError):
                ssl.create_default_context().wrap_socket(raw, server_hostname="mashal.local")
        # Plain HTTP keeps working, for setting tablets up.
        with socket.create_connection(("127.0.0.1", http_port), timeout=5) as s:
            s.sendall(b"GET /healthz HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
            assert s.recv(4096).startswith(b"HTTP/1.1 200")
    finally:
        for s in servers:
            s.should_exit = True


def test_no_https_without_a_certificate(hub):
    from mashal.ops import serve

    assert len(serve.configs(hub, "127.0.0.1", 8000, 8443)) == 1


def test_enrol_pages(client, tmp_path, monkeypatch, hub):
    monkeypatch.setenv("MASHAL_HOME", str(hub.home))
    assert "nothing to set up" in client.get("/ops/enrol").text
    assert client.get("/ops/ca.crt").status_code == 404
    tls.init(hub, ips=["192.168.4.1"])
    page = client.get("/ops/enrol").text
    assert tls.fingerprint(hub) in page and "/ops/hub.mobileconfig" in page
    r = client.get("/ops/ca.crt")
    assert r.content == tls.ca_der(hub)
    assert r.headers["content-type"] == "application/x-x509-ca-cert"
    r = client.get("/ops/hub.mobileconfig")
    assert plistlib.loads(r.content)["PayloadType"] == "Configuration"
    assert b"PRIVATE KEY" not in r.content
