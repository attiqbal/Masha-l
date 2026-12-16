import json
import shutil
import struct

import pytest

from mashal.ops import tls
from mashal.ops.config import paths_from_settings
from mashal.web import STATIC_DIR


def test_manifest_makes_the_hub_installable(client):
    r = client.get("/manifest.webmanifest")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/manifest+json")
    m = r.json()
    assert m["name"] and m["short_name"] and m["start_url"] == "/" and m["scope"] == "/"
    assert m["display"] == "standalone" and m["dir"] == "rtl" and m["lang"] == "ps"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    for icon in m["icons"]:
        assert client.get(icon["src"]).status_code == 200, icon["src"]


def test_every_page_links_the_manifest_and_screen_mode(client):
    html = client.get("/").text
    assert '<link rel="manifest" href="/manifest.webmanifest">' in html
    assert "/static/display.js" in html and "/static/display.css" in html


def test_png_icons_have_the_sizes_they_claim():
    for name, size in (
        ("icon-192.png", 192),
        ("icon-512.png", 512),
        ("icon-maskable-512.png", 512),
    ):
        head = (STATIC_DIR / "tablet" / name).read_bytes()[:24]
        assert head[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", head[16:24]) == (size, size)


def test_hub_identity_without_https(client):
    body = client.get("/tablet/hub.json").json()
    assert body["app"] == "mashal" and body["api"] == 1
    assert body["https"] is False and body["ca_sha256"] is None


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")
def test_hub_identity_gives_the_ca_fingerprint_the_operator_checks(
    client, app, tmp_path, monkeypatch
):
    monkeypatch.setenv("MASHAL_HOME", str(tmp_path / "home"))
    p = paths_from_settings(app.state.settings)
    tls.init(p, ips=["192.168.4.1"], hostname="khyber-hub-1")
    body = client.get("/tablet/hub.json").json()
    assert body["https"] is True and body["https_port"] == 8443
    assert body["ca_sha256"] == tls.fingerprint(p)
    # Only public facts: nothing about the school, its classes or pupils.
    assert set(body) == {"app", "api", "hub", "version", "https", "https_port", "ca_sha256"}
    assert client.get("/tablet/hub.json").headers["cache-control"] == "no-store"
    json.dumps(body)


def test_display_test_page(client):
    r = client.get("/tablet/display-test")
    assert r.status_code == 200
    assert "ټ ډ ړ ږ ښ ګ ڼ ې ۍ ئ" in r.text and "mashal.display" in r.text


def test_epaper_mode_is_kept_offline_with_the_library(client):
    sw = client.get("/library/sw.js").text
    assert '"/static/display.css", "/static/display.js"' in sw
