"""Fixed marking rules for maths answers: "maths-mark-1". No AI, no partial credit.

An answer is right or wrong by these rules, and nothing else:

- Pashto (۰-۹) and Arabic (٠-٩) digits count the same as 0-9. The Arabic decimal mark ٫
  counts as ".", and the minus signs − and ‐ count as "-". Spaces at the ends are ignored.
- Commas, ٬ and spaces between groups of three digits are thousands separators
  ("1,000,000" and "1 000 000" are 1000000). Any other comma is not a number.
- ``int``: the same whole number. A percent sign after a number (% or ٪) is ignored, for
  ``int`` and ``decimal``.
- ``decimal``: the same value, so "2.50" is right for 2.5, but "2.49" is not. No rounding.
- ``fraction``: "a/b", a mixed number "1 2/3", or a whole number. Equal fractions are right
  ("2/4" for 1/2) unless the question asks for the simplest form, when the fraction must be
  in lowest terms (a whole number or a mixed number may be given either way).
- ``ratio``: "a:b" (also "a∶b"), and it must be in lowest terms.
- ``time``: "h:mm" with minutes under 60, the same hours and minutes.
- ``choice``: the option chosen is the right one (pupils tap, so nothing is typed).

The rules are versioned. Every recorded attempt stores RULES, so a mark can always be
explained, and a change to these rules gets a new name.
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

RULES = "maths-mark-1"
KINDS = ("int", "decimal", "fraction", "ratio", "time", "choice")

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫−‐–∶", "01234567890123456789.---:")
_GROUPED = re.compile(r"^-?\d{1,3}([, ٬]\d{3})+(\.\d+)?$")
_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
_FRACTION = re.compile(r"^(-?\d+)\s*/\s*(\d+)$")
_MIXED = re.compile(r"^(-?\d+)\s+(\d+)\s*/\s*(\d+)$")
_RATIO = re.compile(r"^(\d+)\s*:\s*(\d+)$")
_TIME = re.compile(r"^(\d+)\s*:\s*(\d{2})$")


def normalise(text: str) -> str:
    return " ".join(str(text).translate(_DIGITS).split())


def parse_number(text: str) -> Decimal | None:
    s = normalise(text)
    if _GROUPED.match(s):
        s = re.sub(r"[, ٬]", "", s)
    if not _NUMBER.match(s):
        return None
    try:
        return Decimal(s)
    except InvalidOperation:  # pragma: no cover - the pattern already checked it
        return None


def parse_fraction(text: str) -> tuple[Fraction, bool] | None:
    """The value, and whether it was written in lowest terms."""
    s = normalise(text)
    if m := _MIXED.match(s):
        whole, num, den = (int(g) for g in m.groups())
        if den == 0 or num >= den:
            return None
        part = Fraction(num, den)
        value = whole - part if whole < 0 else whole + part
        return value, Fraction(num, den).denominator == den
    if m := _FRACTION.match(s):
        num, den = int(m.group(1)), int(m.group(2))
        if den == 0:
            return None
        value = Fraction(num, den)
        return value, value.denominator == den and value.numerator == num
    number = parse_number(s)
    if number is not None and number == number.to_integral_value():
        return Fraction(int(number)), True
    return None


@dataclass(frozen=True)
class Mark:
    correct: bool
    given: str  # what the pupil wrote, normalised (kept for the teacher to see)
    readable: bool  # False when the answer could not be read as the kind asked for


def mark(kind: str, expected: str, given: str, *, simplest: bool = False) -> Mark:
    """Mark one answer. ``expected`` is the canonical answer the generator gave."""
    g = normalise(given)
    if kind == "choice":
        return Mark(g == normalise(expected), g, bool(g))
    if kind == "int" or kind == "decimal":
        value = parse_number(g.removesuffix("%").removesuffix("٪").strip())
        if value is None or (kind == "int" and value != value.to_integral_value()):
            return Mark(False, g, False)
        return Mark(value == Decimal(expected), g, True)
    if kind == "fraction":
        parsed = parse_fraction(g)
        if parsed is None:
            return Mark(False, g, False)
        value, lowest = parsed
        ok = value == Fraction(expected) and (lowest or not simplest)
        return Mark(ok, g, True)
    if kind == "ratio":
        m, e = _RATIO.match(g), _RATIO.match(normalise(expected))
        if m is None or e is None:
            return Mark(False, g, False)
        return Mark(m.groups() == e.groups(), g, True)
    if kind == "time":
        m, e = _TIME.match(g), _TIME.match(normalise(expected))
        if m is None or e is None or int(m.group(2)) >= 60:
            return Mark(False, g, False)
        return Mark((int(m[1]), int(m[2])) == (int(e[1]), int(e[2])), g, True)
    raise ValueError(f"unknown answer kind {kind!r}")
