"""Geography pages: drafts stay hidden, published lessons open with their map, map practice is
marked and not saved, and teachers can preview maps and borders before approving."""

import re

import pytest
from sqlalchemy import func, select

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs
from mashal.subjects.models import QuizAttempt


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _by_geo_id(versions, geo_id):
    return next(v for v in versions if v.data.get("geo_id") == geo_id)


@pytest.fixture
def drafts(db, demo):
    report = packs.load(db, "geography")
    db.commit()
    return report.drafts


def _publish(db, versions):
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    for v in versions:
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()


def _pupil(client, db, grade_name="Grade 5"):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name=grade_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


def _teacher(client, db, name="Teacher A"):
    t = _one(db, Teacher, name=name)
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    return t


def test_load_makes_system_drafts_once(db, drafts):
    assert len(drafts) >= 20
    assert {v.status for v in drafts} == {"draft"}
    assert {v.item.subject for v in drafts} == {"geography"}
    assert packs.load(db, "geography").drafts == []


def test_pupils_see_nothing_until_teachers_publish(client, db, drafts):
    _pupil(client, db)
    page = client.get("/subjects/geography/maps")
    assert page.status_code == 200
    assert "Nothing here yet" in page.text
    lesson = _by_geo_id(drafts, "g5-05-provinces-of-pakistan")
    assert client.get(f"/subjects/geography/map/{lesson.id}").status_code == 404


def test_published_lesson_opens_with_its_map_for_its_grade(client, db, drafts):
    _publish(db, drafts)
    _pupil(client, db, "Grade 5")
    landing = client.get("/subjects/geography/maps").text
    g5 = _by_geo_id(drafts, "g5-05-provinces-of-pakistan")
    g6 = _by_geo_id(drafts, "g6-01-grid-references")
    assert f"/subjects/geography/map/{g5.id}" in landing
    assert f"/subjects/geography/map/{g6.id}" not in landing  # grade 6 only
    page = client.get(f"/subjects/geography/map/{g5.id}")
    assert page.status_code == 200
    assert 'data-key="jk-disputed"' in page.text  # the inline SVG
    assert "geo-hotspots" in page.text and "خیبر پښتونخوا" in page.text
    assert "امنیت شورا" in page.text  # the official note is shown under the map
    assert "/static/subjects/geography/geo.js" in page.text


def test_map_practice_is_marked_and_not_saved(client, db, drafts):
    _publish(db, drafts)
    _pupil(client, db)
    lesson = _by_geo_id(drafts, "g5-02-directions")
    answers = [q["answer"] for q in lesson.data["map_questions"]]
    form = {f"m{i}": a for i, a in enumerate(answers)}
    form["m0"] = "bazaar"  # one wrong
    page = client.post(f"/subjects/geography/map/{lesson.id}", data=form)
    assert page.status_code == 200
    n = len(answers)
    assert re.search(rf"<strong>{n - 1} / {n}</strong>", page.text)
    assert db.scalar(select(func.count()).select_from(QuizAttempt)) == 0


def test_geography_quiz_uses_the_shared_quiz_page(client, db, drafts):
    _publish(db, drafts)
    _pupil(client, db)
    quiz = _by_geo_id(drafts, "g5-q2-world")
    qs = quiz.data["questions"]
    form = {
        f"q{i}": str(q["answer"]) if q["type"] != "short" else q["answers"][0]
        for i, q in enumerate(qs)
    }
    page = client.post(f"/subjects/geography/quiz/{quiz.id}", data=form)
    assert page.status_code == 200
    attempt = db.scalars(select(QuizAttempt)).one()
    assert (attempt.score, attempt.total, attempt.method) == (len(qs), len(qs), "quiz-2")


def test_teacher_pages_need_sign_in_and_flag_borders(client, db, drafts):
    lesson = _by_geo_id(drafts, "g5-05-provinces-of-pakistan")
    assert client.get("/subjects/geography/teacher").status_code in (302, 303, 307)
    _teacher(client, db)
    listing = client.get("/subjects/geography/teacher")
    assert listing.status_code == 200
    assert "Borders" in listing.text and f"/teacher/preview/{lesson.id}" in listing.text
    preview = client.get(f"/subjects/geography/teacher/preview/{lesson.id}")
    assert preview.status_code == 200
    assert "Border check" in preview.text and "Line of Control" in preview.text
    assert 'data-key="junagadh"' in preview.text
    assert "Fix before approving" not in preview.text
    other = _by_geo_id(drafts, "g5-01-what-is-a-map")
    page = client.get(f"/subjects/geography/teacher/preview/{other.id}").text
    assert "Border check" not in page


def test_preview_shows_problems_for_a_broken_teacher_edit(client, db, drafts):
    t = _teacher(client, db)
    lesson = _by_geo_id(drafts, "g5-07-rivers")
    data = dict(lesson.data)
    data["map"] = {**data["map"], "notes": []}
    wf.edit_draft(db, lesson, wf.Actor.of(t), title=lesson.title, body=lesson.body, data=data)
    db.commit()
    page = client.get(f"/subjects/geography/teacher/preview/{lesson.id}").text
    assert "Fix before approving" in page and "official map note" in page


def test_another_schools_or_other_subjects_content_is_not_shown(client, db, drafts):
    _teacher(client, db)
    other = db.scalars(
        select(ContentVersion).where(ContentVersion.id.not_in([v.id for v in drafts]))
    ).first()
    if other is not None:
        assert client.get(f"/subjects/geography/teacher/preview/{other.id}").status_code == 404
    assert client.get("/subjects/geography/teacher/preview/999999").status_code == 404
