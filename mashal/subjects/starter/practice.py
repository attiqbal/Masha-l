"""Starter practice: fixed, exact-match marking, reusing the library's practice engine. No AI.

The library engine (mashal.library.practice) builds "picture" and "match" items from a pool
of words: see a picture and pick the word, or read the word and pick its picture. A starter
deck becomes such a pool: each card is a word whose "picture" is its cue, which is

- English letters: the example's picture (phonics: 🍎 goes with "A a"),
- numbers: the number in Pashto digits (۷ goes with اووه),
- colours: a colour swatch; shapes: the drawn shape,
- days: the English name; months: the month's number.

Three more kinds are added here:

- ``next``: for decks with an order (alphabets, numbers, days, months), what comes after this?
- ``first``: Pashto letters: which letter does this example word start with? The other choices
  never appear in the word, so only one answer can be right.
- ``listen``: hear a teacher's recording of a card and pick it. Only for recorded cards.

Every item's choices come from a seed made of its id, so it looks the same on every tablet and
the hub can re-mark any answer. Practice is a study aid: answers are not stored as results and
never rank or label a child.
"""

import hashlib
import random
from dataclasses import dataclass

from mashal import orthography
from mashal.library import practice as engine
from mashal.library.content import Word
from mashal.library.exercises import Pool
from mashal.subjects.starter.decks import Card, Deck

# starter-rules-v1 (until Dec 2026) was the same without the spelling fold.
RULES_VERSION = "starter-rules-v2"
ROUND = 10  # items in one practice round
CHOICES = 3
KINDS = ("picture", "match", "next", "first", "listen")


@dataclass(frozen=True)
class Item:
    id: str
    kind: str
    key: str  # the card this item is about
    prompt: str  # a word, a cue, or "" (listen)
    choices: tuple[str, ...]
    answer: str
    # How to show prompt and choices: "text", "cue" (swatch, shape or picture) or "audio".
    prompt_as: str = "text"
    choices_as: str = "text"


def word_of(deck: Deck, card: Card) -> str:
    """The text a pupil picks for this card."""
    return card.face if deck.type.key in ("english_letters", "pashto_letters") else card.ps


def cue_of(deck: Deck, card: Card) -> str:
    return {
        "english_letters": card.picture,
        "numbers": card.digits,
        "colours": card.colour,
        "shapes": card.shape,
        "days": card.en,
        "months": card.digits,
    }.get(deck.type.key, "")


def pool_of(deck: Deck) -> Pool:
    """The deck as the library engine's word pool."""
    return Pool(
        {c.key: Word(c.key, word_of(deck, c), c.en, cue_of(deck, c), ()) for c in deck.cards}
    )


def _rng(item_id: str) -> random.Random:
    seed = int.from_bytes(hashlib.sha256(item_id.encode()).digest()[:8], "big")
    return random.Random(seed)  # noqa: S311 (layout only, not security)


def _pick(item_id: str, right: str, others: list[str]) -> tuple[str, ...]:
    rng = _rng(item_id)
    same = orthography.fold(right)
    others = list(dict.fromkeys(o for o in others if o and orthography.fold(o) != same))
    rng.shuffle(others)
    choices = [right, *others[: CHOICES - 1]]
    rng.shuffle(choices)
    return tuple(choices)


def eligible(deck: Deck, kind: str, card: Card, recorded: frozenset[str] = frozenset()) -> bool:
    i = deck.cards.index(card)
    if kind in ("picture", "match"):
        return bool(cue_of(deck, card))
    if kind == "next":
        return deck.type.ordered and i + 1 < len(deck.cards)
    if kind == "first":
        return deck.type.key == "pashto_letters" and card.example.startswith(card.face)
    if kind == "listen":
        return card.key in recorded
    return False


def item(deck: Deck, item_id: str, recorded: frozenset[str] = frozenset()) -> Item | None:
    """The item with this id, or None if there is no such item (any more)."""
    kind, _, key = item_id.partition(":")
    card = deck.card(key)
    if card is None or kind not in KINDS or not eligible(deck, kind, card, recorded):
        return None
    if kind in ("picture", "match"):
        it = engine.item(item_id, pool=pool_of(deck))
        if it is None:
            return None
        cue = "cue"
        return Item(
            item_id,
            kind,
            key,
            it.prompt,
            it.choices,
            it.answer,
            prompt_as=cue if kind == "picture" else "text",
            choices_as=cue if kind == "match" else "text",
        )
    words = [word_of(deck, c) for c in deck.cards]
    if kind == "next":
        i = deck.cards.index(card)
        right = words[i + 1]
        # Near neighbours make the better wrong answers: the card itself and the one before.
        near = [words[j] for j in (i, i - 1, i + 2) if 0 <= j < len(words)]
        others = near + words
        return Item(item_id, kind, key, word_of(deck, card), _pick(item_id, right, others), right)
    if kind == "first":
        others = [c.face for c in deck.cards if c.face not in card.example]
        return Item(item_id, kind, key, card.example, _pick(item_id, card.face, others), card.face)
    # listen
    return Item(
        item_id,
        kind,
        key,
        "",
        _pick(item_id, word_of(deck, card), words),
        word_of(deck, card),
        prompt_as="audio",
    )


def all_items(deck: Deck, recorded: frozenset[str] = frozenset()) -> list[str]:
    return [
        f"{kind}:{c.key}" for c in deck.cards for kind in KINDS if eligible(deck, kind, c, recorded)
    ]


def round_items(
    deck: Deck, seed: str, recorded: frozenset[str] = frozenset(), size: int = ROUND
) -> list[str]:
    """A round: ``size`` items from the deck, a different mix for each seed."""
    ids = all_items(deck, recorded)
    _rng(f"round:{seed}").shuffle(ids)
    return ids[:size]


def mark(it: Item, answer: str) -> bool:
    """Fixed rule: the answer must match exactly, once Peshawar and Afghan spellings are
    folded to one (``mashal.orthography.fold``)."""
    return orthography.fold(answer) == orthography.fold(it.answer)
