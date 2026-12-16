import shutil

import pytest

from mashal.ops import mdns, tls


def test_advert_without_https_points_tablets_at_plain_http(hub):
    txt = mdns.txt_records(hub, 8000, 8443)
    assert txt == {"v": "1", "app": "mashal", "ver": txt["ver"], "http": "8000", "path": "/"}
    cmd = mdns.command(hub, system="Darwin", hostname="khyber-hub-1")
    assert cmd[:6] == [
        "/usr/bin/dns-sd",
        "-R",
        "Masha'l khyber-hub-1",
        "_mashal._tcp",
        "local",
        "8000",
    ]


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")
def test_advert_with_https_names_the_port_and_a_short_fingerprint(hub):
    tls.init(hub, ips=["192.168.4.1"], hostname="khyber-hub-1")
    txt = mdns.txt_records(hub, 8000, 8443)
    assert txt["https"] == "8443"
    full = tls.fingerprint(hub).replace(":", "").lower()
    assert txt["ca"] == full[:16]
    cmd = mdns.command(hub, system="Linux", hostname="khyber-hub-1")
    assert cmd[1:4] == ["Masha'l khyber-hub-1", "_mashal._tcp", "8443"]
    assert "https=8443" in cmd and "http=8000" in cmd


def test_https_switched_off_is_not_advertised(hub):
    if shutil.which("openssl"):
        tls.init(hub, ips=["192.168.4.1"], hostname="h")
    assert "https" not in mdns.txt_records(hub, 8000, 8443, https=False)


def test_advert_holds_only_short_public_values(hub):
    # Cheap tablets drop TXT records over a few hundred bytes; each entry is far below 255.
    for k, v in mdns.txt_records(hub, 8000, 8443).items():
        assert len(f"{k}={v}") < 64


def test_print_shows_the_command(hub, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_HOME", str(hub.home))
    monkeypatch.setenv("MASHAL_DATA_DIR", str(hub.data))
    assert mdns.main(["--print"]) == 0
    assert "_mashal._tcp" in capsys.readouterr().out
