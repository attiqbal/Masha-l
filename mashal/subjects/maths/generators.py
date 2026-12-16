"""Question generators: numbers and answers made by code, words written by teachers.

A generator picks numbers with a seeded random source and works out the answer exactly
(whole numbers, ``Fraction`` and ``Decimal``, never floats). It returns the values to put
into the wording of the practice set, the canonical answer, the answer kind for
``marking.mark`` and a worked solution in numbers only (so it needs no translation).

The wording is not here. It is the ``prompt_ps`` / ``prompt_en`` text of a practice set, a
content item that teachers check and approve like any story (see ``practice.py``). So a
teacher can reword a question without touching code, and pupils never see unapproved text.

Same seed, same questions: the server makes a pupil's questions again from the seed when the
answers come back, so the right answers never go to the tablet. A change to any generator
that changes its questions must change GENERATORS_VERSION.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import gcd, lcm

GENERATORS_VERSION = "maths-gen-1"


@dataclass(frozen=True)
class Question:
    values: dict[str, str]
    answer: str
    kind: str
    options: tuple[str, ...] = ()
    simplest: bool = False
    steps: tuple[str, ...] = field(default=())


Gen = Callable[[random.Random], Question]
GENERATORS: dict[str, Gen] = {}


def gen(key: str) -> Callable[[Gen], Gen]:
    def register(fn: Gen) -> Gen:
        GENERATORS[key] = fn
        return fn

    return register


def n(x: int | Decimal) -> str:
    """A number as shown to pupils: thousands grouped with commas from 10,000 up."""
    if isinstance(x, Decimal):
        s = format(x.normalize(), "f")
        whole, _, frac = s.partition(".")
        return (f"{int(whole):,}" if abs(int(whole)) >= 10000 else whole) + (
            "." + frac if frac else ""
        )
    return f"{x:,}" if abs(x) >= 10000 else str(x)


def fr(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def dec(x: Decimal) -> str:
    return format(x.normalize(), "f")


def _choices(rng: random.Random, right: int, spread: int, k: int = 4) -> tuple[str, ...]:
    opts = {right}
    while len(opts) < k:
        cand = right + rng.randint(-spread, spread)
        if cand > 0:
            opts.add(cand)
    out = sorted(opts)
    return tuple(str(o) for o in out)


# --- Grade 5: number -------------------------------------------------------------------


@gen("g5-place-value")
def _place_value(rng: random.Random) -> Question:
    number = rng.randint(100_000, 999_999)
    digits = str(number)
    # A digit that appears once, so "the digit 7" names one place.
    unique = [i for i, d in enumerate(digits) if d != "0" and digits.count(d) == 1]
    while not unique:
        number = rng.randint(100_000, 999_999)
        digits = str(number)
        unique = [i for i, d in enumerate(digits) if d != "0" and digits.count(d) == 1]
    pos = rng.choice(unique)
    place = 10 ** (5 - pos)
    value = int(digits[pos]) * place
    return Question(
        {"number": n(number), "digit": digits[pos]},
        str(value),
        "int",
        steps=(f"{digits[pos]} × {n(place)} = {n(value)}",),
    )


@gen("g5-compare")
def _compare(rng: random.Random) -> Question:
    a = rng.randint(100_000, 999_999)
    # Same first digits, so the pupil has to look past the first place.
    cut = rng.randint(2, 4)
    b = int(str(a)[:cut] + "".join(str(rng.randint(0, 9)) for _ in range(6 - cut)))
    while b == a:
        b = rng.randint(100_000, 999_999)
    big = max(a, b)
    return Question({"a": n(a), "b": n(b)}, n(big), "choice", options=(n(a), n(b)))


@gen("g5-round")
def _round(rng: random.Random) -> Question:
    number = rng.randint(1_000, 99_999)
    to = rng.choice((10, 100, 1000))
    rounded = int((Decimal(number) / to).quantize(Decimal(1), ROUND_HALF_UP)) * to
    return Question({"number": n(number), "to": n(to)}, str(rounded), "int")


@gen("g5-pattern")
def _pattern(rng: random.Random) -> Question:
    start = rng.randint(1, 50) * rng.choice((1, 10, 100))
    step = rng.choice((25, 50, 100, 250, 500, 1000, 5000))
    if rng.random() < 0.4 and start > 5 * step:
        step = -step
    seq = [start + i * step for i in range(5)]
    return Question(
        {"sequence": "، ".join(str(x) for x in seq[:4])},  # ungrouped: commas would confuse
        str(seq[4]),
        "int",
        steps=(f"{n(seq[3])} {'+' if step > 0 else '−'} {n(abs(step))} = {n(seq[4])}",),
    )


# --- Grade 5: operations ---------------------------------------------------------------


@gen("g5-add")
def _add(rng: random.Random) -> Question:
    a, b = rng.randint(10_000, 499_999), rng.randint(10_000, 499_999)
    return Question({"a": n(a), "b": n(b)}, str(a + b), "int")


@gen("g5-sub")
def _sub(rng: random.Random) -> Question:
    a = rng.randint(100_000, 999_999)
    b = rng.randint(10_000, a - 1)
    return Question({"a": n(a), "b": n(b)}, str(a - b), "int")


@gen("g5-mul")
def _mul(rng: random.Random) -> Question:
    a, b = rng.randint(100, 999), rng.randint(11, 99)
    tens, ones = b - b % 10, b % 10
    return Question(
        {"a": n(a), "b": n(b)},
        str(a * b),
        "int",
        steps=(
            f"{a} × {tens} = {n(a * tens)}",
            f"{a} × {ones} = {n(a * ones)}",
            f"{n(a * tens)} + {n(a * ones)} = {n(a * b)}",
        ),
    )


@gen("g5-div")
def _div(rng: random.Random) -> Question:
    b = rng.choice((rng.randint(2, 9), rng.randint(11, 99)))
    q = rng.randint(100, 99_999 // b)
    return Question({"a": n(b * q), "b": n(b)}, str(q), "int", steps=(f"{q} × {b} = {n(b * q)}",))


def _two_numbers_sharing(rng: random.Random) -> tuple[int, int]:
    common = rng.choice((2, 3, 4, 5, 6, 8, 9, 10, 12))
    a, b = rng.sample(range(2, 10), 2)
    return common * a, common * b


@gen("g5-hcf")
def _hcf(rng: random.Random) -> Question:
    a, b = _two_numbers_sharing(rng)
    while a > 99 or b > 99:
        a, b = _two_numbers_sharing(rng)
    return Question({"a": str(a), "b": str(b)}, str(gcd(a, b)), "int")


@gen("g5-lcm")
def _lcm(rng: random.Random) -> Question:
    a, b = rng.sample((2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20), 2)
    return Question({"a": str(a), "b": str(b)}, str(lcm(a, b)), "int")


# --- Grade 5: fractions ----------------------------------------------------------------


def _proper(rng: random.Random, dens: tuple[int, ...] = (2, 3, 4, 5, 6, 8, 10, 12)) -> Fraction:
    d = rng.choice(dens)
    return Fraction(rng.randint(1, d - 1), d)


def _unlike_pair(rng: random.Random) -> tuple[Fraction, Fraction]:
    x, y = _proper(rng), _proper(rng)
    while x.denominator == y.denominator:
        y = _proper(rng)
    return x, y


def _common_steps(x: Fraction, y: Fraction, op: str, result: Fraction) -> tuple[str, ...]:
    d = lcm(x.denominator, y.denominator)
    xa, ya = x.numerator * d // x.denominator, y.numerator * d // y.denominator
    raw = f"{xa + ya if op == '+' else xa - ya}/{d}"
    return (f"{fr(x)} {op} {fr(y)} = {xa}/{d} {op} {ya}/{d} = {raw}", f"= {fr(result)}")


@gen("g5-frac-add")
def _frac_add(rng: random.Random) -> Question:
    x, y = _unlike_pair(rng)
    r = x + y
    return Question(
        {"a": fr(x), "b": fr(y)},
        fr(r),
        "fraction",
        simplest=True,
        steps=_common_steps(x, y, "+", r),
    )


@gen("g5-frac-sub")
def _frac_sub(rng: random.Random) -> Question:
    x, y = _unlike_pair(rng)
    x, y = max(x, y), min(x, y)
    r = x - y
    return Question(
        {"a": fr(x), "b": fr(y)},
        fr(r),
        "fraction",
        simplest=True,
        steps=_common_steps(x, y, "−", r),
    )


@gen("g5-frac-mul")
def _frac_mul(rng: random.Random) -> Question:
    x, y = _proper(rng), _proper(rng)
    r = x * y
    raw = f"{x.numerator * y.numerator}/{x.denominator * y.denominator}"
    return Question(
        {"a": fr(x), "b": fr(y)},
        fr(r),
        "fraction",
        simplest=True,
        steps=(f"{fr(x)} × {fr(y)} = {raw}", f"= {fr(r)}"),
    )


@gen("g5-frac-div")
def _frac_div(rng: random.Random) -> Question:
    x, y = _proper(rng), _proper(rng)
    r = x / y
    flip = f"{y.denominator}/{y.numerator}"
    return Question(
        {"a": fr(x), "b": fr(y)},
        fr(r),
        "fraction",
        simplest=True,
        steps=(f"{fr(x)} ÷ {fr(y)} = {fr(x)} × {flip}", f"= {fr(r)}"),
    )


# --- Grade 5: decimals and percentages -------------------------------------------------


def _d(rng: random.Random, lo: int, hi: int, places: int) -> Decimal:
    return Decimal(rng.randint(lo, hi)) / (10**places)


@gen("g5-dec-add")
def _dec_add(rng: random.Random) -> Question:
    a, b = _d(rng, 100, 99_999, rng.choice((1, 2, 3))), _d(rng, 100, 99_999, rng.choice((1, 2)))
    return Question({"a": dec(a), "b": dec(b)}, dec(a + b), "decimal")


@gen("g5-dec-pow10")
def _dec_pow10(rng: random.Random) -> Question:
    a = _d(rng, 101, 999, 2)
    p = rng.choice((10, 100, 1000))
    if rng.random() < 0.5:
        return Question({"a": dec(a), "op": "×", "p": n(p)}, dec(a * p), "decimal")
    return Question({"a": dec(a), "op": "÷", "p": n(p)}, dec(a / p), "decimal")


@gen("g5-dec-round")
def _dec_round(rng: random.Random) -> Question:
    a = _d(rng, 1001, 99_999, 3)
    places = rng.choice((1, 2))
    r = a.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    return Question({"a": dec(a), "places": str(places)}, dec(r), "decimal")


@gen("g5-frac-to-dec")
def _frac_to_dec(rng: random.Random) -> Question:
    d = rng.choice((2, 4, 5, 8, 10, 20, 25, 50))
    x = Fraction(rng.randint(1, d - 1), d)
    value = Decimal(x.numerator) / Decimal(x.denominator)
    return Question(
        {"a": fr(x)},
        dec(value),
        "decimal",
        steps=(f"{x.numerator} ÷ {x.denominator} = {dec(value)}",),
    )


@gen("g5-percent-of")
def _percent_of(rng: random.Random) -> Question:
    p = rng.choice((10, 20, 25, 50, 75, 5, 15, 40))
    whole = rng.choice(range(20, 1001, 20))
    r = Decimal(p * whole) / 100
    return Question(
        {"p": str(p), "whole": n(whole)},
        dec(r),
        "decimal",
        steps=(f"{p}/100 × {n(whole)} = {dec(r)}",),
    )


# --- Grade 5: measurement --------------------------------------------------------------

_LENGTH = (("km", "m", 1000), ("m", "cm", 100), ("cm", "mm", 10))


@gen("g5-length")
def _length(rng: random.Random) -> Question:
    big, small, factor = rng.choice(_LENGTH)
    whole, part = rng.randint(1, 20), rng.randint(1, factor - 1)
    return Question(
        {"big": str(whole), "big_unit": big, "small": str(part), "small_unit": small},
        str(whole * factor + part),
        "int",
        steps=(f"{whole} × {factor} + {part} = {whole * factor + part}",),
    )


_TIME_UNITS = (
    ("hours", "minutes", 60),
    ("minutes", "seconds", 60),
    ("weeks", "days", 7),
    ("years", "months", 12),
)


@gen("g5-time-units")
def _time_units(rng: random.Random) -> Question:
    big, small, factor = rng.choice(_TIME_UNITS)
    whole, part = rng.randint(1, 12), rng.randint(1, factor - 1)
    return Question(
        {"big": str(whole), "big_unit": big, "small": str(part), "small_unit": small},
        str(whole * factor + part),
        "int",
        steps=(f"{whole} × {factor} + {part} = {whole * factor + part}",),
    )


@gen("g5-time-add")
def _time_add(rng: random.Random) -> Question:
    h1, m1 = rng.randint(1, 9), rng.randint(10, 59)
    h2, m2 = rng.randint(1, 5), rng.randint(10, 59)
    total = (h1 + h2) * 60 + m1 + m2
    return Question(
        {"a": f"{h1}:{m1:02d}", "b": f"{h2}:{m2:02d}"},
        f"{total // 60}:{total % 60:02d}",
        "time",
        steps=(f"{m1} + {m2} = {m1 + m2}", f"{h1} + {h2} = {h1 + h2}"),
    )


@gen("g5-unitary")
def _unitary(rng: random.Random) -> Question:
    each = rng.randint(5, 120)
    some, many = rng.randint(2, 9), rng.randint(10, 30)
    return Question(
        {"some": str(some), "cost": n(each * some), "many": str(many)},
        str(each * many),
        "int",
        steps=(f"{n(each * some)} ÷ {some} = {each}", f"{each} × {many} = {n(each * many)}"),
    )


# --- Grade 5: geometry -----------------------------------------------------------------

ANGLE_KINDS = ("acute", "right", "obtuse", "straight", "reflex")


@gen("g5-angle-type")
def _angle_type(rng: random.Random) -> Question:
    kind = rng.choice(ANGLE_KINDS)
    deg = {
        "acute": rng.randint(5, 85),
        "right": 90,
        "obtuse": rng.randint(95, 175),
        "straight": 180,
        "reflex": rng.randint(190, 350),
    }[kind]
    return Question({"degrees": str(deg)}, kind, "choice", options=ANGLE_KINDS)


@gen("g5-angle-pair")
def _angle_pair(rng: random.Random) -> Question:
    total = rng.choice((90, 180))
    a = rng.randint(10, total - 10)
    return Question(
        {"total": str(total), "a": str(a)},
        str(total - a),
        "int",
        steps=(f"{total} − {a} = {total - a}",),
    )


@gen("g5-perimeter")
def _perimeter(rng: random.Random) -> Question:
    ln, w = rng.randint(3, 60), rng.randint(2, 40)
    return Question(
        {"l": str(ln), "w": str(w)},
        str(2 * (ln + w)),
        "int",
        steps=(f"2 × ({ln} + {w}) = {2 * (ln + w)}",),
    )


@gen("g5-area")
def _area(rng: random.Random) -> Question:
    ln, w = rng.randint(3, 40), rng.randint(2, 25)
    return Question(
        {"l": str(ln), "w": str(w)}, str(ln * w), "int", steps=(f"{ln} × {w} = {ln * w}",)
    )


# --- Grade 5: data ---------------------------------------------------------------------


@gen("g5-average")
def _average(rng: random.Random) -> Question:
    k = rng.randint(3, 6)
    mean = rng.randint(30, 80)  # high enough that the last value stays positive
    vals = [mean + rng.randint(-5, 5) for _ in range(k - 1)]
    vals.append(mean * k - sum(vals))
    total = sum(vals)
    return Question(
        {"values": ", ".join(str(v) for v in vals)},
        str(total // k),
        "int",
        steps=(f"{' + '.join(map(str, vals))} = {total}", f"{total} ÷ {k} = {total // k}"),
    )


@gen("g5-bar-read")
def _bar_read(rng: random.Random) -> Question:
    labels = ("A", "B", "C", "D")
    counts = [rng.randint(1, 9) for _ in labels]
    i, j = rng.sample(range(4), 2)
    while counts[i] == counts[j]:
        counts[j] = rng.randint(1, 9)
    chart = "\n".join(f"{lab} {'■' * c}" for lab, c in zip(labels, counts, strict=True))
    return Question(
        {"chart": chart, "x": labels[i], "y": labels[j]},
        str(abs(counts[i] - counts[j])),
        "int",
        steps=(
            f"{max(counts[i], counts[j])} − {min(counts[i], counts[j])}"
            f" = {abs(counts[i] - counts[j])}",
        ),
    )


# --- Grade 5: money (Pakistani rupees) -------------------------------------------------


@gen("g5-money-total")
def _money_total(rng: random.Random) -> Question:
    a, b, c = (rng.randint(2, 99) * 5 for _ in range(3))
    return Question(
        {"a": n(a), "b": n(b), "c": n(c)},
        str(a + b + c),
        "int",
        steps=(f"{a} + {b} + {c} = {a + b + c}",),
    )


@gen("g5-money-change")
def _money_change(rng: random.Random) -> Question:
    note = rng.choice((100, 500, 1000, 5000))
    cost = rng.randint(1, note // 5 - 1) * 5
    return Question(
        {"note": n(note), "cost": n(cost)},
        str(note - cost),
        "int",
        steps=(f"{n(note)} − {n(cost)} = {n(note - cost)}",),
    )


@gen("g5-money-saving")
def _money_saving(rng: random.Random) -> Question:
    each, weeks = rng.choice((10, 20, 25, 50, 100)), rng.randint(3, 20)
    return Question(
        {"each": str(each), "weeks": str(weeks)},
        str(each * weeks),
        "int",
        steps=(f"{each} × {weeks} = {each * weeks}",),
    )


# --- Grade 6 ---------------------------------------------------------------------------


def _signed(x: int) -> str:
    return f"({x})" if x < 0 else str(x)


@gen("g6-int-add")
def _int_add(rng: random.Random) -> Question:
    a, b = rng.randint(-50, 50), rng.randint(-50, -1)
    if rng.random() < 0.5:
        a, b = b, a
    return Question({"a": _signed(a), "b": _signed(b)}, str(a + b), "int")


@gen("g6-int-sub")
def _int_sub(rng: random.Random) -> Question:
    a, b = rng.randint(-30, 30), rng.randint(-30, 30)
    return Question(
        {"a": _signed(a), "b": _signed(b)},
        str(a - b),
        "int",
        steps=(f"{_signed(a)} − {_signed(b)} = {_signed(a)} + {_signed(-b)} = {a - b}",),
    )


def _is_prime(k: int) -> bool:
    return k > 1 and all(k % d for d in range(2, int(k**0.5) + 1))


@gen("g6-prime")
def _prime(rng: random.Random) -> Question:
    want = rng.random() < 0.5
    k = rng.randint(2, 99)
    while _is_prime(k) != want:
        k = rng.randint(2, 99)
    return Question(
        {"number": str(k)},
        "prime" if _is_prime(k) else "not_prime",
        "choice",
        options=("prime", "not_prime"),
    )


@gen("g6-bodmas")
def _bodmas(rng: random.Random) -> Question:
    a, b, c, d = rng.randint(2, 20), rng.randint(2, 9), rng.randint(2, 9), rng.randint(1, 30)
    form = rng.randint(0, 2)
    if form == 0:
        return Question(
            {"expr": f"{a} + {b} × {c}"},
            str(a + b * c),
            "int",
            steps=(f"{b} × {c} = {b * c}", f"{a} + {b * c} = {a + b * c}"),
        )
    if form == 1:
        return Question(
            {"expr": f"({a} + {b}) × {c}"},
            str((a + b) * c),
            "int",
            steps=(f"{a} + {b} = {a + b}", f"{a + b} × {c} = {(a + b) * c}"),
        )
    return Question(
        {"expr": f"{b * c} ÷ {b} + {d}"},
        str(c + d),
        "int",
        steps=(f"{b * c} ÷ {b} = {c}", f"{c} + {d} = {c + d}"),
    )


@gen("g6-ratio")
def _ratio(rng: random.Random) -> Question:
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    while gcd(a, b) != 1 or a == b:
        a, b = rng.randint(1, 9), rng.randint(1, 9)
    k = rng.randint(2, 12)
    return Question(
        {"a": str(a * k), "b": str(b * k)},
        f"{a}:{b}",
        "ratio",
        steps=(f"{a * k} ÷ {k} = {a}", f"{b * k} ÷ {k} = {b}"),
    )


@gen("g6-proportion")
def _proportion(rng: random.Random) -> Question:
    rate = rng.randint(2, 15)
    x1, x2 = rng.randint(2, 9), rng.randint(10, 40)
    return Question(
        {"x1": str(x1), "y1": str(rate * x1), "x2": str(x2)},
        str(rate * x2),
        "int",
        steps=(f"{rate * x1} ÷ {x1} = {rate}", f"{rate} × {x2} = {rate * x2}"),
    )


@gen("g6-evaluate")
def _evaluate(rng: random.Random) -> Question:
    a, b, x = rng.randint(2, 9), rng.randint(1, 20), rng.randint(1, 12)
    sign = rng.choice(("+", "−")) if a * x > b else "+"
    value = a * x + b if sign == "+" else a * x - b
    return Question(
        {"expr": f"{a}x {sign} {b}", "x": str(x)},
        str(value),
        "int",
        steps=(f"{a} × {x} {sign} {b} = {value}",),
    )


@gen("g6-equation")
def _equation(rng: random.Random) -> Question:
    a, x, b = rng.randint(2, 9), rng.randint(1, 15), rng.randint(1, 30)
    c = a * x + b
    return Question(
        {"eq": f"{a}x + {b} = {c}"},
        str(x),
        "int",
        steps=(f"{a}x = {c} − {b} = {c - b}", f"x = {c - b} ÷ {a} = {x}"),
    )


@gen("g6-percent")
def _percent(rng: random.Random) -> Question:
    d = rng.choice((2, 4, 5, 10, 20, 25, 50))
    x = Fraction(rng.randint(1, d - 1), d)
    p = x * 100  # a whole number, since 100 / d is
    return Question({"a": fr(x)}, fr(p), "int", steps=(f"{fr(x)} × 100 = {fr(p)}",))


@gen("g6-tri-area")
def _tri_area(rng: random.Random) -> Question:
    base, h = rng.randint(2, 30), rng.randint(2, 20)
    area = Decimal(base * h) / 2
    return Question(
        {"base": str(base), "h": str(h)},
        dec(area),
        "decimal",
        steps=(f"½ × {base} × {h} = {dec(area)}",),
    )


@gen("g6-tri-angle")
def _tri_angle(rng: random.Random) -> Question:
    a = rng.randint(20, 100)
    b = rng.randint(20, 160 - a)
    return Question(
        {"a": str(a), "b": str(b)},
        str(180 - a - b),
        "int",
        steps=(f"180 − {a} − {b} = {180 - a - b}",),
    )


@gen("g6-volume")
def _volume(rng: random.Random) -> Question:
    ln, w, h = rng.randint(2, 15), rng.randint(2, 12), rng.randint(2, 10)
    return Question(
        {"l": str(ln), "w": str(w), "h": str(h)},
        str(ln * w * h),
        "int",
        steps=(f"{ln} × {w} × {h} = {ln * w * h}",),
    )


@gen("g6-mean")
def _mean(rng: random.Random) -> Question:
    k = rng.randint(4, 7)
    vals = [rng.randint(10, 99) for _ in range(k)]
    while sum(vals) % k:
        vals[-1] += 1
    return Question(
        {"values": ", ".join(map(str, vals))},
        str(sum(vals) // k),
        "int",
        steps=(f"{sum(vals)} ÷ {k} = {sum(vals) // k}",),
    )


@gen("g6-pie")
def _pie(rng: random.Random) -> Question:
    total = rng.choice((12, 20, 24, 30, 36, 40, 60))
    part = rng.choice([p for p in range(1, total) if (360 * p) % total == 0])
    return Question(
        {"part": str(part), "total": str(total)},
        str(360 * part // total),
        "int",
        steps=(f"{part}/{total} × 360 = {360 * part // total}",),
    )


@gen("g6-profit")
def _profit(rng: random.Random) -> Question:
    cost = rng.randint(4, 100) * 10
    pct = rng.choice((5, 10, 20, 25, 50))
    change = cost * pct // 100
    sell = cost + change if rng.random() < 0.7 else cost - change
    word = "profit" if sell > cost else "loss"
    return Question(
        {"cost": n(cost), "sell": n(sell)},
        str(abs(sell - cost)),
        "int",
        steps=(f"{n(max(sell, cost))} − {n(min(sell, cost))} = {abs(sell - cost)} ({word})",),
    )


@gen("g6-discount")
def _discount(rng: random.Random) -> Question:
    price = rng.randint(2, 100) * 20
    pct = rng.choice((5, 10, 20, 25, 50))
    off = price * pct // 100
    return Question(
        {"price": n(price), "pct": str(pct)},
        str(price - off),
        "int",
        steps=(f"{pct}/100 × {n(price)} = {off}", f"{n(price)} − {off} = {n(price - off)}"),
    )


@gen("g6-records")
def _records(rng: random.Random) -> Question:
    start = rng.randint(5, 50) * 10
    moves = [rng.randint(1, 20) * 5 * rng.choice((1, -1)) for _ in range(3)]
    bal, lines = start, []
    for m in moves:
        if bal + m < 0:
            m = -m
        bal += m
        lines.append(f"+{m}" if m > 0 else f"−{-m}")
    return Question(
        {"start": n(start), "moves": "  ".join(lines)},
        str(bal),
        "int",
        steps=(f"{start} {' '.join(lines)} = {bal}",),
    )


@gen("g6-budget")
def _budget(rng: random.Random) -> Question:
    income = rng.randint(20, 100) * 100
    spends = [rng.randint(2, 15) * 50 for _ in range(3)]
    while sum(spends) >= income:
        spends[0] //= 2
    left = income - sum(spends)
    return Question(
        {"income": n(income), "spends": ", ".join(n(s) for s in spends)},
        str(left),
        "int",
        steps=(f"{n(income)} − {' − '.join(n(s) for s in spends)} = {n(left)}",),
    )


def make(skill: str, seed: int) -> Question:
    """One question for ``skill``, the same every time for the same seed."""
    return GENERATORS[skill](random.Random(seed))  # noqa: S311 - practice sums, not secrets
