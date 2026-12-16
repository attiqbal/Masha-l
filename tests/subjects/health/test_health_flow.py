from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs, quiz
from mashal.subjects.health import pack
from mashal.subjects.models import QuizAttempt


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _publish_all(db, versions):
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    for v in versions:
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()


def _pupil_signin(client, db, class_name="Grade 5"):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name=class_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


def test_framework_accepts_every_quiz():
    for q in pack.quizzes():
        quiz.validate(q.data["questions"])


def test_pack_loads_as_drafts_only_once(db, demo):
    drafts = packs.load(db, "health").drafts
    assert len(drafts) == 20
    assert {v.status for v in drafts} == {"draft"}
    assert {v.item.subject for v in drafts} == {"health"}
    db.commit()
    assert packs.load(db, "health").drafts == []


def test_drafts_are_hidden_from_pupils(client, db, demo):
    packs.load(db, "health")
    db.commit()
    _pupil_signin(client, db)
    page = client.get("/subjects/health")
    assert "لاسونه مینځل" not in page.text


def test_pupil_reads_lesson_and_takes_quiz(client, db, demo):
    _publish_all(db, packs.load(db, "health").drafts)
    pupil = _pupil_signin(client, db)
    home = client.get("/subjects/health").text
    assert "لاسونه مینځل" in home  # Grade 5 lesson
    assert "سېلاب او خوندیتوب" not in home  # Grade 6 lesson

    lesson = _one(db, ContentVersion, title="لاسونه مینځل")
    assert "صابون" in client.get(f"/subjects/health/lesson/{lesson.id}").text

    q = _one(db, ContentVersion, title="پوښتنې: لاسونه مینځل")
    questions = q.data["questions"]
    answers = {f"q{i}": str(x["answer"]) for i, x in enumerate(questions)}
    answers["q1"] = "۲۰"  # Pashto digits count too
    r = client.post(f"/subjects/health/quiz/{q.id}", data=answers)
    assert f"{len(questions)} / {len(questions)}" in r.text
    attempt = db.scalars(select(QuizAttempt)).one()
    assert (attempt.pupil_id, attempt.score, attempt.method) == (pupil.id, 5, "quiz-2")


def test_sources_page_links_loaded_lessons(client, db, demo):
    packs.load(db, "health")
    db.commit()
    a = _one(db, Teacher, name="Teacher A")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    html = client.get("/subjects/health/teacher/sources").text
    assert "not loaded on this hub yet" not in html
    assert "draft, version 1" in html
