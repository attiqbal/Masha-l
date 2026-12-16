"""Regression tests for the round-4 stress test (docs/security/AUDIT.md, B1-B14)."""

import csv
import io
import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import select

from mashal.core import admin
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.core.security import MAX_FAILED_PINS
from mashal.security import csvsafe
from mashal.security.throttle import MAX_FAILURES, SignInThrottle


def _teacher(db, name):
    return db.scalars(select(Teacher).where(Teacher.name == name)).one()


def _class(db, grade):
    return db.scalars(select(SchoolClass).where(SchoolClass.grade == grade)).one()


def _signin(client, teacher, pin="1234"):
    return client.post("/teacher/signin", data={"teacher_id": teacher.id, "pin": pin})


# --- B1: PIN guesses sent all at once -------------------------------------------------------


def test_parallel_pin_guesses_are_counted_one_by_one(app, db, demo):
    """40 guesses sent at the same moment used to all be checked (the lock-out read a count
    that the others had not written yet), and the right PIN got in. Now the 6th guess on is
    refused without being checked."""
    t = _teacher(db, "Teacher A")
    client = TestClient(app, follow_redirects=False)
    pins = [f"{i:04d}" for i in range(1000, 1040)] + ["1234"]

    def go(pin):
        return client.post("/teacher/signin", data={"teacher_id": t.id, "pin": pin})

    with ThreadPoolExecutor(len(pins)) as ex:
        answers = list(ex.map(go, pins))
    wrong = sum(r.headers["location"].endswith("error=wrong") for r in answers)
    assert wrong <= MAX_FAILED_PINS
    assert not any(r.headers["location"] == "/teacher" for r in answers)
    db.refresh(t)
    assert t.failed_pin_attempts == wrong and t.locked_until is not None


# --- B2: the device count is not wiped by a right PIN ---------------------------------------


def test_right_pin_does_not_reset_the_device_count():
    th = SignInThrottle()
    for _ in range(MAX_FAILURES - 1):
        th.failed("10.0.0.5", now=0)
    th.succeeded("10.0.0.5")
    th.failed("10.0.0.5", now=1)
    assert th.blocked("10.0.0.5", now=2)


def test_device_memory_is_bounded(monkeypatch):
    from mashal.security import throttle

    monkeypatch.setattr(throttle, "MAX_DEVICES", 50)
    th = SignInThrottle()
    for i in range(500):
        assert not th.blocked(f"fe80::{i}", now=i)  # checking adds nothing
        th.failed(f"fe80::{i}", now=i)
    assert len(th._failures) <= 50


# --- B3: maths progress only for the teacher's own classes ---------------------------------


def test_maths_pages_follow_the_own_classes_rule(client, db, demo):
    a = _teacher(db, "Teacher A")
    g6 = _class(db, 6)
    other = db.scalars(select(Pupil).where(Pupil.class_id == g6.id)).first()
    _signin(client, a)
    assert client.get(f"/subjects/maths/teacher/pupil/{other.id}").status_code == 404
    page = client.get("/subjects/maths/teacher", params={"class_id": g6.id}).text
    assert other.display_name not in page and "Grade 6" not in page
    own = db.scalars(select(Pupil).where(Pupil.class_id == _class(db, 5).id)).first()
    assert client.get(f"/subjects/maths/teacher/pupil/{own.id}").status_code == 200


# --- B4: numbers too big for the database ------------------------------------------------------


def test_huge_ids_are_not_found_not_a_crash(app, db, demo):
    client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
    _signin(client, _teacher(db, "Head Teacher"))
    huge = "99999999999999999999"
    for url in (
        f"/admin/classes/{huge}",
        f"/reading-check/pupils/{huge}",
        f"/teacher/content/{huge}",
        f"/library/teacher/pupils/{huge}",
        f"/subjects/maths/teacher/pupil/{huge}",
    ):
        assert client.get(url).status_code == 404, url
    r = client.post("/teacher/device/open", data={"class_id": huge})
    assert r.status_code < 500


# --- B5: many tablets syncing at once ----------------------------------------------------------


