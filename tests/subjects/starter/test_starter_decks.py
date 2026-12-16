import json

import pytest
from starter_packs import packs

from mashal.library.content import letters as chart_letters
from mashal.subjects.starter.decks import DECK_TYPES, parse, pashto_digits


@pytest.mark.parametrize("name", list(packs()))
def test_bundled_decks_parse_cleanly_and_await_a_native_speaker(name):
    p = packs()[name]
    deck = parse(p["data"]["starter"], p["body"])
    assert deck.problems == ()
    assert deck.cards
    assert p["kind"] == "exercise"
    assert p["data"]["native_speaker_checked"] is False
    assert p["data"]["licence"] == "CC BY 4.0"


def test_every_deck_type_has_a_bundled_deck():
    assert {p["data"]["starter"] for p in packs().values()} == set(DECK_TYPES)


def test_numbers_run_1_to_100_with_matching_pashto_digits():
    p = packs()["numbers"]
    deck = parse("numbers", p["body"])
    assert [c.key for c in deck.cards] == [str(n) for n in range(1, 101)]
    assert deck.card("100").digits == "۱۰۰"
    assert deck.card("47").face == pashto_digits(47) == "۴۷"
    assert all(c.ps and c.en for c in deck.cards)


def test_pashto_alphabet_reuses_the_library_letter_chart():
    deck = parse("pashto_letters", packs()["pashto-alphabet"]["body"])
    chart = chart_letters()
    assert [c.face for c in deck.cards] == [x.letter for x in chart]
    assert [c.example for c in deck.cards] == [x.example for x in chart]
    assert all(c.sound for c in deck.cards)


def test_english_alphabet_has_26_letters_with_sounds_and_pictures():
    deck = parse("english_letters", packs()["english-alphabet"]["body"])
    assert [c.key for c in deck.cards] == list("abcdefghijklmnopqrstuvwxyz")
    assert all(c.sound and c.example and c.picture and c.example_ps for c in deck.cards)


@pytest.mark.parametrize(
    "deck_type,line,why",
    [
        ("numbers", "7 | ۸ | اووه | seven", "۷"),
        ("numbers", "seven | ۷ | اووه", "a number"),
        ("numbers", "7 | ۷ | ك", "kaf"),  # Arabic kaf, not the Pashto letter
        ("colours", "سور | red | red", "#rrggbb"),
        ("shapes", "مثلث | triangle | hexagon", "one of"),
        ("english_letters", "A b | /a/ | apple", "capital and small"),
        ("english_letters", "B b | /b/ | apple", "contain b"),
        ("pashto_letters", "ب | بې | b | انار", "does not contain"),
        ("months", "مارچ | March | 13", "۱ to ۱۲"),
        ("days", "ګل", "write:"),
    ],
)
def test_a_bad_line_is_listed_not_guessed(deck_type, line, why):
    deck = parse(deck_type, line)
    assert deck.cards == ()
    assert len(deck.problems) == 1 and why in deck.problems[0].why


def test_a_duplicate_card_is_a_problem_and_the_first_one_is_kept():
    deck = parse("colours", "سور | red | #ff0000\nسره | red | #ee0000")
    assert [c.ps for c in deck.cards] == ["سور"]
    assert "already" in deck.problems[0].why


def test_card_keys_stay_the_same_when_the_pashto_is_edited():
    before = parse("colours", "سور | red | #ff0000").cards[0]
    after = parse("colours", "سره | Red | #ff0000").cards[0]
    assert before.key == after.key == "red"
    assert before.say != after.say  # so an old recording is marked out of date


def test_unknown_deck_type():
    assert parse("weather", "x | y").problems[0].why == "not a starter deck"


def test_packs_use_the_subject_pack_format():
    for p in packs().values():
        assert set(p) == {"kind", "grade", "title", "body", "data"}
        json.dumps(p)  # plain JSON
