"""House spelling (Peshawar or Afghan), the spelling fold, and the bundled re-spelling."""

import pytest

from mashal import orthography, respell
from mashal.helpdesk import safety
from mashal.library import content, practice
from mashal.reading_check import comprehension
from mashal.subjects import quiz
from mashal.subjects.starter import practice as starter_practice


def test_default_is_peshawar_and_bad_values_are_refused(monkeypatch):
    monkeypatch.delenv("MASHAL_ORTHOGRAPHY", raising=False)
    assert orthography.current() == "peshawar"
    monkeypatch.setenv("MASHAL_ORTHOGRAPHY", " Afghan ")
    assert orthography.current() == "afghan"
    monkeypatch.setenv("MASHAL_ORTHOGRAPHY", "kabul")
    with pytest.raises(ValueError):
        orthography.current()


@pytest.mark.parametrize(
    ("peshawar", "afghan"),
    [
        ("سړے", "سړی"),  # man: final -ay
        ("کوی", "کوي"),  # does: final -i
        ("زړۀ", "زړه"),  # heart: final -ə
        ("زړهٔ", "زړه"),  # ۀ typed as ه plus a hamza mark
        ("زړۂ", "زړه"),  # ۀ from an Urdu keyboard
        ("بې‌ژوندے", "بېژوندی"),  # zero-width non-joiner dropped
    ],
)
def test_fold_makes_both_spellings_one(peshawar, afghan):
    assert orthography.fold(peshawar) == orthography.fold(afghan)


def test_fold_keeps_letters_that_are_not_a_convention():
    assert orthography.fold("مېز ښځۍ راشئ") == "مېز ښځۍ راشئ"


def test_peshawar_hub_accepts_ye_barree_and_heh_yeh(monkeypatch):
    monkeypatch.setenv("MASHAL_ORTHOGRAPHY", "peshawar")
    content.check_pashto("سړے زړۀ لري", "test")


@pytest.mark.parametrize("text", ["سړے", "زړۀ"])
def test_afghan_hub_refuses_peshawar_letters(monkeypatch, text):
    monkeypatch.setenv("MASHAL_ORTHOGRAPHY", "afghan")
    with pytest.raises(content.ContentError):
        content.check_pashto(text, "test")
    content.check_pashto(text, "bundled", orthography.PESHAWAR)  # bundled content still loads


def test_urdu_heh_goal_with_hamza_is_refused():
    with pytest.raises(content.ContentError):
        content.check_pashto("زړۂ", "test")


def test_quiz_2_marks_either_spelling_right():
    q = {"type": "short", "prompt": "?", "answers": ["لوے سړے"]}
    assert quiz.METHOD == "quiz-2"
    assert quiz.is_right(q, "لوی سړی") and quiz.is_right(q, "لوے سړے")
    assert not quiz.is_right(q, "لوی ښځه")


def test_comp_2_folds_spellings_and_no_longer_reads_ye_barree_as_e():
    assert comprehension.COMP_RULES_VERSION == "comp-2"
    assert comprehension.normalise("زړۀ ښۀ دے") == comprehension.normalise("زړه ښه دی")
    assert comprehension.normalise("دے") != comprehension.normalise("دې")


def test_practice_rules_fold_and_never_offer_two_right_letters():
    assert practice.RULES_VERSION == "practice-rules-v3"
    assert starter_practice.RULES_VERSION == "starter-rules-v2"
    it = practice.Item("x", "build", "w", "", ("س", "ړ", "ی"), "سړے")
    assert practice.mark(it, "سړی") and practice.mark(it, "سړے")
    assert starter_practice.mark(starter_practice.Item("y", "next", "k", "", (), "اووۀ"), "اووه")
    for i in practice.curriculum():
        it = practice.item(i)
        if it.kind == "build":  # tiles are the word's own letters, repeats and all
            continue
        folded = [orthography.fold(c) for c in it.choices]
        assert len(folded) == len(set(folded)), i


def test_helpdesk_safety_matches_either_spelling():
    assert safety.check("ماشوم نس ناستے لري").kinds == ("medical",)
    assert safety.check("ماشوم نس ناستی لري").kinds == ("medical",)


@pytest.mark.parametrize(
    ("afghan", "peshawar"),
    [
        ("سړی په کلي کې دی", "سړے پۀ کلی کې دے"),
        ("ماشومان ښوونځي ته ځي", "ماشومان ښوونځی ته ځی"),
        ("زه اوبه څښم", "زۀ اوبۀ څښم"),
        ("دوی او هغوی", "دوی او هغوی"),  # pronouns end in -i, not -ay
        ("ځای او چای", "ځاے او چاے"),
        ("دا ښه نه دی", "دا ښۀ نۀ دے"),  # نه "not"
        ("له کوره نه راغی", "لۀ کوره نه راغے"),  # نه "from", after له
        ("ته چېرته ځې؟ کور ته", "تۀ چېرته ځې؟ کور ته"),  # ته "you", then "to"
        ("بې‌ژوندي شیان", "بې‌ژوندی شیان"),
    ],
)
def test_respell_rules(afghan, peshawar):
    assert respell.respell(afghan) == peshawar


def test_bundled_content_is_in_peshawar_spelling():
    left = {
        str(p.relative_to(respell.ROOT)): respell.afghan_words(p.read_text(encoding="utf-8"))
        for p in respell.bundled_files()
    }
    assert {k: v for k, v in left.items() if v} == {}
