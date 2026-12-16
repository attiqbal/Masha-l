"""The demo hub builds through the real services and every main page works on it."""

import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.demo import build_demo_hub
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.reading_check.models import ReadingCheckResult


@pytest.fixture
def hub(db):
    return build_demo_hub(db)


def _signin(client, db, name):
    t = db.scalars(select(Teacher).where(Teacher.name == name)).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    return t


def test_demo_hub_contents(db, hub):
    assert hub["stories"] >= 1 and hub["checks"] == 2 * hub["pupils"]
    published = wf.published(db)
    assert {v.item.kind for v in published} >= {"story", "passage"}
    # Everything published went through a teacher's approval.
    for v in published:
        assert any(e.to_status == "approved" and e.actor_kind == "teacher" for e in v.events)
    waiting = db.scalars(select(ContentVersion).where(ContentVersion.status == "in_review")).one()
    assert not waiting.ai_drafted
    assert db.scalars(select(ReadingCheckResult)).first().rules_version


def test_demo_refuses_a_hub_with_data(db, hub):
    with pytest.raises(RuntimeError):
        build_demo_hub(db)


def test_demo_walkthrough(client, db, hub):
    """docs/DEMO.md, step by step."""
    _signin(client, db, "Head Teacher")
    for url in (
        "/teacher",
        "/admin",
        "/teacher/content",
        "/reading-check/",
        "/ops/health",
        "/ai/status",
    ):
        assert client.get(url).status_code == 200, url

    grade5 = db.scalars(select(SchoolClass).where(SchoolClass.name == "Grade 5")).one()
    assert client.get(f"/reading-check/classes/{grade5.id}").status_code == 200

    # Teacher B approves Teacher A's waiting story.
    client.post("/teacher/signout")
    _signin(client, db, "Teacher B")
    waiting = db.scalars(select(ContentVersion).where(ContentVersion.status == "in_review")).one()
    client.post(f"/teacher/content/{waiting.id}/approve")
    client.post(f"/teacher/content/{waiting.id}/publish")

    # Teacher A opens a tablet for Grade 5; a pupil taps their name and reads.
    client.post("/teacher/signout")
    _signin(client, db, "Teacher A")
    client.post("/teacher/device/open", data={"class_id": grade5.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == grade5.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    library = client.get("/library/", follow_redirects=True)
    assert library.status_code == 200
    assert "زموږ ښوونځی" in library.text  # the story approved a moment ago
