import json

import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs, quiz, registry
from mashal.subjects.models import QuizAttempt, Subject
from mashal.subjects.routes import sync_subjects

DEMO_SUBJECT = registry.SubjectSpec(
    key="demosci", name_ps="ساینس", name_en="Science", icon="🔬", order=40
)
QUESTIONS = [
    {"type": "choice", "prompt": "اوبه په کوم ځای جوشېږي؟", "options": ["0", "100"], "answer": 1},
    {"type": "short", "prompt": "Colour of the sky?", "answers": ["blue", "شین"]},
    {"type": "number", "prompt": "۳ + ۴ = ?", "answer": 7},
]


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


@pytest.fixture
def fake_subject(monkeypatch, tmp_path):
    specs = {"pashto": registry.PASHTO, "demosci": DEMO_SUBJECT}
    monkeypatch.setattr(registry, "subjects", lambda: specs)
    monkeypatch.setattr(registry, "PACKAGE_DIR", tmp_path / "subjects")
    folder = tmp_path / "subjects" / "demosci" / "content"
    folder.mkdir(parents=True)
    (folder / "01-water.json").write_text(
        json.dumps(
            {"kind": "lesson", "grade": 5, "title": "اوبه", "body": "اوبه ژوند دی.\n\nدوهم."}
        ),
        encoding="utf-8",
    )
    (folder / "02-quiz.json").write_text(
        json.dumps(
            {
                "kind": "quiz",
                "grade": 5,
                "title": "د اوبو ازموینه",
                "data": {"questions": QUESTIONS},
            }
        ),
        encoding="utf-8",
    )
    (folder / "03-grade6.json").write_text(
        json.dumps({"kind": "lesson", "grade": 6, "title": "شپږم ټولګی", "body": "x"}),
        encoding="utf-8",
    )
    return folder


def _publish_all(db, versions):
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    for v in versions:
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()


def _pupil_signin(client, db):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name="Grade 5")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


# --- marking rules ----------------------------------------------------------------------


def test_quiz_marking_is_fixed_rules():
    assert quiz.validate(QUESTIONS) == QUESTIONS
    marked = quiz.mark(QUESTIONS, ["1", "  BLUE ", "۷"])
    assert (marked.score, marked.total, marked.method) == (3, 3, "quiz-2")
    assert quiz.mark(QUESTIONS, ["0", "green", "7.0"]).right == [False, False, True]
    assert quiz.mark(QUESTIONS, ["1"]).right == [True, False, False]  # unanswered is wrong
    assert quiz.is_right(QUESTIONS[1], "شین")


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [{"type": "essay", "prompt": "x"}],
        [{"type": "choice", "prompt": "x", "options": ["a"], "answer": 0}],
        [{"type": "choice", "prompt": "x", "options": ["a", "b"], "answer": 2}],
        [{"type": "short", "prompt": "x", "answers": []}],
        [{"type": "number", "prompt": "x", "answer": "7"}],
        [{"type": "number", "prompt": "", "answer": 7}],
    ],
)
def test_bad_questions_are_refused(bad):
    with pytest.raises(quiz.QuestionError):
        quiz.validate(bad)


# --- registry, content and packs ---------------------------------------------------------


def test_registry_has_pashto_first():
    specs = registry.subjects()
    assert next(iter(specs)) == "pashto"
    assert specs["pashto"].url == "/library/"


def test_content_has_a_subject_and_unknown_subjects_are_refused(db, demo, fake_subject):
    a = _one(db, Teacher, name="Teacher A")
    v = wf.create_item(db, wf.Actor.of(a), kind="story", title="x")
    assert v.item.subject == "pashto"
    v2 = wf.create_item(db, wf.Actor.of(a), kind="lesson", title="y", subject="demosci")
    assert v2.item.subject == "demosci"
    assert [x.id for x in wf.versions_for_teacher(db, a, subject="demosci")] == [v2.id]
    with pytest.raises(wf.WorkflowError):
        wf.create_item(db, wf.Actor.of(a), kind="lesson", title="z", subject="astrology")


def test_packs_load_as_system_drafts_once(db, demo, fake_subject):
    report = packs.load(db)
    assert len(report.drafts) == 3
    assert {v.status for v in report.drafts} == {"draft"}
    assert {v.item.subject for v in report.drafts} == {"demosci"}
    assert all(v.author_teacher_id is None and not v.ai_drafted for v in report.drafts)
    assert report.drafts[0].data["source"] == "demosci/01-water.json"
    again = packs.load(db)
    assert again.drafts == [] and len(again.skipped) == 3


