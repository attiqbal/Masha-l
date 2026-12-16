"""Starter decks: the cards behind each chart, read from the text teachers approve.

A deck is a core content item of kind ``exercise`` with ``data.starter`` naming its deck type.
Like the library's practice sets (mashal.library.exercises), the version body is the source of
truth, one card per line, columns split by ``|``, so a teacher reads and edits it on the
ordinary content page:

    pashto_letters   letter | letter name | sound (a hint for teachers) | example word | English
    english_letters  "A a" | sound | example word | Pashto meaning | picture
    numbers          1 | ۱ | Pashto word | English word
    colours          Pashto | English | colour (#rrggbb)
    shapes           Pashto | English | shape (one of SHAPES)
    days             Pashto | English | other names in use
    months           Pashto | English | month number in Pashto digits

Each card has a ``key`` that stays the same when its wording is edited (the letter, the
number, or the English name), so a teacher's recording stays attached to the right card.
A line that does not fit is skipped, not guessed at, and listed as a problem for teachers.

Every Pashto cell goes through the library's look-alike letter check, and the Pashto digits of
a number must match the number exactly. All bundled Pashto is developer-written and stays
marked "not yet checked" until a native speaker and a teacher have reviewed it.
"""

import re
from dataclasses import dataclass, field

from mashal.library.content import ContentError, check_pashto
from mashal.library.exercises import Problem

MAX_LINES = 120
PASHTO_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
ENGLISH_LETTER = re.compile(r"^([A-Z]) ([a-z])$")
SLUG = re.compile(r"[^a-z0-9]+")
# Shapes the hub can draw itself (templates/subjects/starter/_shape.html), no image files.
SHAPES = ("circle", "square", "triangle", "rectangle", "star", "oval", "heart", "diamond")


def pashto_digits(n: int) -> str:
    return "".join(PASHTO_DIGITS[int(c)] for c in str(n))


def slug(text: str) -> str:
    return SLUG.sub("-", text.strip().lower()).strip("-")


@dataclass(frozen=True)
class Card:
    """One card. ``face`` is the big text on the card and the answer in practice; ``say`` is
    what a teacher's recording should say. ``ps``/``en`` are the Pashto and English names."""

    key: str
    face: str
    ps: str = ""
    en: str = ""
    sound: str = ""  # letter decks: a hint for teachers on how the letter sounds
    example: str = ""  # letter decks: example word
    example_ps: str = ""  # English letters: the example word in Pashto
    picture: str = ""  # an emoji
    colour: str = ""  # colours: #rrggbb
    shape: str = ""  # shapes: one of SHAPES
    digits: str = ""  # numbers and months: Pashto digits
    note: str = ""  # days: other names in use
    say: str = ""

    @property
    def rtl(self) -> bool:
        return not ENGLISH_LETTER.match(self.face) and not self.face.isascii()


@dataclass(frozen=True)
class DeckType:
    key: str
    columns: tuple[str, ...]  # how a line is written, for the teacher's help text
    ordered: bool  # the cards have an order worth practising ("what comes next?")
    icon: str


DECK_TYPES = {
    d.key: d
    for d in (
        DeckType("pashto_letters", ("letter", "name", "sound", "example", "English"), True, "ا"),
        DeckType("english_letters", ("A a", "sound", "example", "Pashto", "picture"), True, "Aa"),
        DeckType("numbers", ("1", "۱", "Pashto", "English"), True, "۱۲۳"),
        DeckType("colours", ("Pashto", "English", "#rrggbb"), False, "🎨"),
        DeckType("shapes", ("Pashto", "English", "shape"), False, "🔺"),
        DeckType("days", ("Pashto", "English", "other names"), True, "📅"),
        DeckType("months", ("Pashto", "English", "month number"), True, "🗓️"),
    )
}
# The order decks appear in on the pupil's starter page.
DECK_ORDER = tuple(DECK_TYPES)


@dataclass(frozen=True)
class Deck:
    type: DeckType
    cards: tuple[Card, ...] = ()
    problems: tuple[Problem, ...] = field(default=())

    def card(self, key: str) -> Card | None:
        return next((c for c in self.cards if c.key == key), None)


def _need(parts: list[str], n: int, how: tuple[str, ...]) -> None:
    if len(parts) < n or not all(parts[:n]):
        raise ContentError("write: " + " | ".join(how))


def _ps(text: str) -> str:
    check_pashto(text, "pashto")
    return text


