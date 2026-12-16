"""Passage levels by the fixed "level-1" rules, and the passages and guidance pages."""

from fractions import Fraction

import pytest
from conftest import PASSAGE_5

from mashal.core.content_models import ContentVersion
from mashal.reading_check import guidance, levelling
from mashal.reading_check.scoring import BANDS

EASY = "زه ځم . ته ځې . دا دی ."


def test_simple_text_by_hand():
    # 4 words of 2 letters, one sentence: 10*2 + 1.5*4 = 26.0
    lv = levelling.measure("اب اب اب اب .")
    assert (lv.words, lv.sentences, lv.score, lv.level) == (4, 1, 26.0, 1)
    assert lv.rules_version == "level-1"


def test_rare_letters_raise_the_score():
    # half the letters rare: 10*2 + 1.5*2 + 100*1/2 = 73.0
    lv = levelling.measure("ثث اب .")
    assert (lv.rare_letter_pct, lv.score, lv.level) == (50.0, 73.0, 5)
    assert levelling.measure("ثث اب .").score > levelling.measure("بب اب .").score


def test_long_words_and_vowel_marks():
    # one 7-letter word: 10*7 + 1.5*1 + 30*1 = 101.5
    assert levelling.measure("ابابابا").score == 101.5
    assert levelling.measure("ابابابا").long_word_pct == 100.0
    # the short vowel mark is not a letter
    assert levelling.measure("کِتاب").mean_word_letters == 4.0


def test_sentences_end_at_pashto_and_latin_marks():
    assert levelling.measure("اب. اب؟ اب! اب۔ اب؛ اب").sentences == 6
    assert levelling.measure("اب اب").sentences == 1  # no end mark: one sentence


def test_known_passages_are_stable():
    lv = levelling.measure(PASSAGE_5)
    assert (lv.words, lv.sentences, lv.score, lv.level) == (28, 7, 45.2, 2)
    assert levelling.measure(EASY).level == 1


def test_no_words_gives_none():
    assert levelling.measure("") is None
    assert levelling.measure(" . ؟ ") is None


@pytest.mark.parametrize(
    ("score", "level"),
    [(0, 1), (41.9, 1), (42, 2), (49.9, 2), (50, 3), (57.9, 3), (58, 4), (65.9, 4), (66, 5)],
)
def test_level_thresholds(score, level):
    assert levelling.level_for(score) == level


def test_rounding_is_half_up():
    assert levelling._round1(Fraction(625, 100)) == 6.3
    assert levelling._round1(Fraction(624, 100)) == 6.2
    assert levelling._round1(Fraction(5, 100)) == 0.1


def test_guidance_covers_every_band():
    assert set(guidance.GUIDANCE) == set(BANDS)
    for g in guidance.GUIDANCE.values():
        assert g["means"] and g["do"] and g["recheck"]
    assert len(guidance.strings()) == len(set(guidance.strings()))


# --- pages ------------------------------------------------------------------------------


def test_passages_page_shows_levels(signed_in, passage):
    r = signed_in.get("/reading-check/passages")
    assert r.status_code == 200
    assert passage.title in r.text and "45.2" in r.text and "level-1" in r.text


def test_measure_levels_a_text_without_storing_it(signed_in, db, passage):
    before = db.query(ContentVersion).count()
    r = signed_in.post("/reading-check/passages/measure", data={"text": "ثث اب ."})
    assert r.status_code == 200 and "73.0" in r.text
    empty = signed_in.post("/reading-check/passages/measure", data={"text": " . ؟ "})
    assert "No words found." in empty.text
    assert db.query(ContentVersion).count() == before


def test_guidance_page(signed_in):
    r = signed_in.get("/reading-check/guidance")
    assert r.status_code == 200
    for g in guidance.GUIDANCE.values():
        assert g["means"] in r.text


def test_new_pages_need_a_teacher(client, demo):
    for url in ("/reading-check/passages", "/reading-check/guidance"):
        assert client.get(url).status_code == 303


def test_result_page_gives_guidance_missed_words_and_easier_passages(
    signed_in, teachers, pupils5, passage, publish
):
    a, b = teachers
    easy = publish(a, b, title="اسانه کیسه", body=EASY)
    words = PASSAGE_5.split()
    # 20 attempted, 3 errors: 85% accuracy, frustration
    r = signed_in.post(
        "/reading-check/results",
        data={"pupil_id": pupils5[0].id, "passage_id": passage.id, "last_word": 20,
              "seconds": 60, "errors": "1,2,3"},
    )  # fmt: skip
    page = signed_in.get(r.headers["location"]).text
    assert "Move down one passage level for practice." in page
    assert "Words to practise" in page and words[0] in page and words[2] in page
    assert "Passages to try next" in page and easy.title in page