def test_a_bad_pack_file_names_the_file(db, demo, fake_subject):
    (fake_subject / "04-bad.json").write_text(
        json.dumps({"kind": "quiz", "title": "x", "data": {"questions": []}}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="demosci/04-bad.json"):
        packs.load(db)


def test_old_hub_database_gets_the_subject_column(tmp_path):
    from sqlalchemy import create_engine, inspect, text

    from mashal.core.content_models import upgrade_content_tables

    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE content_items (id INTEGER PRIMARY KEY, kind TEXT)"))
        conn.execute(text("INSERT INTO content_items (kind) VALUES ('story')"))
    upgrade_content_tables(engine)
    upgrade_content_tables(engine)  # running again changes nothing
    assert "subject" in {c["name"] for c in inspect(engine).get_columns("content_items")}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT subject FROM content_items")).scalar() == "pashto"


# --- pages -------------------------------------------------------------------------------


def test_pupil_sees_subject_tiles_and_published_items_for_their_grade(
    client, db, demo, fake_subject
):
    sync_subjects(db)
    _publish_all(db, packs.load(db).drafts)
    _pupil_signin(client, db)

    home = client.get("/pupil").text
    assert 'href="/library/"' in home and 'href="/subjects/demosci"' in home

    page = client.get("/subjects/demosci").text
    assert "اوبه" in page and "د اوبو ازموینه" in page
    assert "شپږم ټولګی" not in page  # grade 6 lesson, pupil is in grade 5

    lesson = _one(db, ContentVersion, title="اوبه")
    text = client.get(f"/subjects/demosci/lesson/{lesson.id}").text
    assert "اوبه ژوند دی." in text and "دوهم." in text
    assert client.get("/subjects/pashto").status_code == 404
    assert client.get("/subjects/nope").status_code == 404


def test_quiz_is_marked_on_the_hub_and_saved(client, db, demo, fake_subject):
    _publish_all(db, packs.load(db).drafts)
    pupil = _pupil_signin(client, db)
    q = _one(db, ContentVersion, title="د اوبو ازموینه")
    assert "اوبه په کوم ځای جوشېږي؟" in client.get(f"/subjects/demosci/quiz/{q.id}").text
    r = client.post(f"/subjects/demosci/quiz/{q.id}", data={"q0": "1", "q1": "Blue", "q2": "8"})
    assert "2 / 3" in r.text
    attempt = db.scalars(select(QuizAttempt)).one()
    assert (attempt.pupil_id, attempt.score, attempt.total, attempt.method) == (
        pupil.id,
        2,
        3,
        "quiz-2",
    )


def test_unpublished_and_switched_off_subjects_are_hidden(client, db, demo, fake_subject):
    drafts = packs.load(db).drafts
    db.commit()
    _pupil_signin(client, db)
    assert client.get(f"/subjects/demosci/lesson/{drafts[0].id}").status_code == 404
    sync_subjects(db)
    db.get(Subject, "demosci").enabled = False
    db.commit()
    assert 'href="/subjects/demosci"' not in client.get("/pupil").text
    assert client.get("/subjects/demosci").status_code == 404


def test_subject_pages_need_a_pupil(client, fake_subject):
    assert client.get("/subjects/demosci").status_code in (303, 307)


def test_teacher_filters_content_by_subject(client, db, demo, fake_subject):
    packs.load(db)
    a = _one(db, Teacher, name="Teacher A")
    wf.create_item(db, wf.Actor.of(a), kind="story", title="د پښتو کیسه")
    db.commit()
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    page = client.get("/teacher/content?status=draft&subject=demosci").text
    assert "اوبه" in page and "د پښتو کیسه" not in page
    assert "د پښتو کیسه" in client.get("/teacher/content?status=draft").text

    r = client.post(
        "/teacher/content/new",
        data={"kind": "lesson", "title": "نوی لوست", "grade": 5, "subject": "demosci"},
    )
    vid = int(r.headers["location"].rsplit("/", 1)[1])
    item = db.get(ContentVersion, vid).item
    assert (item.subject, item.kind) == ("demosci", "lesson")


def test_library_keeps_to_pashto(db, demo, fake_subject):
    from mashal.library import exercises

    a = _one(db, Teacher, name="Teacher A")
    v = wf.create_item(
        db,
        wf.Actor.of(a),
        kind="exercise",
        title="maths set",
        subject="demosci",
        data={"questions": QUESTIONS},
    )
    _publish_all(db, [v])
    assert v.id not in [x.id for x in exercises.sets(db, a.school_id)]
    assert db.scalars(select(ContentItem).where(ContentItem.subject == "demosci")).one()


def test_teacher_home_links_subject_pages(client, db, demo, monkeypatch):
    spec = registry.SubjectSpec(
        key="demosci", name_ps="ساینس", name_en="Science", teacher_url="/subjects/demosci/teacher"
    )
    monkeypatch.setattr(registry, "subjects", lambda: {"pashto": registry.PASHTO, "demosci": spec})
    a = _one(db, Teacher, name="Teacher A")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    page = client.get("/teacher").text
    assert 'href="/subjects/demosci/teacher"' in page
    assert "subject=demosci" in page


def test_every_subject_teacher_page_is_linked_and_opens(client, db, demo):
    """Teachers find each subject's own teacher page from the teacher home."""
    a = _one(db, Teacher, name="Teacher A")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    page = client.get("/teacher").text
    for key, spec in registry.subjects().items():
        if key in ("pashto", "starter"):
            continue
        assert spec.teacher_url, key
        assert f'href="{spec.teacher_url}"' in page, key
        assert client.get(spec.teacher_url).status_code == 200, key
