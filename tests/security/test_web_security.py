import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mashal.core import admin, auth
from mashal.core.models import Teacher
from mashal.core.security import MAX_FAILED_PINS, sign
from mashal.security.throttle import MAX_FAILURES
from mashal.security.uploads import audio_matches


def _teacher(db, name="Teacher A"):
    return db.scalars(select(Teacher).where(Teacher.name == name)).one()


def _signin(client, teacher, pin="1234", **kw):
    return client.post("/teacher/signin", data={"teacher_id": teacher.id, "pin": pin}, **kw)


# --- PIN lock-out ------------------------------------------------------------------------


def test_lockouts_double_and_stop_at_a_day():
    minutes = [auth.lockout_length(n * MAX_FAILED_PINS).total_seconds() / 60 for n in (1, 2, 3)]
    assert minutes == [15, 30, 60]
    assert auth.lockout_length(MAX_FAILED_PINS * 40).total_seconds() == 24 * 3600


def test_second_lockout_is_longer(client, db, demo):
    t = _teacher(db)
    for _ in range(MAX_FAILED_PINS):
        _signin(client, t, "9999")
    db.refresh(t)
    first = t.locked_until
    t.locked_until = None  # the first lock-out has passed
    db.commit()
    for _ in range(MAX_FAILED_PINS):
        _signin(client, t, "9999")
    db.refresh(t)
    assert t.failed_pin_attempts == 2 * MAX_FAILED_PINS
    assert (t.locked_until - first).total_seconds() > 14 * 60
    assert _signin(client, t).headers["location"].endswith("error=locked")


def test_right_pin_clears_the_count(client, db, demo):
    t = _teacher(db)
    _signin(client, t, "9999")
    assert _signin(client, t).headers["location"] == "/teacher"
    db.refresh(t)
    assert t.failed_pin_attempts == 0


def test_one_device_guessing_across_teachers_is_slowed(client, db, demo):
    teachers = db.scalars(select(Teacher)).all()
    for i in range(MAX_FAILURES):
        _signin(client, teachers[i % len(teachers)], "9999")
    db.expire_all()
    for t in teachers:  # clear the per-teacher lock-outs: only the device limit is left
        t.locked_until, t.failed_pin_attempts = None, 0
    db.commit()
    assert _signin(client, teachers[0]).headers["location"].endswith("error=locked")
    db.refresh(teachers[0])
    assert teachers[0].failed_pin_attempts == 0  # the PIN was not even tried


# --- sessions ----------------------------------------------------------------------------


def test_changing_a_pin_ends_old_sessions(client, db, demo):
    t = _teacher(db)
    _signin(client, t)
    assert client.get("/teacher").status_code == 200
    admin.set_teacher_pin(db, t, "5678")
    db.commit()
    assert client.get("/teacher").headers["location"] == "/teacher/signin"


def test_idle_teacher_is_signed_out(client, app, db, demo):
    t = _teacher(db)
    old = int(time.time()) - (auth.TEACHER_IDLE_MINUTES + 1) * 60
    payload = {"tid": t.id, "pv": auth.pin_version(app.state.secret_key, t), "st": old, "seen": old}
    client.cookies.set(auth.TEACHER_COOKIE, sign(app.state.secret_key, payload, 3600))
    assert client.get("/teacher").headers["location"] == "/teacher/signin"


def test_old_style_token_is_refused(client, app, db, demo):
    t = _teacher(db)
    client.cookies.set(auth.TEACHER_COOKIE, sign(app.state.secret_key, {"tid": t.id}, 3600))
    assert client.get("/teacher").headers["location"] == "/teacher/signin"


def test_eight_hours_is_absolute(client, app, db, demo):
    t = _teacher(db)
    now = int(time.time())
    payload = {
        "tid": t.id,
        "pv": auth.pin_version(app.state.secret_key, t),
        "st": now - auth.TEACHER_MAX_AGE - 1,
        "seen": now,
    }
    client.cookies.set(auth.TEACHER_COOKIE, sign(app.state.secret_key, payload, 3600))
    assert client.get("/teacher").headers["location"] == "/teacher/signin"


def test_activity_moves_the_idle_clock_on(client, app, db, demo):
    t = _teacher(db)
    seen = int(time.time()) - 10 * 60
    payload = {
        "tid": t.id,
        "pv": auth.pin_version(app.state.secret_key, t),
        "st": seen,
        "seen": seen,
    }
    client.cookies.set(auth.TEACHER_COOKIE, sign(app.state.secret_key, payload, 3600))
    r = client.get("/teacher")
    assert r.status_code == 200
    assert auth.TEACHER_COOKIE in r.headers.get("set-cookie", "")
    assert r.headers["cache-control"] == "no-store"


