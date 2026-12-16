"""Comprehension questions: the fixed "comp-2" marking rules and the teacher pages."""

import pytest
from sqlalchemy import select

from mashal.core import admin
from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.reading_check import comprehension as comp
from mashal.reading_check.models import ComprehensionAnswer


def _save(client, pupil_id, passage_id, last_word, errors="", seconds=60):
    data = {"pupil_id": pupil_id, "passage_id": passage_id, "last_word": last_word}
    return client.post("/reading-check/results", data=data | {"seconds": seconds, "errors": errors})


def _rid(r):
    return int(r.headers["location"].rsplit("/", 1)[1])


QUESTIONS = [
    {"ps": "د هلک نوم څه دی؟", "en": "What is the boy's name?", "type": "short",
     "answers": ["احمد"]},
    {"ps": "ماشومان څه لولي؟", "type": "choice", "choices": ["کتابونه", "لیکونه"], "answer": 0},
    {"ps": "ته ولې ښوونځي ته ځې؟", "type": "open"},
]  # fmt: skip


# --- rules ------------------------------------------------------------------------------


def test_parse_questions_reads_all_three_types():
    qs = comp.parse_questions({"questions": QUESTIONS})
    assert [q.type for q in qs] == ["short", "choice", "open"]
    assert qs[0].en == "What is the boy's name?"
    assert qs[1].answer == 0 and qs[1].choices == ("کتابونه", "لیکونه")
    assert qs[2].answer is None
    assert comp.parse_questions(None) == [] and comp.parse_questions({}) == []


@pytest.mark.parametrize(
    "bad",
    [
        {"ps": "  "},
        {"ps": "x", "type": "essay"},
        {"ps": "x", "type": "choice", "choices": ["a"], "answer": 0},
        {"ps": "x", "type": "choice", "choices": ["a", "b"]},
        {"ps": "x", "type": "choice", "choices": ["a", "b"], "answer": True},
        {"ps": "x", "type": "choice", "choices": ["a", "b"], "answer": 2},
        {"ps": "x", "type": "choice", "choices": ["a", "b"], "answer": -1},
        {"ps": "x", "type": "short", "answers": [" "]},
        "not a dict",
    ],
)
def test_malformed_questions_are_refused(bad):
    with pytest.raises(comp.QuestionError):
        comp.parse_questions({"questions": [bad]})


def test_normalise_folds_lookalikes_marks_digits_and_punctuation():
    assert comp.normalise("كتاب") == comp.normalise("کتاب")
    assert comp.normalise("گل") == "ګل"
    assert comp.normalise("کِتاب") == "کتاب"  # short vowel mark
    assert comp.normalise("کتـاب") == "کتاب"  # tatweel
    assert comp.normalise("کتا‌ب") == "کتاب"  # zero-width non-joiner
    assert comp.normalise("۱۲") == "12" == comp.normalise("١٢")
    assert comp.normalise("  احمد ، دی!  ") == "احمد دی"
    assert comp.normalise("Ahmad") == "ahmad"


def test_mark_short_answers_exactly_after_normalising():
    q = comp.parse_questions({"questions": QUESTIONS})[0]
    assert comp.mark(q, "احمد") is True
    assert comp.mark(q, " احمد. ") is True
    assert comp.mark(q, "احمدو") is False  # no fuzzy matching
    assert comp.mark(q, "") is False
    assert comp.mark(q, "...") is False


def test_mark_choice_by_index_and_leave_open_to_the_teacher():
    qs = comp.parse_questions({"questions": QUESTIONS})
    assert comp.mark(qs[1], "0") is True
    assert comp.mark(qs[1], "1") is False
    assert comp.mark(qs[1], "x") is False
    assert comp.mark(qs[2], "anything") is None


