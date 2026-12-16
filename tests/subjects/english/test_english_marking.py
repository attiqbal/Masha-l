"""Fixed marking rules for English practice, and the repeatable word rounds."""

from mashal.subjects.english import marking

CHOICE = {"type": "choice", "prompt": "?", "options": ["went", "goed"], "answer": 0}
SHORT = {"type": "short", "prompt": "?", "answers": ["teeth"]}
NUMBER = {"type": "number", "prompt": "?", "answer": 20}


def test_choice_short_and_number_rules():
    assert marking.is_right(CHOICE, "0") and not marking.is_right(CHOICE, "1")
    assert not marking.is_right(CHOICE, None) and not marking.is_right(CHOICE, "")
    assert marking.is_right(SHORT, "  Teeth. ") and not marking.is_right(SHORT, "tooths")
    assert marking.is_right(NUMBER, "20") and marking.is_right(NUMBER, "۲۰")
    assert not marking.is_right(NUMBER, "twenty")


def test_mark_scores_and_shows_the_right_answer():
    result = marking.mark([CHOICE, SHORT, NUMBER], {0: "1", 1: "teeth"})
    assert (result.score, result.total, result.rules) == (1, 3, "english-check-1")
    assert [m.given for m in result.marked] == ["goed", "teeth", ""]
    assert [m.answer for m in result.marked] == ["went", "teeth", "20"]


WORDS = [
    {"en": "mother", "ps": "مور"},
    {"en": "father", "ps": "پلار"},
    {"en": "sister", "ps": "خور"},
    {"en": "brother", "ps": "ورور"},
    {"en": "he", "ps": "هغه (نارینه)"},
    {"en": "she", "ps": "هغه (ښځینه)"},
    {"en": "that", "ps": "هغه"},
    {"en": "book", "ps": "کتاب"},
    {"en": "pen", "ps": "قلم"},
    {"en": "mother", "ps": "مور"},  # in two sets: counted once
]


def test_a_word_round_is_the_same_for_the_same_seed_and_differs_for_another():
    a = marking.word_round(WORDS, "7:2026-12-16:5:1")
    assert a == marking.word_round(WORDS, "7:2026-12-16:5:1")
    assert a != marking.word_round(WORDS, "7:2026-12-16:5:2")
    assert len(a) == marking.WORDS_PER_ROUND
    assert len({q["word"] for q in a}) == len(a)


def test_word_round_options_are_never_two_words_with_the_same_pashto():
    for seed in range(40):
        for q in marking.word_round(WORDS, str(seed)):
            assert len(q["options"]) == marking.OPTIONS
            assert len(set(q["options"])) == marking.OPTIONS
            if q["word"] in ("he", "she", "that"):
                assert not {"he", "she", "that"} - {q["word"]} & set(q["options"])
                bases = [o.split("(")[0].strip() for o in q["options"]]
                assert bases.count("هغه") <= 1


def test_too_few_words_give_no_round():
    assert marking.word_round(WORDS[:2], "x") == []
