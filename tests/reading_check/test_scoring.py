"""Tests for the fixed reading-check scoring rules (orf-1)."""

import itertools

import pytest

from mashal.reading_check import scoring
from mashal.reading_check.scoring import (
    BAND_FRUSTRATION,
    BAND_INDEPENDENT,
    BAND_INSTRUCTIONAL,
    BAND_NOT_SCORED,
    ScoringError,
    band_for,
    score_check,
    split_words,
)

PASSAGE = "زه ښوونځي ته ځم . زما نوم احمد دی ۔ زموږ کلی ښکلی دی ، ماشومان کتابونه لولي ؟"


# --- Rule 1: words -------------------------------------------------------


def test_split_words_drops_pashto_and_latin_punctuation():
    words = split_words(PASSAGE)
    assert words == [
        "زه",
        "ښوونځي",
        "ته",
        "ځم",
        "زما",
        "نوم",
        "احمد",
        "دی",
        "زموږ",
        "کلی",
        "ښکلی",
        "دی",
        "ماشومان",
        "کتابونه",
        "لولي",
    ]


def test_split_words_handles_extra_whitespace_and_newlines():
    assert split_words("  یو\n\nدوه\tدری  ") == ["یو", "دوه", "دری"]


def test_split_words_keeps_words_with_attached_punctuation():
    # Only tokens that are entirely punctuation are dropped.
    assert split_words("کور، ښار.") == ["کور،", "ښار."]


def test_split_words_empty():
    assert split_words("") == []
    assert split_words(" . ، ؟ ") == []


# --- Worked examples -----------------------------------------------------


def test_full_minute_typical_case():
    s = score_check(
        words_in_passage=80, last_word_reached=52, error_positions=[3, 10, 40], seconds=60
    )
    assert s.words_attempted == 52
    assert s.errors == 3
    assert s.words_correct == 49
    assert s.wcpm == 49
    assert s.accuracy_pct == 94.2  # 49/52 = 94.23%
    assert s.band == BAND_INSTRUCTIONAL
    assert s.rules_version == "orf-1"


def test_finished_early_scales_to_a_minute():
    # 40 words, 2 errors, in 45 s: 38 * 60 / 45 = 50.67 -> 51
    s = score_check(40, 40, [5, 6], seconds=45)
    assert s.wcpm == 51
    assert s.accuracy_pct == 95.0
    assert s.band == BAND_INDEPENDENT


def test_perfect_reading():
    s = score_check(30, 30, [], seconds=30)
    assert s.wcpm == 60
    assert s.accuracy_pct == 100.0
    assert s.band == BAND_INDEPENDENT
    assert s.next_step == scoring.NEXT_STEPS[BAND_INDEPENDENT]


def test_every_attempted_word_wrong():
    s = score_check(20, 10, range(1, 11), seconds=60)
    assert s.words_correct == 0
    assert s.wcpm == 0
    assert s.accuracy_pct == 0.0
    assert s.band == BAND_FRUSTRATION


def test_nothing_read_is_not_scored():
    s = score_check(20, 0, [], seconds=60)
    assert s.words_attempted == 0
    assert s.wcpm == 0
    assert s.accuracy_pct is None
    assert s.band == BAND_NOT_SCORED
    assert s.next_step == scoring.NEXT_STEPS[BAND_NOT_SCORED]


# --- Rule 4: error marks -------------------------------------------------


def test_duplicate_marks_count_once():
    s = score_check(20, 20, [4, 4, 4, 7])
    assert s.errors == 2
    assert s.error_positions == (4, 7)


def test_marks_after_last_word_are_ignored_and_reported():
    s = score_check(20, 10, [2, 10, 11, 19])
    assert s.errors == 2
    assert s.error_positions == (2, 10)
    assert s.ignored_marks == (11, 19)


def test_mark_on_last_word_counts():
    assert score_check(10, 5, [5]).errors == 1


def test_mark_order_does_not_matter():
    a = score_check(30, 25, [9, 1, 20])
    b = score_check(30, 25, [20, 9, 1])
    assert a == b


def test_marks_can_be_any_iterable():
    assert score_check(10, 10, (i for i in [1, 2])).errors == 2
    assert score_check(10, 10, {3}).errors == 1


# --- Rule 6: WCPM rounding -----------------------------------------------


