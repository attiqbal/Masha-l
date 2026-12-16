"""Fixed rules: marking (maths-mark-1), generators (maths-gen-1) and levels (maths-mastery-1)."""

import json
from fractions import Fraction

import pytest

from mashal.subjects import packs, registry
from mashal.subjects.maths import curriculum, diagnostic, generators, marking, practice, progress


@pytest.mark.parametrize(
    ("kind", "expected", "given", "simplest", "right"),
    [
        ("int", "1000000", "1,000,000", False, True),
        ("int", "1000000", "۱۰۰۰۰۰۰", False, True),
        ("int", "1000000", "1 000 000", False, True),
        ("int", "12", " ١٢ ", False, True),
        ("int", "-3", "−3", False, True),
        ("int", "75", "75%", False, True),
        ("int", "75", "75٪", False, True),
        ("int", "12", "12.5", False, False),
        ("int", "1000", "1,00,0", False, False),
        ("decimal", "2.5", "2.50", False, True),
        ("decimal", "2.5", "۲٫۵", False, True),
        ("decimal", "2.5", "2.49", False, False),
        ("fraction", "1/2", "2/4", False, True),
        ("fraction", "1/2", "2/4", True, False),
        ("fraction", "1/2", "1/2", True, True),
        ("fraction", "17/12", "1 5/12", True, True),
        ("fraction", "17/12", "17/12", True, True),
        ("fraction", "2", "2", True, True),
        ("fraction", "2", "4/2", True, False),
        ("fraction", "3/4", "3/0", False, False),
        ("ratio", "3:2", "3:2", False, True),
        ("ratio", "3:2", "۳:۲", False, True),
        ("ratio", "3:2", "6:4", False, False),
        ("time", "5:12", "5:12", False, True),
        ("time", "5:12", "4:72", False, False),
        ("choice", "right", "right", False, True),
        ("choice", "right", "acute", False, False),
    ],
)
def test_marking_rules(kind, expected, given, simplest, right):
    assert marking.mark(kind, expected, given, simplest=simplest).correct is right


def test_unreadable_answers_are_wrong_and_flagged():
    m = marking.mark("int", "12", "twelve")
    assert not m.correct and not m.readable
    assert not marking.mark("int", "12", "").correct


def test_every_skill_has_a_generator_and_its_answers_mark_right():
    assert set(generators.GENERATORS) == set(curriculum.BY_KEY)
    for key in generators.GENERATORS:
        for seed in range(300):
            q = generators.make(key, seed)
            assert q.kind in marking.KINDS
            assert marking.mark(q.kind, q.answer, q.answer, simplest=q.simplest).correct, (key, q)
            if q.options:
                assert q.answer in q.options


def test_same_seed_same_question_and_rounds_differ():
    assert generators.make("g5-frac-add", 42) == generators.make("g5-frac-add", 42)
    a = [practice.seed(1, 7, 1, i) for i in range(1, 11)]
    b = [practice.seed(1, 7, 2, i) for i in range(1, 11)]
    assert a != b and len(set(a)) == 10


def test_fraction_answers_are_exact():
    q = generators.make("g5-frac-add", 3)
    a, b = (Fraction(q.values[k]) for k in ("a", "b"))
    assert Fraction(q.answer) == a + b


def test_place_value_digit_appears_once():
    for seed in range(500):
        q = generators.make("g5-place-value", seed)
        assert q.values["number"].replace(",", "").count(q.values["digit"]) == 1


@pytest.mark.parametrize(
    ("answers", "level"),
    [
        ([], "not_started"),
        ([True] * 4, "started"),
        ([True] * 8 + [False] * 2, "secure"),
        ([True] * 7 + [False] * 3, "developing"),
        ([True] * 5 + [False] * 5, "developing"),
        ([True] * 4 + [False] * 6, "needs_help"),
        ([False] * 10 + [True] * 10, "secure"),  # only the last ten count
    ],
)
def test_mastery_levels(answers, level):
    assert progress.level(answers) == level


# --- the content packs ------------------------------------------------------------------


def _pack():
    folder = packs.pack_dir("maths")
    return {p.name: packs.read_pack_file("maths", p) for p in sorted(folder.glob("*.json"))}


def test_maths_is_registered():
    spec = registry.get("maths")
    assert spec is not None and spec.home_url == "/subjects/maths/home"


def test_every_skill_has_a_practice_set_with_sound_wording():
    entries = _pack()
    sets = {e["data"]["maths"]["skill"]: e for e in entries.values() if e["kind"] == "exercise"}
    assert set(sets) == set(curriculum.BY_KEY)
    for key, e in sets.items():
        s = practice.spec(e["data"])
        assert practice.problems(s) == [], key
        assert e["grade"] == curriculum.BY_KEY[key].grade
        assert e["data"]["review"]["native_speaker_checked"] is False


def test_lessons_cover_every_strand_of_each_grade():
    lessons = [e for e in _pack().values() if e["kind"] == "lesson"]
    for grade in (5, 6):
        skills = {k for e in lessons if e["grade"] == grade for k in e["data"]["skills"]}
        assert skills <= set(curriculum.BY_KEY)
        assert all(e["data"]["strand"] in curriculum.STRANDS for e in lessons)
        assert {s.key for s in curriculum.skills_for(grade)} <= skills


def test_check_ups_mark_their_own_answers_and_cover_every_strand():
    for grade in (5, 6):
        e = _pack()[f"diagnostic-g{grade}.json"]
        items, problems = diagnostic.items(e["data"])
        assert problems == [] and len(items) == 20
        for it in items:
            right = it.expected
            assert diagnostic.mark(it, right).correct, it
        strands = {curriculum.BY_KEY[it.skill].strand for it in items}
        assert strands >= set(curriculum.strands_for(grade))


def test_money_skills_name_a_real_money_path_step():
    track = json.loads(
        (registry.PACKAGE_DIR.parent / "library" / "content" / "money_track.json").read_text()
    )
    topics = {s["topic"] for s in track["steps"]}
    for s in curriculum.SKILLS:
        if s.strand == "money":
            assert s.money_topic in topics, s.key