def test_many_tablets_sync_at_once_without_errors(app, db, demo):
    """Load test, 16 Dec 2026: with 40 tablets one sync in four failed with "database is
    locked". Writes now queue for SQLite's one write lock instead of failing."""
    head = _teacher(db, "Head Teacher")
    school = head.school
    cls = admin.add_class(db, school, "Big", 5, [head])
    for j in range(30):
        admin.add_pupil(db, cls, f"P{j}", "girl")
    db.commit()
    pupils = [p.id for p in cls.pupils]

    def tablet(i):
        c = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
        _signin(c, head)
        c.post("/teacher/device/open", data={"class_id": cls.id})
        codes = []
        for _ in range(3):
            body = {
                "events": [
                    {
                        "key": uuid.uuid4().hex,
                        "pupil": pupils[(i + k) % len(pupils)],
                        "kind": "practice",
                        "seconds": 30,
                    }
                    for k in range(40)
                ]
            }
            codes.append(c.post("/library/api/sync", json=body).status_code)
        return codes

    with ThreadPoolExecutor(16) as ex:
        codes = [c for batch in ex.map(tablet, range(16)) for c in batch]
    assert codes == [200] * len(codes)
    from mashal.library.models import ReadingEvent

    assert db.query(ReadingEvent).count() == 16 * 3 * 40


def test_write_requests_take_the_write_lock_first(app, db):
    from mashal.db import WRITE_OPTION, _write_engine

    seen = []
    engine = _write_engine(app.state.engine)
    assert engine.get_execution_options()[WRITE_OPTION]

    from sqlalchemy import event, text

    def log(conn, cursor, statement, *a):
        seen.append(statement)

    event.listen(app.state.engine, "before_cursor_execute", log)
    try:
        with app.state.sessionmaker(bind=engine) as s:
            s.execute(text("select 1"))
    finally:
        event.remove(app.state.engine, "before_cursor_execute", log)
    assert seen[0] == "BEGIN IMMEDIATE"


# --- B8: spreadsheet formulas in reports ----------------------------------------------------


def test_csv_cells_cannot_run_as_formulas():
    buf = io.StringIO()
    w = csvsafe.writer(buf)
    w.writerow(['=HYPERLINK("http://x","y")', "+1+1", "@SUM(A1)", "-5", "-2.5", "ملالۍ", 3])
    row = next(csv.reader(io.StringIO(buf.getvalue())))
    assert row[:3] == ['\'=HYPERLINK("http://x","y")', "'+1+1", "'@SUM(A1)"]
    assert row[3:] == ["-5", "-2.5", "ملالۍ", "3"]


# --- B9: label recordings are checked like the other uploads -----------------------------------


def test_voice_label_upload_must_be_audio(client, db, demo):
    from mashal.library import strings

    _signin(client, _teacher(db, "Teacher A"))
    key = next(iter(strings.UI))
    r = client.post(
        f"/library/teacher/voices/{key}",
        files={"audio": ("x.mp3", b"<html><script>alert(1)</script></html>", "audio/mpeg")},
    )
    assert "not" in r.headers["location"] and "sound" in r.headers["location"]


# --- B10, B11: API pages and cross-site requests ---------------------------------------------


def test_api_docs_are_not_served(client):
    for url in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(url).status_code == 404


def test_cross_site_fetch_metadata_is_refused(client, db, demo):
    t = _teacher(db, "Teacher A")
    r = client.post(
        "/teacher/signin",
        data={"teacher_id": t.id, "pin": "1234"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert r.status_code == 403
    r = client.post(
        "/teacher/signin",
        data={"teacher_id": t.id, "pin": "1234"},
        headers={"Sec-Fetch-Site": "same-origin"},
    )
    assert r.status_code == 303


def test_write_gate_serves_buttons_before_background_sync():
    import asyncio

    from mashal.db import WriteGate

    async def run():
        gate, order = WriteGate(), []
        assert await gate.acquire(1)

        async def wait(name, background):
            assert await gate.acquire(5, background=background)
            order.append(name)
            gate.release()

        tasks = [asyncio.create_task(wait("sync", True)), asyncio.create_task(wait("form", False))]
        await asyncio.sleep(0.01)
        gate.release()
        await asyncio.gather(*tasks)
        assert order == ["form", "sync"]
        # A waiter that runs out of time gives up its place.
        assert await gate.acquire(1)
        assert not await gate.acquire(0.05)
        gate.release()
        assert await gate.acquire(0.05)

    asyncio.run(run())


def test_fuzzed_inputs_found_by_the_stress_test(app, db, demo):
    client = TestClient(app, follow_redirects=False, raise_server_exceptions=False)
    _signin(client, _teacher(db, "Head Teacher"))
    for data in (
        {"kind": "no-such-kind", "title": "t"},
        {"kind": "story", "title": "t", "grade": "99"},
    ):
        r = client.post("/teacher/content/new", data=data)
        assert r.status_code == 303 and r.headers["location"] == "/teacher/content/new"
    a = _teacher(db, "Teacher A")
    _signin(client, a)
    client.post("/teacher/device/open", data={"class_id": _class(db, 5).id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == _class(db, 5).id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    assert client.get("/library/audio/" + "a" * 300).status_code == 404
