def test_health(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["ai_enabled"] is False  # AI is off unless the hub turns it on


def test_database_is_one_file(settings, client):
    assert (settings.data_dir / "mashal.db").exists()


def test_static_css_served(client):
    assert client.get("/static/base.css").status_code == 200
