"""The bundled science pack is complete and consistent (no database needed)."""

from mashal.subjects.science import content


def test_pack_has_no_problems():
    assert content.check_pack() == []


def test_six_lessons_per_grade_each_with_a_quiz():
    lessons = content.pack_lessons()
    assert [L["grade"] for L in lessons].count(5) == 6
    assert [L["grade"] for L in lessons].count(6) == 6
    quizzes = {i["data"]["lesson"] for i in content.pack() if i["kind"] == "quiz"}
    assert quizzes == {L["data"]["key"] for L in lessons}


def test_core_topics_are_covered():
    text = " ".join(L["data"]["title_en"].lower() for L in content.pack_lessons())
    for topic in (
        "living",
        "plants",
        "matter",
        "forces",
        "energy",
        "earth",
        "weather",
        "body",
        "cells",
    ):
        assert topic in text, topic


def test_every_item_is_marked_for_pashto_review():
    assert all(i["data"]["language_review"]["status"] == "needed" for i in content.pack())


def test_every_experiment_has_a_safety_line():
    for L in content.pack_lessons():
        assert L["data"]["experiment"]["safety"]["ps"]


def test_check_question_catches_bad_answers():
    bad = {"type": "choice", "prompt": "x", "options": ["a", "b"], "answer": 2}
    assert content.check_question(bad)
    assert content.check_question({"type": "short", "prompt": "x", "answers": []})
    assert content.check_question({"type": "essay", "prompt": "x"})
    ok = {"type": "number", "prompt": "x", "answer": 8}
    assert content.check_question(ok) == []


def test_glossary_search_matches_either_language():
    terms = list(content.terms_from_version(_Fake(content.pack_glossary())).values())
    assert {t.key for t in content.search(terms, "magnet")} == {"magnet"}
    assert "magnet" in {t.key for t in content.search(terms, "مقناطیس")}
    assert len(content.search(terms, "")) == len(terms) == 80


class _Fake:
    def __init__(self, item):
        self.data = item["data"]
