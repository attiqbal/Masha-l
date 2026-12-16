"""Letter and word practice: fixed marking rules and a fixed review schedule. No AI.

Six kinds of item. Five are built from one practice word, one from one letter:

- ``picture``: see a picture, pick the word (three choices).
- ``match``: read a word, pick its picture (three choices).
- ``first``: which letter does this word start with? (four choices, mostly look-alike letters,
  because those are the ones children mix up).
- ``missing``: one letter of the word is replaced by a joining stroke; pick the letter.
- ``build``: tap the letters in order to build the word.
- ``shape``: a letter in its joined (middle or end) shape; pick the letter on its own.

An item's choices come from a seed made of its id, so the same item always looks the same on
every device and the server can re-mark any answer. Marking is an exact match after folding
Peshawar and Afghan spellings to one (``mashal.orthography.fold``), nothing else; no wrong choice
is offered that folds to the same text as the right one.

Rules history: practice-rules-v2 matched exactly with no spelling fold.

Practice is a study aid: its results are never a reading score and never rank a child.

The schedule (``leitner-v1``) uses five boxes. A right answer moves the item up a box and it
waits longer; a wrong one sends it back to box 1, due again straight away.
"""

import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from mashal import orthography
from mashal.library.content import Letter, Word
from mashal.library.exercises import Pool, bundled_pool

RULES_VERSION = "practice-rules-v3"
SCHEDULE_VERSION = "leitner-v1"
BOX_DAYS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 21}
TOP_BOX = 5
WORD_KINDS = ("picture", "match", "first", "missing", "build")
KINDS = (*WORD_KINDS, "shape")
ZWJ = "\u200d"
TATWEEL = "\u0640"  # joining stroke: stands in for the missing letter and keeps the word joined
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
    "یيېۍئے",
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


def _first(pool: Pool, word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    first = word.letters[0]
    choices = _letter_choices(pool, rng, first, final=len(word.letters) == 1)
    return Item(item_id, "first", word.id, word.word, tuple(choices), first)


def _picture(pool: Pool, word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    same = orthography.fold(word.word)
    others = [
        w.word for w in pool.words.values() if w.id != word.id and orthography.fold(w.word) != same
    ]
    rng.shuffle(others)
    choices = [word.word, *others[:2]]
    rng.shuffle(choices)
    return Item(item_id, "picture", word.id, word.picture, tuple(choices), word.word)


# The ye letters differ only at the end of a word; at the start or in the middle ی and ي
# (and often ې) look the same, so they cannot be told apart there. ے only ends a word.
YE = "یيېۍئے"


def _letter_choices(pool: Pool, rng: random.Random, right: str, final: bool = False) -> list[str]:
    """The right letter and three others, mostly look-alikes. Away from the end of a word,
    no other ye letter is offered next to a ye letter, since they would look the same."""
    clash = set(YE) if (right in YE and not final) else set()
    # Letters that differ only by spelling convention (ی ي ے) are never both offered.
    same = orthography.fold(right)
    clash |= {c for c in YE if orthography.fold(c) == same}
    clash.discard(right)
    near = [c for c in _lookalikes(right) if c != right and c not in clash]
    rng.shuffle(near)
    pool = [
        x.letter
        for x in pool.letters
        if x.letter != right and x.letter not in near and x.letter not in clash
    ]
    rng.shuffle(pool)
    # No two choices may fold to the same letter (ی and ي look the same at the start).
    distinct = {orthography.fold(c): c for c in reversed(near[:2] + pool)}
    others = [c for c in dict.fromkeys(near[:2] + pool) if distinct.get(orthography.fold(c)) == c]
    choices = [right, *others[:3]]
    rng.shuffle(choices)
    return choices


def _match(pool: Pool, word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    others = [w.picture for w in pool.words.values() if w.id != word.id and w.picture]
    rng.shuffle(others)
    choices = [word.picture, *others[:2]]
    rng.shuffle(choices)
    return Item(item_id, "match", word.id, word.word, tuple(choices), word.picture)


def _missing(pool: Pool, word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    pos = _rng(item_id + "#pos").randrange(len(word.letters))
    right = word.letters[pos]
    final = pos == len(word.letters) - 1
    shown = "".join(TATWEEL if i == pos else c for i, c in enumerate(word.letters))
    choices = _letter_choices(pool, rng, right, final=final)
    return Item(item_id, "missing", word.id, shown, tuple(choices), right)


def _shape(pool: Pool, letter: Letter, item_id: str) -> Item:
    rng = _rng(item_id)
    l_ = letter.letter
    # Ye letters are shown in their end shape, the only one that tells them apart.
    middle = letter.joins_left and l_ not in YE
    joined = ZWJ + l_ + ZWJ if middle else ZWJ + l_
    return Item(
        item_id, "shape", "", joined, tuple(_letter_choices(pool, rng, l_, final=not middle)), l_
    )


def _build(pool: Pool, word: Word, item_id: str) -> Item:
    rng = _rng(item_id)
    tiles = list(word.letters)
    for _ in range(10):  # avoid handing over the answer already in order
        rng.shuffle(tiles)
        if tuple(tiles) != word.letters:
            break
    return Item(item_id, "build", word.id, "", tuple(tiles), word.word)


def eligible(kind: str, word: Word) -> bool:
    if kind in ("picture", "match"):
        return bool(word.picture)
    if kind == "missing":
        return len(word.letters) >= 3
    if kind == "build":
        return 2 <= len(word.letters) <= MAX_BUILD_LETTERS and len(set(word.letters)) > 1
    return True


def item(
    item_id: str, hidden: frozenset[str] = frozenset(), pool: Pool | None = None
) -> Item | None:
    """The item with this id, or None if no such item exists (any more).

    ``pool`` is what the pupil's school has published (``exercises.pool``); the bundled words
    and letters when not given.

    ``hidden`` holds word ids and letters a Pashto reviewer has said need a fix; items built
    from them are withdrawn until the fix is made."""
    pool = pool if pool is not None else bundled_pool()
    kind, _, key = item_id.partition(":")
    if key in hidden:
        return None
    if kind == "shape":
        letter = pool.letter(key)
        return _shape(pool, letter, item_id) if letter is not None else None
    word = pool.words.get(key)
    if word is None or kind not in WORD_KINDS or not eligible(kind, word):
        return None
    makers = {
        "first": _first,
        "picture": _picture,
        "match": _match,
        "missing": _missing,
        "build": _build,
    }
    return makers[kind](pool, word, item_id)


def curriculum(hidden: frozenset[str] = frozenset(), pool: Pool | None = None) -> list[str]:
    """Every item id in the order new items are introduced: word by word, easiest kind first,
    with one letter-shape item after each word, in alphabet order."""
    pool = pool if pool is not None else bundled_pool()
    words_ = [w for w in pool.words.values() if w.id not in hidden]
    shapes = [f"shape:{x.letter}" for x in pool.letters if x.letter not in hidden]
    out: list[str] = []
    for i, w in enumerate(words_):
        out += [f"{kind}:{w.id}" for kind in WORD_KINDS if eligible(kind, w)]
        if i < len(shapes):
            out.append(shapes[i])
    out += shapes[len(words_) :]
    return list(dict.fromkeys(out))


def mark(it: Item, answer: str) -> bool:
    """Fixed rule: the answer must match exactly, once spellings are folded."""
    return orthography.fold(answer) == orthography.fold(it.answer)
