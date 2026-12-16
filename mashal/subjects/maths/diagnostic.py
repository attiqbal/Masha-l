"""Diagnostic quizzes: fixed questions, one or more per skill, marked by "maths-mark-1".

A diagnostic is a content item of kind ``quiz`` with ``data.maths_diagnostic = true``. Its
questions use the shared question format of the subjects framework, so the generic quiz
page can show them too, plus two maths fields:

    {"type": "number", "prompt": "...", "answer": 125, "skill": "g5-add"}
    {"type": "short", "prompt": "...", "answers": ["3/4"], "skill": "g5-frac-add",
     "maths_kind": "fraction", "simplest": true}
    {"type": "choice", "prompt": "...", "options": ["...", "..."], "answer": 1,
     "skill": "g5-angle-type"}

The questions are the same for every pupil, so a class's results can be compared and a
teacher can see the same mistake across pupils. The result shows, per strand, which skills
to practise next: every skill with a wrong answer.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from mashal.subjects.maths import curriculum, marking


@dataclass(frozen=True)
class Item:
    number: int
    skill: str
    prompt: str
    kind: str
    expected: str
    options: tuple[str, ...] = ()
    simplest: bool = False
    picture: str | None = None


def is_diagnostic(data: dict[str, Any] | None) -> bool:
    return bool((data or {}).get("maths_diagnostic"))


def items(data: dict[str, Any] | None) -> tuple[list[Item], list[str]]:
    """The quiz's questions and a list of problems (questions that cannot be marked)."""
    out: list[Item] = []
    problems: list[str] = []
    for i, q in enumerate((data or {}).get("questions") or [], start=1):
        if not isinstance(q, dict):
            problems.append(f"Question {i} is not a question.")
            continue
        skill = q.get("skill")
        if skill not in curriculum.BY_KEY:
            problems.append(f"Question {i} names no known skill.")
            continue
        qtype, prompt = q.get("type"), str(q.get("prompt") or "")
        picture = q.get("picture")
        try:
            if qtype == "choice":
                options = tuple(str(o) for o in q["options"])
                index = int(q["answer"])
                if not 0 <= index < len(options):
                    raise ValueError
                out.append(Item(i, skill, prompt, "choice", str(index), options, picture=picture))
            elif qtype == "number":
                value = Decimal(str(q["answer"]))
                kind = "int" if value == value.to_integral_value() else "decimal"
                out.append(
                    Item(i, skill, prompt, kind, format(value.normalize(), "f"), picture=picture)
                )
            elif qtype == "short":
                kind = q.get("maths_kind", "int")
                if kind not in marking.KINDS or kind == "choice":
                    raise ValueError
                expected = str(q["answers"][0])
                if not marking.mark(kind, expected, expected).correct:
                    raise ValueError
                out.append(
                    Item(
                        i,
                        skill,
                        prompt,
                        kind,
                        expected,
                        simplest=bool(q.get("simplest")),
                        picture=picture,
                    )
                )
            else:
                raise ValueError
        except (KeyError, IndexError, TypeError, ValueError, ArithmeticError):
            problems.append(f"Question {i} cannot be marked as written.")
    return out, problems


def mark(item: Item, given: str) -> marking.Mark:
    return marking.mark(item.kind, item.expected, given, simplest=item.simplest)


def next_steps(results: list[tuple[Item, bool]]) -> dict[str, list[curriculum.Skill]]:
    """strand -> skills to practise next (any wrong answer), in curriculum order."""
    wrong = {it.skill for it, ok in results if not ok}
    out: dict[str, list[curriculum.Skill]] = {}
    for s in curriculum.SKILLS:
        if s.key in wrong:
            out.setdefault(s.strand, []).append(s)
    return out
