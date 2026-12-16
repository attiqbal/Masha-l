from datetime import UTC, datetime, timedelta

from mashal.ops import backup as bk
from mashal.ops import health
from mashal.ops.config import write_state


def by_name(rep):
    return {c["name"]: c for c in rep["checks"]}


def test_new_hub_says_take_a_backup(hub):
    rep = health.report(hub)
    checks = by_name(rep)
    assert checks["Database"]["status"] == "ok"
    assert checks["USB backup"]["status"] == "fail"
    assert checks["AI"]["status"] == "ok" and checks["AI"]["enabled"] is False
    assert rep["status"] == "fail"


def test_after_backup_and_restore_test(hub, usb):
    bk.backup(hub, usb)
    bk.restore_test(hub, usb)
    checks = by_name(health.report(hub))
    assert checks["USB backup"]["status"] == "ok"
    assert checks["Restore test"]["status"] == "ok"


def test_old_backup_warns_then_fails(hub, usb):
    bk.backup(hub, usb)
    t = datetime.now(UTC)
    assert by_name(health.report(hub, at=t + timedelta(days=9)))["USB backup"]["status"] == "warn"
    assert by_name(health.report(hub, at=t + timedelta(days=20)))["USB backup"]["status"] == "fail"


def test_clock_going_backwards_is_flagged(hub, usb):
    bk.backup(hub, usb)
    t = datetime.now(UTC) - timedelta(days=30)
    assert by_name(health.report(hub, at=t))["Clock"]["status"] == "fail"


def test_ai_paused_shows(hub):
    write_state(hub, "ai", {"enabled": True, "breaker_open": True})
    assert by_name(health.report(hub))["AI"]["status"] == "warn"


def test_damaged_database_fails(hub):
    hub.db.write_bytes(b"not a database at all" * 100)
    assert by_name(health.report(hub))["Database"]["status"] == "fail"


def test_html_escapes(hub):
    write_state(hub, "restore_test", {"ok": False, "error": "<script>x</script>"})
    page = health.render_html(health.report(hub))
    assert "<script>x" not in page and "&lt;script&gt;" in page


def test_health_page_in_app(client, db, demo):
    demo.name = "Real School"  # not the demo hub, which shows everyone its checks
    db.commit()
    # Anyone on the Wi-Fi sees only the overall state, not disk encryption or backup dates.
    r = client.get("/ops/health")
    assert r.status_code == 200 and "Hub health" in r.text and "Sign in as a teacher" in r.text
    body = client.get("/ops/health.json").json()
    assert body["checks"] == [] and body["status"] in {"ok", "warn", "fail", "unknown"}
    # A teacher sees every check.
    head = next(t for t in demo.teachers if t.role == "head")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    body = client.get("/ops/health.json").json()
    assert {c["name"] for c in body["checks"]} >= {"Database", "USB backup", "AI"}


def test_nightly_copy_on_the_hub_is_not_a_usb_backup(hub, monkeypatch):
    from mashal.ops import cli

    monkeypatch.setattr(cli, "paths", lambda: hub)
    assert cli.main(["nightly"]) == 0
    checks = by_name(health.report(hub))
    assert checks["USB backup"]["status"] == "fail"
    assert checks["Restore test"]["status"] == "ok"


def test_unknown_checks_do_not_hide_an_ok_hub(hub, usb, monkeypatch):
    from mashal.security import backup_crypto, disk

    monkeypatch.setattr(disk, "status", lambda _data: "on")
    backup_crypto.init_key(hub.home)
    bk.backup(hub, usb)
    bk.restore_test(hub, usb)
    write_state(hub, "retention", {"ok": True, "mode": "apply"})
    rep = health.report(hub)
    assert by_name(rep)["App"]["status"] == "unknown"
    assert rep["status"] == "ok"