@pytest.mark.parametrize(
    "correct,seconds,expected",
    [
        (1, 120 // 2, 1),  # 1.0
        (1, 40, 2),  # 1.5 -> 2 (half up)
        (5, 40, 8),  # 7.5 -> 8 (half up)
        (7, 40, 11),  # 10.5 -> 11
        (10, 7, 86),  # 85.714 -> 86
        (10, 9, 67),  # 66.667 -> 67
        (10, 11, 55),  # 54.545 -> 55
        (13, 24, 33),  # 32.5 -> 33
        (1, 59, 1),  # 1.017 -> 1
        (59, 59, 60),  # 60.0
    ],
)
def test_wcpm_rounds_half_up(correct, seconds, expected):
    s = score_check(
        words_in_passage=100, last_word_reached=correct, error_positions=[], seconds=seconds
    )
    assert s.wcpm == expected


def test_one_second_reading_is_allowed_and_large():
    assert score_check(5, 5, [], seconds=1).wcpm == 300


# --- Rule 7: accuracy rounding -------------------------------------------


@pytest.mark.parametrize(
    "attempted,errors,expected",
    [
        (3, 1, 66.7),  # 66.666
        (6, 1, 83.3),  # 83.333
        (8, 1, 87.5),  # exact
        (16, 1, 93.8),  # 93.75 -> 93.8 (half up)
        (80, 1, 98.8),  # 98.75 -> 98.8 (half up)
        (7, 0, 100.0),
    ],
)
def test_accuracy_rounds_half_up_to_one_decimal(attempted, errors, expected):
    s = score_check(100, attempted, range(1, errors + 1))
    assert s.accuracy_pct == expected


# --- Rule 8: band boundaries are exact ------------------------------------


@pytest.mark.parametrize(
    "correct,attempted,band",
    [
        (95, 100, BAND_INDEPENDENT),  # exactly 95%
        (94, 100, BAND_INSTRUCTIONAL),
        (90, 100, BAND_INSTRUCTIONAL),  # exactly 90%
        (89, 100, BAND_FRUSTRATION),
        (19, 20, BAND_INDEPENDENT),  # 95%
        (18, 20, BAND_INSTRUCTIONAL),  # 90%
        (17, 20, BAND_FRUSTRATION),  # 85%
        (1899, 1999, BAND_INSTRUCTIONAL),  # 94.997%: shows 95.0 but is below 95
        (0, 1, BAND_FRUSTRATION),
        (1, 1, BAND_INDEPENDENT),
        (0, 0, BAND_NOT_SCORED),
    ],
)
def test_band_boundaries(correct, attempted, band):
    assert band_for(correct, attempted) == band


def test_band_uses_exact_value_not_rounded_display():
    s = score_check(2000, 1999, range(1, 101))  # 1899 / 1999
    assert s.accuracy_pct == 95.0
    assert s.band == BAND_INSTRUCTIONAL


def test_band_matches_exact_fraction_for_all_small_cases():
    from fractions import Fraction

    for attempted in range(1, 121):
        for correct in range(0, attempted + 1):
            acc = Fraction(correct, attempted)
            if acc >= Fraction(95, 100):
                want = BAND_INDEPENDENT
            elif acc >= Fraction(90, 100):
                want = BAND_INSTRUCTIONAL
            else:
                want = BAND_FRUSTRATION
            assert band_for(correct, attempted) == want, (correct, attempted)


# --- Properties over many inputs ------------------------------------------


def test_invariants_over_a_grid():
    n = 12
    for last, seconds in itertools.product(range(0, n + 1), (1, 7, 30, 45, 60)):
        for k in range(0, 4):
            marks = list(range(1, n + 1, 3))[:k]
            s = score_check(n, last, marks, seconds)
            assert 0 <= s.errors <= s.words_attempted <= n
            assert s.words_correct == s.words_attempted - s.errors
            assert s.wcpm >= 0
            assert set(s.error_positions) | set(s.ignored_marks) == set(marks)
            # wcpm is within half a word of the exact value
            exact = s.words_correct * 60 / seconds
            assert abs(s.wcpm - exact) <= 0.5
            if s.words_attempted:
                assert 0.0 <= s.accuracy_pct <= 100.0


def test_more_errors_never_raise_the_score():
    base = score_check(50, 40, [1, 2])
    worse = score_check(50, 40, [1, 2, 3])
    assert worse.wcpm <= base.wcpm
    assert worse.accuracy_pct <= base.accuracy_pct


def test_same_inputs_same_result():
    assert score_check(60, 44, [3, 9], 52) == score_check(60, 44, [3, 9], 52)


# --- Validation ------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(words_in_passage=0, last_word_reached=0, error_positions=[]),
        dict(words_in_passage=10, last_word_reached=11, error_positions=[]),
        dict(words_in_passage=10, last_word_reached=-1, error_positions=[]),
        dict(words_in_passage=10, last_word_reached=5, error_positions=[0]),
        dict(words_in_passage=10, last_word_reached=5, error_positions=[11]),
        dict(words_in_passage=10, last_word_reached=5, error_positions=[], seconds=0),
        dict(words_in_passage=10, last_word_reached=5, error_positions=[], seconds=61),
        dict(words_in_passage=10, last_word_reached=5, error_positions=[], seconds=30.5),
        dict(words_in_passage=10, last_word_reached=5.0, error_positions=[]),
        dict(words_in_passage=10, last_word_reached=True, error_positions=[]),
        dict(words_in_passage=10, last_word_reached=5, error_positions=["2"]),
    ],
)
def test_invalid_inputs_are_rejected(kwargs):
    with pytest.raises(ScoringError):
        score_check(**kwargs)


def test_as_dict_is_json_ready():
    import json

    d = score_check(10, 8, [2, 9], 50).as_dict()
    assert json.loads(json.dumps(d)) == d
    assert d["error_positions"] == [2]
    assert d["ignored_marks"] == [9]
    assert d["rules_version"] == "orf-1"