@pytest.mark.parametrize(
    ("right", "asked", "pct", "level"),
    [
        (0, 0, None, "not_asked"),
        (4, 5, 80, "well"),
        (5, 5, 100, "well"),
        (3, 4, 75, "some"),
        (1, 2, 50, "some"),
        (2, 3, 67, "some"),
        (1, 3, 33, "little"),
        (0, 1, 0, "little"),
        (7, 9, 78, "some"),  # 77.8% is under 80 even though it rounds near it
        (1, 8, 13, "little"),  # 12.5 rounds half up
    ],
)
def test_score_boundaries(right, asked, pct, level):
    assert comp.score(right, asked) == (pct, level)


def test_to_data_keeps_other_fields_and_validates():
    assert comp.to_data(QUESTIONS, {"source": "x"}) == {"source": "x", "questions": QUESTIONS}
    with pytest.raises(comp.QuestionError):
        comp.to_data([{"ps": "x", "type": "short"}], {})


# --- pages ------------------------------------------------------------------------------


@pytest.fixture
def qpassage(db, teachers, publish):
    a, b = teachers
    return publish(a, b, title="د احمد کیسه", data={"questions": QUESTIONS})


@pytest.fixture
def result_id(signed_in, pupils5, qpassage):
    r = _save(signed_in, pupils5[0].id, qpassage.id, 20, errors="3")
    assert r.status_code == 303
    return _rid(r)


def _answers(db, rid):
    db.expire_all()
    stmt = select(ComprehensionAnswer).where(ComprehensionAnswer.result_id == rid)
    return list(db.scalars(stmt.order_by(ComprehensionAnswer.question_index)))


def test_comprehension_page_lists_the_questions(signed_in, result_id):
    r = signed_in.get(f"/reading-check/results/{result_id}/comprehension")
    assert r.status_code == 200
    for q in QUESTIONS:
        assert q["ps"] in r.text
    assert "کتابونه" in r.text


def test_saving_marks_by_rule_and_by_teacher(signed_in, db, teachers, result_id):
    r = signed_in.post(
        f"/reading-check/results/{result_id}/comprehension",
        data={
            "q0_status": "answered", "q0": "احمد!",
            "q1_status": "answered", "q1": "1",
            "q2_status": "right",
        },
    )  # fmt: skip
    assert r.status_code == 303
    assert r.headers["location"] == f"/reading-check/results/{result_id}"
    got = _answers(db, result_id)
    assert [(a.question_index, a.correct, a.marked_by) for a in got] == [
        (0, True, "rule"),
        (1, False, "rule"),
        (2, True, "teacher"),
    ]
    assert {a.rules_version for a in got} == {"comp-2"}
    assert got[0].teacher_id == teachers[0].id
    page = signed_in.get(f"/reading-check/results/{result_id}").text
    assert "Understood some" in page and "2 / 3" in page and "(67%)" in page


def test_saving_again_replaces_and_skipped_questions_are_left_out(signed_in, db, result_id):
    url = f"/reading-check/results/{result_id}/comprehension"
    signed_in.post(url, data={"q0_status": "answered", "q0": "احمد", "q2_status": "wrong"})
    signed_in.post(url, data={"q1_status": "no_answer", "q1": "0"})
    got = _answers(db, result_id)
    assert [(a.question_index, a.correct, a.response) for a in got] == [(1, False, "")]


@pytest.mark.parametrize(
    "data",
    [
        {"q2_status": "answered"},  # open questions need the teacher's mark
        {"q1_status": "answered", "q1": "5"},  # choice not in the list
        {"q1_status": "answered", "q1": ""},
        {"q0_status": "answered", "q0": "  "},  # short answer left empty
        {"q0_status": "maybe"},
    ],
)
def test_bad_answers_are_refused_and_nothing_changes(signed_in, db, result_id, data):
    url = f"/reading-check/results/{result_id}/comprehension"
    signed_in.post(url, data={"q2_status": "right"})
    r = signed_in.post(url, data=data)
    assert r.status_code == 422
    assert [a.question_index for a in _answers(db, result_id)] == [2]


