from pathlib import Path

from starter_packs import packs

from mashal.subjects.starter import practice
from mashal.subjects.starter.decks import parse


def deck(name):
    p = packs()[name]
    return parse(p["data"]["starter"], p["body"])


def test_items_are_the_same_every_time():
    d = deck("colours")
    a, b = practice.item(d, "picture:red"), practice.item(d, "picture:red")
    assert a == b
    assert a.prompt == "#d62828" and a.answer == "سور" and a.answer in a.choices
    assert len(a.choices) == 3 and a.prompt_as == "cue"


def test_match_items_offer_cues():
    it = practice.item(deck("shapes"), "match:star")
    assert it.prompt == "ستوری" and it.answer == "star" and it.choices_as == "cue"


def test_numbers_picture_shows_pashto_digits_and_asks_for_the_word():
    it = practice.item(deck("numbers"), "picture:7")
    assert it.prompt == "۷" and it.answer == "اووه"


def test_english_phonics_picture_asks_for_the_letter():
    it = practice.item(deck("english-alphabet"), "picture:a")
    assert it.prompt == "🍎" and it.answer == "A a"


def test_next_follows_the_deck_order():
    it = practice.item(deck("days"), "next:monday")
    assert it.prompt == "ګل" and it.answer == "نهی"
    assert practice.item(deck("days"), "next:sunday") is None  # nothing after the last day
    assert practice.item(deck("colours"), "next:red") is None  # colours have no order


def test_first_letter_choices_never_appear_in_the_word():
    d = deck("pashto-alphabet")
    ids = [i for i in practice.all_items(d) if i.startswith("first:")]
    assert ids
    for item_id in ids:
        it = practice.item(d, item_id)
        assert it.prompt.startswith(it.answer)
        assert [c for c in it.choices if c in it.prompt] == [it.answer]


def test_listen_items_only_for_recorded_cards():
    d = deck("numbers")
    assert practice.item(d, "listen:5") is None
    it = practice.item(d, "listen:5", frozenset({"5"}))
    assert it.answer == "پنځه" and it.prompt_as == "audio"
    assert "listen:5" in practice.all_items(d, frozenset({"5"}))


def test_marking_is_an_exact_match():
    it = practice.item(deck("colours"), "picture:red")
    assert practice.mark(it, "سور")
    assert not practice.mark(it, "سور ")
    assert not practice.mark(it, "شین")


def test_rounds_are_ten_items_and_differ_by_seed():
    d = deck("numbers")
    r1, r2 = practice.round_items(d, "1"), practice.round_items(d, "2")
    assert len(r1) == practice.ROUND and r1 == practice.round_items(d, "1")
    assert r1 != r2
    assert all(practice.item(d, i) is not None for i in r1)


def test_unknown_items():
    d = deck("colours")
    assert practice.item(d, "picture:nope") is None
    assert practice.item(d, "build:red") is None


def test_no_ai_in_the_starter_pack():
    src = Path(practice.__file__).parent
    for f in src.glob("*.py"):
        assert "mashal.ai" not in f.read_text("utf-8"), f
