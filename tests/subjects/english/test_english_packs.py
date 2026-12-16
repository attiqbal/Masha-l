"""The bundled English packs: complete, checked, and mapped to the KP curriculum."""

import pytest

from mashal.library.content import ContentError
from mashal.subjects.english import packs


def test_every_pack_passes_its_checks_and_both_grades_cover_every_strand():
    all_packs = packs.packs()
    assert len(all_packs) >= 40
    for grade in (5, 6):
        strands = {p.strand for p in all_packs if p.grade == grade}
        assert strands == set(packs.STRANDS), grade


def test_word_sets_have_a_pashto_gloss_for_every_word():
    sets = [p for p in packs.packs() if p.strand in ("vocabulary", "sight_words")]
    assert sum(len(p.data["words"]) for p in sets) >= 150
    for p in sets:
        assert all(w["ps"].strip() for w in p.data["words"]), p.source_id


def test_every_pack_names_a_curriculum_document():
    for p in packs.packs():
        assert p.data["curriculum"]["source"] in packs.CURRICULUM
        assert p.data["curriculum"]["outcome"]


def test_listening_slots_start_without_audio_but_with_a_script():
    slots = [p for p in packs.packs() if p.strand == "listening"]
    assert len(slots) >= 4
    assert all(p.data["audio"] is None and p.data["transcript"] for p in slots)


def _pack(**data):
    base = {
        "strand": "vocabulary",
        "curriculum": {"source": "dcte-english-1-5-2020", "outcome": "C3 S1"},
        "questions": [{"type": "choice", "prompt": "?", "options": ["a", "b"], "answer": 0}],
        "words": [{"en": w, "ps": "کور"} for w in ("a", "b", "c", "d")],
    }
    return packs.Pack("x", "knowledge_page", 5, "Words", "", {**base, **data})


@pytest.mark.parametrize(
    "data, why",
    [
        ({"strand": "maths"}, "unknown strand"),
        ({"curriculum": {}}, "curriculum"),
        ({"questions": []}, "needs questions"),
        ({"questions": [{"type": "choice", "prompt": "?", "options": ["a"], "answer": 0}]}, "two"),
        (
            {"questions": [{"type": "choice", "prompt": "?", "options": ["a", "b"], "answer": 2}]},
            "index",
        ),
        ({"questions": [{"type": "essay", "prompt": "?"}]}, "unknown question type"),
        ({"words": [{"en": w, "ps": "كور"} for w in "abcd"]}, "kaf"),
        ({"words": [{"en": w, "ps": ""} for w in "abcd"]}, "empty"),
        ({"words": [{"en": "a", "ps": "کور"}] * 4}, "new English word"),
    ],
)
def test_bad_packs_are_refused_not_guessed(data, why):
    with pytest.raises(ContentError, match=why):
        packs.check(_pack(**data))


def test_a_pack_of_the_wrong_kind_for_its_strand_is_refused():
    p = _pack()
    with pytest.raises(ContentError, match="kind"):
        packs.check(packs.Pack("x", "story", 5, "Words", "", p.data))
