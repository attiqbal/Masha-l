"""Letter and word practice: fixed marking rules and a fixed review schedule. No AI.

Three kinds of item, each built from one practice word:

- ``picture``: see a picture, pick the word (three choices).
- ``first``: which letter does this word start with? (four choices, mostly look-alike letters,
  because those are the ones children mix up).
- ``build``: tap the letters in order to build the word.

An item's choices come from a seed made of its id, so the same item always looks the same on
every device and the server can re-mark any answer. Marking is an exact match, nothing else.

Practice is a study aid: its results are never a reading score and never rank a child.

The schedule (``leitner-v1``) uses five boxes. A right answer moves the item up a box and it
waits longer; a wrong one sends it back to box 1, due again straight away.
"""

import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from mashal.library.content import Word, letters, words

RULES_VERSION = "practice-rules-v1"
SCHEDULE_VERSION = "leitner-v1"
BOX_DAYS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 21}
TOP_BOX = 5
KINDS = ("picture", "first", "build")
MAX_BUILD_LETTERS = 6

# Letters that share a shape and differ only by dots or a ring.
LOOKALIKES = (
    "بپتټث",
    "جچحخڅځ",
    "دډذ",
    "رړزژږ",
    "سشښ",
    "صض",
    "طظ",
    "عغ",
    "فق",
    "کګ",
    "نڼ",
    "یيېۍئ",
)


def next_state(box: int, correct: bool, now: datetime) -> tuple[int, datetime]:
    """The new box and due time after an answer."""
    new_box = min(box + 1, TOP_BOX) if correct else 1
    return new_box, now + timedelta(days=BOX_DAYS[new_box])


@dataclass(frozen=True)
class Item:
    id: str
    kind: str
    word_id: str
    prompt: str  # what the pupil sees: a picture, or the word
    choices: tuple[str, ...]  # tap targets (letters for "build", in shuffled order)
    answer: str

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "prompt": self.prompt,
            "choices": list(self.choices),
            "answer": self.answer,
        }


def _rng(item_id: str) -> random.Random:
    seed = int.from_bytes(hashlib.sha256(item_id.encode()).digest()[:8], "big")
    return random.Random(seed)  # noqa: S311 (layout only, not security)


def _lookalikes(letter: str) -> str:
    for group in LOOKALIKES:
        if letter in group:
            return group.replace(letter, "")
    return ""


def _first(word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    first = word.letters[0]
    near = [c for c in _lookalikes(first) if c != first]
    rng.shuffle(near)
    pool = [x.letter for x in letters() if x.letter != first and x.letter not in near]
    rng.shuffle(pool)
    distractors = list(dict.fromkeys(near[:2] + pool))[:3]
    choices = [first, *distractors]
    rng.shuffle(choices)
    return Item(item_id, "first", word.id, word.word, tuple(choices), first)


def _picture(word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    others = [w.word for w in words().values() if w.id != word.id]
    rng.shuffle(others)
    choices = [word.word, *others[:2]]
    rng.shuffle(choices)
    return Item(item_id, "picture", word.id, word.picture, tuple(choices), word.word)


def _build(word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    tiles = list(word.letters)
    for _ in range(10):  # avoid handing over the answer already in order
        rng.shuffle(tiles)
        if tuple(tiles) != word.letters:
            break
    return Item(item_id, "build", word.id, "", tuple(tiles), word.word)


def eligible(kind: str, word: Word) -> bool:
    if kind == "picture":
        return bool(word.picture)
    if kind == "build":
        return 2 <= len(word.letters) <= MAX_BUILD_LETTERS and len(set(word.letters)) > 1
    return True


def item(item_id: str) -> Item | None:
    """The item with this id, or None if no such item exists (any more)."""
    kind, _, word_id = item_id.partition(":")
    word = words().get(word_id)
    if word is None or kind not in KINDS or not eligible(kind, word):
        return None
    return {"first": _first, "picture": _picture, "build": _build}[kind](word, item_id)


def curriculum() -> list[str]:
    """Every item id in the order new items are introduced: word by word, easiest kind first."""
    return [f"{kind}:{w.id}" for w in words().values() for kind in KINDS if eligible(kind, w)]


def mark(it: Item, answer: str) -> bool:
    """Fixed rule: the answer must match exactly."""
    return answer == it.answer