def test_other_schools_results_are_404(signed_in, db, result_id):
    other = admin.add_school(db, "Other School", "Khyber")
    ot = admin.add_teacher(db, other, "Other Teacher", "4321")
    admin.add_class(db, other, "Grade 5", 5, [ot])
    db.commit()
    r = signed_in.post("/teacher/signin", data={"teacher_id": ot.id, "pin": "4321"})
    assert r.status_code == 303
    url = f"/reading-check/results/{result_id}/comprehension"
    assert signed_in.get(url).status_code == 404
    assert signed_in.post(url, data={"q2_status": "right"}).status_code == 404


def test_passage_without_questions_says_so(signed_in, pupils5, passage):
    rid = _rid(_save(signed_in, pupils5[0].id, passage.id, 10))
    r = signed_in.get(f"/reading-check/results/{rid}/comprehension")
    assert r.status_code == 200
    assert "This passage has no questions yet." in r.text
    page = signed_in.get(f"/reading-check/results/{rid}").text
    assert "This passage has no questions yet." in page and "Add questions" in page


# --- the questions editor -----------------------------------------------------------------


def _form(questions):
    data = {}
    for i, q in enumerate(questions):
        data[f"ps{i}"] = q["ps"]
        data[f"type{i}"] = q.get("type", "open")
        if q.get("en"):
            data[f"en{i}"] = q["en"]
        if q.get("type") == "choice":
            data[f"opts{i}"] = "\n".join(q["choices"])
            data[f"answer{i}"] = str(q["answer"] + 1)
        if q.get("type") == "short":
            data[f"opts{i}"] = "\n".join(q["answers"])
    return data


def test_questions_editor_saves_a_draft_through_the_workflow(signed_in, db, passage):
    page = signed_in.get(f"/reading-check/passages/{passage.id}/questions")
    assert page.status_code == 200
    r = signed_in.post(f"/reading-check/passages/{passage.id}/questions", data=_form(QUESTIONS))
    assert r.status_code == 303
    draft_id = int(r.headers["location"].rsplit("/", 1)[1])
    db.expire_all()
    draft = db.get(ContentVersion, draft_id)
    assert draft.status == "draft" and draft.version == passage.version + 1
    assert draft.data["questions"] == QUESTIONS
    assert db.get(ContentVersion, passage.id).status == "published"
    assert not (db.get(ContentVersion, passage.id).data or {}).get("questions")

    # Saving again edits the same draft instead of making another version.
    again = signed_in.post(
        f"/reading-check/passages/{passage.id}/questions", data=_form(QUESTIONS[:1])
    )
    assert again.headers["location"] == r.headers["location"]
    db.expire_all()
    assert db.get(ContentVersion, draft_id).data["questions"] == QUESTIONS[:1]


def test_questions_editor_refuses_while_a_version_is_in_review(signed_in, db, teachers, passage):
    a, _ = teachers
    v = wf.new_version(db, passage.item, wf.Actor.of(a), body=passage.body + " نوی")
    wf.submit_for_review(db, v, wf.Actor.of(a))
    db.commit()
    r = signed_in.post(f"/reading-check/passages/{passage.id}/questions", data=_form(QUESTIONS))
    assert r.status_code == 409


def test_questions_editor_refuses_bad_questions(signed_in, db, passage):
    bad = _form([{"ps": "x", "type": "choice", "choices": ["a", "b"], "answer": 0}])
    bad["answer0"] = "9"
    r = signed_in.post(f"/reading-check/passages/{passage.id}/questions", data=bad)
    assert r.status_code == 422
    db.expire_all()
    assert len(db.get(ContentVersion, passage.id).item.versions) == 1


def test_questions_editor_only_for_published_passages_of_own_school(signed_in, db, teachers):
    a, _ = teachers
    draft = wf.create_item(db, wf.Actor.of(a), kind="passage", title="t", body="x", grade=5)
    db.commit()
    assert signed_in.get(f"/reading-check/passages/{draft.id}/questions").status_code == 404
    assert signed_in.get("/reading-check/passages/99999/questions").status_code == 404