def _pashto_letter(parts: list[str], how) -> Card:
    _need(parts, 4, how)
    letter, name, sound, example = parts[:4]
    if len(letter) != 1:
        raise ContentError("the first column is one letter")
    _ps(letter + name + example)
    if letter not in example:
        raise ContentError(f"the example does not contain {letter}")
    en = parts[4] if len(parts) > 4 else ""
    return Card(letter, letter, ps=name, en=en, sound=sound, example=example, say=letter)


def _english_letter(parts: list[str], how) -> Card:
    _need(parts, 3, how)
    face, sound, example = parts[:3]
    m = ENGLISH_LETTER.match(face)
    if not m or m.group(1).lower() != m.group(2):
        raise ContentError("write the capital and small letter, like: A a")
    if not example.isascii() or m.group(2) not in example.lower():
        raise ContentError(f"the example word should contain {m.group(2)}")
    example_ps = _ps(parts[3]) if len(parts) > 3 else ""
    picture = parts[4] if len(parts) > 4 else ""
    return Card(
        m.group(2),
        face,
        en=example,
        sound=sound,
        example=example,
        example_ps=example_ps,
        picture=picture,
        say=face,
    )


def _number(parts: list[str], how) -> Card:
    _need(parts, 3, how)
    number, digits, word = parts[:3]
    if not number.isascii() or not number.isdigit() or not 0 <= int(number) <= 1000:
        raise ContentError("the first column is a number, like 7")
    n = int(number)
    if digits != pashto_digits(n):
        raise ContentError(f"{n} in Pashto digits is {pashto_digits(n)}")
    _ps(word)
    en = parts[3] if len(parts) > 3 else ""
    return Card(str(n), digits, ps=word, en=en, digits=digits, say=word)


def _named(parts: list[str], how) -> tuple[str, str, str]:
    _need(parts, 2, how)
    ps, en = _ps(parts[0]), parts[1]
    key = slug(en)
    if not key:
        raise ContentError("give the English name too")
    return ps, en, (parts[2] if len(parts) > 2 else "")


def _colour(parts, how) -> Card:
    ps, en, colour = _named(parts, how)
    if not COLOUR.match(colour):
        raise ContentError("give the colour as #rrggbb, like #d62828")
    return Card(slug(en), ps, ps=ps, en=en, colour=colour.lower(), say=ps)


def _shape(parts, how) -> Card:
    ps, en, shape = _named(parts, how)
    if shape not in SHAPES:
        raise ContentError("the shape is one of: " + ", ".join(SHAPES))
    return Card(slug(en), ps, ps=ps, en=en, shape=shape, say=ps)


def _day(parts, how) -> Card:
    ps, en, note = _named(parts, how)
    if note:
        _ps(note)
    return Card(slug(en), ps, ps=ps, en=en, note=note, say=ps)


def _month(parts, how) -> Card:
    ps, en, digits = _named(parts, how)
    if digits and digits not in {pashto_digits(n) for n in range(1, 13)}:
        raise ContentError("the month number is ۱ to ۱۲, in Pashto digits")
    return Card(slug(en), ps, ps=ps, en=en, digits=digits, say=ps)


_PARSERS = {
    "pashto_letters": _pashto_letter,
    "english_letters": _english_letter,
    "numbers": _number,
    "colours": _colour,
    "shapes": _shape,
    "days": _day,
    "months": _month,
}


def parse(deck_type: str, body: str) -> Deck:
    """The cards of a deck, and the lines that could not be used."""
    dtype = DECK_TYPES.get(deck_type)
    if dtype is None:
        return Deck(DeckType(deck_type, (), False, ""), (), (Problem(0, "", "not a starter deck"),))
    cards: dict[str, Card] = {}
    problems: list[Problem] = []
    lines = [(n, raw.strip()) for n, raw in enumerate(body.splitlines(), 1) if raw.strip()]
    for n, line in lines[:MAX_LINES]:
        parts = [p.strip() for p in line.split("|")]
        try:
            card = _PARSERS[deck_type](parts, dtype.columns)
            if card.key in cards:
                raise ContentError(f"{card.face} is already in this deck")
            cards[card.key] = card
        except ContentError as exc:
            problems.append(Problem(n, line, str(exc).removeprefix("pashto: ")))
    if len(lines) > MAX_LINES:
        problems.append(Problem(MAX_LINES + 1, "", f"only the first {MAX_LINES} lines are used"))
    return Deck(dtype, tuple(cards.values()), tuple(problems))
