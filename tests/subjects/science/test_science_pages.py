"""Science pages: pupils see only published lessons for their grade; teachers see the plan."""

import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects.science import content


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _load(db):
    """The bundled pack as system drafts, as `mashal subjects load` makes them."""
    return [
        wf.create_item(
            db,
            wf.Actor.system(),
            kind=i["kind"],
            title=i["title"],
            body=i["body"],
            data=i["data"],
            grade=i["grade"],
            subject="science",
        )
        for i in content.pack()
    ]


def _publish(db, versions):
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    for v in versions:
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()


def _pupil(client, db, class_name="Grade 5"):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name=class_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


@pytest.fixture
def published(db, demo):
    versions = _load(db)
    _publish(db, versions)
    return {v.data["key"]: v.id for v in versions}


def test_drafts_are_not_shown_to_pupils(client, db, demo):
    versions = _load(db)
    db.commit()
    _pupil(client, db)
    r = client.get("/subjects/science/home")
    assert r.status_code == 200
    assert "No lessons yet" in r.text
    lesson = next(v for v in versions if v.item.kind == "lesson")
    assert client.get(f"/subjects/science/topic/{lesson.id}").status_code == 404


def test_home_lists_this_grades_lessons_with_quizzes(client, db, published):
    _pupil(client, db, "Grade 5")
    r = client.get("/subjects/science/home")
    assert "ژوندي او بې‌ژوندي شیان" in r.text  # Grade 5
    assert "حجرې" not in r.text  # Grade 6 cells
    assert f"/subjects/science/quiz/{published['g5-living-things-quiz']}" in r.text
    assert r.text.count("/subjects/science/topic/") >= 6


def test_topic_page_has_picture_experiment_and_words(client, db, published):
    _pupil(client, db)
    r = client.get(f"/subjects/science/topic/{published['g5-plants']}")
    assert r.status_code == 200
    assert "/static/subjects/science/plant-parts.svg" in r.text
    assert "لوبیا زرغونول" in r.text  # the experiment
    assert "ریښه" in r.text  # a glossary word
    assert "not yet checked by a native Pashto speaker" in r.text
    assert client.get("/static/subjects/science/plant-parts.svg").status_code == 200


def test_topic_page_refuses_other_kinds(client, db, published):
    _pupil(client, db)
    assert client.get(f"/subjects/science/topic/{published['g5-plants-quiz']}").status_code == 404


def test_glossary_search(client, db, published):
    _pupil(client, db)
    r = client.get("/subjects/science/words", params={"q": "magnet"})
    assert "مقناطیس" in r.text
    assert "ریښه" not in r.text


def test_pages_need_sign_in(client, demo):
    assert client.get("/subjects/science/home").status_code in (302, 303, 307)
    assert client.get("/subjects/science/teacher").status_code in (302, 303, 307)


def test_teacher_plan_shows_states(client, db, demo):
    versions = _load(db)
    _publish(db, versions[:2])  # g5 living things lesson and its quiz
    db.commit()
    t = _one(db, Teacher, name="Teacher A")
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    r = client.get("/subjects/science/teacher")
    assert r.status_code == 200
    assert r.text.count(">published<") == 2
    assert ">draft<" in r.text
    assert "beans or chickpeas" in r.text
