import json

import pytest

from mashal.subjects.health import SUBJECT, pack


def test_subject_spec():
    assert SUBJECT.key == "health"
    assert SUBJECT.grades == (5, 6)
    assert SUBJECT.lang == "ps"


def test_pack_is_sound():
    entries = pack.entries()  # raises PackError on any problem
    assert len(pack.lessons()) == 10
    assert len(pack.quizzes()) == 10
    assert {e.grade for e in entries} == {5, 6}


def test_every_lesson_has_a_quiz_of_its_grade():
    for lesson in pack.lessons():
        quiz = pack.quiz_for(lesson.id)
        assert quiz is not None, lesson.id
        assert quiz.grade == lesson.grade


def test_topics_cover_the_brief():
    topics = {e.data["topic"] for e in pack.lessons()}
    assert topics >= {
        "hygiene",
        "clean_water",
        "nutrition",
        "road_safety",
        "first_aid",
        "digital_safety",
        "climate",
        "kindness",
    }


def test_every_fact_and_question_cites_who_or_unicef():
    sources = pack.sources()
    assert {s.org for s in sources.values()} == {"WHO", "UNICEF"}
    for e in pack.entries():
        for fact in e.data.get("facts", []):
            assert fact["source"] in sources
        for q in e.data.get("questions", []):
            assert q["source"] in sources


def test_every_source_is_used():
    assert all(pack.cited_by().values())


def test_drafts_are_marked_unchecked():
    for e in pack.entries():
        assert e.data["review"]["native_speaker_checked"] is False
        assert e.data["review"]["health_facts_checked"] is False


def test_right_answers_are_spread_over_positions():
    positions = [
        q["answer"] for q in pack.quizzes() for q in q.data["questions"] if q["type"] == "choice"
    ]
    for i in range(3):
        assert positions.count(i) >= len(positions) // 5


def _entry(kind="lesson", **data):
    base = {
        "id": "health-x",
        "order": 1,
        "facts": [{"ps": "الف", "en": "a", "source": "who-burns"}],
    }
    if kind == "quiz":
        base = {"id": "health-x-quiz", "order": 1, "lesson": "health-x", "questions": []}
    base.update(data)
    return pack.Entry(f"{base['id']}.json", kind, 5, "سرلیک", "متن", base)


@pytest.mark.parametrize(
    ("question", "problem"),
    [
        ({"type": "choice", "prompt": "؟", "options": ["الف", "ب"], "answer": 2}, "answer"),
        ({"type": "choice", "prompt": "؟", "options": ["الف", "الف"], "answer": 0}, "different"),
        ({"type": "number", "prompt": "؟", "answer": "20"}, "whole number"),
        ({"type": "short", "prompt": "؟"}, "accepted answers"),
        ({"type": "essay", "prompt": "؟"}, "type"),
    ],
)
def test_bad_questions_are_refused(question, problem):
    quiz = _entry("quiz", questions=[{**question, "source": "who-burns"}])
    problems = pack.check((_entry(), quiz))
    assert any(problem in p for p in problems), problems


def test_unknown_source_and_orphan_quiz_are_refused():
    lesson = _entry(facts=[{"ps": "الف", "en": "a", "source": "a-blog"}])
    quiz = _entry("quiz", lesson="health-nothing", questions=[])
    problems = pack.check((lesson, quiz))
    assert any("unknown source 'a-blog'" in p for p in problems)
    assert any("no lesson" in p for p in problems)
    assert any("needs questions" in p for p in problems)


def test_files_follow_the_content_pack_shape():
    for path in sorted(pack.CONTENT_DIR.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert set(raw) == {"kind", "grade", "title", "body", "data"}, path.name


def test_lookalike_letters_are_refused():
    lesson = _entry(facts=[{"ps": "كتاب", "en": "book", "source": "who-burns"}])  # Arabic kaf
    assert any("fact 1" in p for p in pack.check((lesson,)))
