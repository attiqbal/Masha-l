"""Maths pages: pupils practise and take check-ups; teachers see progress and check sets."""

import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs
from mashal.subjects.maths import diagnostic, practice
from mashal.subjects.maths.models import MathsAnswer, MathsDiagnostic, MathsPracticeRound


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _source(v):
    return v.data["source"]


@pytest.fixture
def maths(db, demo):
    """Load the maths pack; publish the Grade 5 add set, a fractions set, a lesson and the
    Grade 5 check-up. Everything else stays a draft."""
    drafts = {_source(v): v for v in packs.load(db, "maths").drafts}
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    chosen = [
        "maths/practice-g5-add.json",
        "maths/practice-g5-angle-type.json",
        "maths/lesson-g5-fractions.json",
        "maths/diagnostic-g5.json",
    ]
    for name in chosen:
        v = drafts[name]
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()
    return drafts


def _pupil(client, db):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name="Grade 5")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).where(Pupil.class_id == cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


def test_pupil_maths_home_shows_only_published_items(client, db, maths):
    _pupil(client, db)
    page = client.get("/subjects/maths/home")
    assert page.status_code == 200
    text = page.text
    assert "د لویو شمېرو جمع" in text  # the published add set
    assert "کسرونه: جمع" in text  # the published lesson
    assert "د ریاضی ازموینه" in text  # the check-up
    assert "د لویو شمېرو تفریق" not in text  # a draft set
    draft = maths["maths/practice-g5-sub.json"]
    assert client.get(f"/subjects/maths/practice/{draft.id}").status_code == 404


def test_practice_round_is_marked_on_the_hub_and_saved_once(client, db, maths):
    pupil = _pupil(client, db)
    v = maths["maths/practice-g5-add.json"]
    page = client.get(f"/subjects/maths/practice/{v.id}").text
    assert 'name="round" value="1"' in page
    qs = practice.questions(practice.spec(v.data), v.id, pupil.id, 1)
    assert qs[0].values["a"] in page
    form = {"round": "1"}
    for i, q in enumerate(qs, start=1):
        form[f"q{i}"] = q.answer if i <= 8 else "1"
    form["q1"] = f"{int(qs[0].answer):,}"  # thousands commas are fine
    r = client.post(f"/subjects/maths/practice/{v.id}", data=form)
    assert r.status_code == 303
    row = db.scalars(select(MathsPracticeRound)).one()
    assert (row.score, row.total, row.rules) == (8, 10, "maths-mark-1")
    assert db.scalar(select(MathsAnswer).filter_by(round_id=row.id, number=9)).correct is False
    result = client.get(r.headers["location"]).text
    assert "8 / 10" in result and qs[8].answer in result
    # Sending the same round again changes nothing.
    again = client.post(f"/subjects/maths/practice/{v.id}", data=form)
    assert again.headers["location"] == r.headers["location"]
    assert len(db.scalars(select(MathsPracticeRound)).all()) == 1
    assert 'name="round" value="2"' in client.get(f"/subjects/maths/practice/{v.id}").text


def test_choice_practice_shows_pashto_labels(client, db, maths):
    _pupil(client, db)
    v = maths["maths/practice-g5-angle-type.json"]
    page = client.get(f"/subjects/maths/practice/{v.id}").text
    assert "منفرجه" in page and 'value="obtuse"' in page


def test_check_up_saves_answers_and_suggests_next_skills(client, db, maths):
    pupil = _pupil(client, db)
    v = maths["maths/diagnostic-g5.json"]
    assert client.get(f"/subjects/maths/check/{v.id}").status_code == 200
    items, _ = diagnostic.items(v.data)
    form = {f"q{it.number}": it.expected for it in items}
    form["q1"] = "5000"  # wrong: place value
    r = client.post(f"/subjects/maths/check/{v.id}", data=form)
    assert r.status_code == 303
    row = db.scalars(select(MathsDiagnostic)).one()
    assert (row.score, row.total, row.pupil_id) == (19, 20, pupil.id)
    text = client.get(r.headers["location"]).text
    assert "د رقم ارزښت" in text  # the skill to practise next
    progress_page = client.get("/subjects/maths/progress").text
    assert "Value of a digit" in progress_page


def test_pupils_cannot_see_another_pupils_round(client, db, maths):
    pupil = _pupil(client, db)
    v = maths["maths/practice-g5-add.json"]
    other = db.scalars(select(Pupil).where(Pupil.id != pupil.id)).first()
    row = MathsPracticeRound(
        pupil_id=other.id,
        version_id=v.id,
        round=1,
        skill="g5-add",
        score=0,
        total=10,
        rules="maths-mark-1",
        generators="maths-gen-1",
    )
    db.add(row)
    db.commit()
    assert client.get(f"/subjects/maths/practice/{v.id}/round/{row.id}").status_code == 404


def test_teacher_sees_class_grid_pupil_page_and_sets_to_check(client, db, maths):
    pupil = _pupil(client, db)
    v = maths["maths/diagnostic-g5.json"]
    items, _ = diagnostic.items(v.data)
    client.post(f"/subjects/maths/check/{v.id}", data={f"q{it.number}": "0" for it in items})
    head = _one(db, Teacher, name="Head Teacher")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    cls = pupil.school_class
    grid = client.get(f"/subjects/maths/teacher?class_id={cls.id}")
    assert grid.status_code == 200 and pupil.display_name in grid.text
    one = client.get(f"/subjects/maths/teacher/pupil/{pupil.id}").text
    assert "Latest check-up" in one and "Value of a digit" in one
    sets = client.get("/subjects/maths/teacher/sets").text
    assert "تمرین: د لویو شمېرو جمع" in sets and "not yet" in sets


def test_teacher_pages_need_a_teacher(client, db, maths):
    assert client.get("/subjects/maths/teacher").status_code in (302, 303, 307)
    assert client.get("/subjects/maths/home").status_code in (302, 303, 307)