def test_cookies_are_secure_over_https(app, db, demo):
    t = _teacher(db)
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as c:
        r = _signin(c, t)
    cookie = r.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie


def test_cookies_work_over_plain_http(client, db, demo):
    r = _signin(client, _teacher(db))
    assert "secure" not in r.headers["set-cookie"].lower()


# --- cross-site requests -----------------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "http://evil.example"},
        {"origin": "null"},
        {"referer": "http://evil.example/page"},
        {"origin": "http://testserver:9999"},
        {"origin": "https://testserver"},
    ],
)
def test_cross_site_posts_are_refused(client, db, demo, headers):
    r = _signin(client, _teacher(db), headers=headers)
    assert r.status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "http://testserver"},
        {"origin": "http://TESTSERVER:80"},
        {"referer": "http://testserver/teacher/signin"},
        {},
    ],
)
def test_same_site_posts_pass(client, db, demo, headers):
    assert _signin(client, _teacher(db), headers=headers).status_code == 303


def test_gets_are_never_refused_for_origin(client):
    assert client.get("/healthz", headers={"origin": "http://evil.example"}).status_code == 200


# --- headers and sizes -------------------------------------------------------------------


def test_security_headers(client):
    h = client.get("/healthz").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["referrer-policy"] == "same-origin"


def test_oversized_request_is_refused(client, monkeypatch):
    monkeypatch.setenv("MASHAL_MAX_UPLOAD_MB", "1")
    r = client.post("/teacher/signin", content=b"x" * (2 << 20))
    assert r.status_code == 413


# --- uploads -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ext", "data", "ok"),
    [
        (".ogg", b"OggS\0\0", True),
        (".ogg", b"<html><script>", False),
        (".webm", b"\x1a\x45\xdf\xa3....", True),
        (".mp3", b"ID3\x04\0", True),
        (".mp3", b"\xff\xfb\x90\x00", True),
        (".mp3", b"MZ\x90\x00", False),
        (".m4a", b"\0\0\0\x20ftypM4A \0\0", True),
        (".wav", b"RIFF\0\0\0\0WAVEfmt ", True),
        (".wav", b"RIFF\0\0\0\0AVI LIST", False),
        (".exe", b"MZ", False),
    ],
)
def test_audio_signatures(ext, data, ok):
    assert audio_matches(ext, data) is ok


def test_elder_upload_must_really_be_audio(client, db, demo):
    head = _teacher(db, "Head Teacher")
    _signin(client, head)
    r = client.post(
        "/library/teacher/elders/new",
        data={"title": "x", "consent_method": "paper_form"},
        files={"audio": ("story.ogg", b"<html><script>alert(1)</script>", "audio/ogg")},
    )
    assert "error=" in r.headers["location"]


def test_kolibri_import_skips_zip_bombs(db, demo, tmp_path):
    import csv
    import zipfile

    from mashal.core import kolibri

    chan = tmp_path / "c"
    chan.mkdir()
    with zipfile.ZipFile(chan / "bomb.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("index.html", "<p>" + "a" * (kolibri.MAX_PAGE_BYTES + 10) + "</p>")
    with (tmp_path / "Content.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Path *", "Title *"])
        w.writerow(["c/bomb.zip", "Bomb"])
    report = kolibri.import_channel(db, tmp_path, grade=6)
    assert report.drafts == [] and "too large" in report.skipped[0]


def test_reading_checks_only_for_own_classes(client, db, demo):
    from mashal.core.models import Pupil, SchoolClass
    from mashal.reading_check import roster

    a, head = _teacher(db, "Teacher A"), _teacher(db, "Head Teacher")
    g6 = db.scalars(select(SchoolClass).where(SchoolClass.name == "Grade 6")).one()
    g6_pupil = db.scalars(select(Pupil).where(Pupil.class_id == g6.id)).first()
    assert [c.name for c in roster.list_classes(db, a)] == ["Grade 5"]
    assert roster.get_class(db, a, g6.id) is None and roster.get_pupil(db, a, g6_pupil.id) is None
    assert roster.get_class(db, head, g6.id) is not None
    _signin(client, a)
    assert client.get(f"/reading-check/classes/{g6.id}").status_code == 404
