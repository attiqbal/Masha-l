"""Questions in quizzes and exercises, and the fixed marking rules "quiz-2".

``data["questions"]`` is a list of:

- ``{"type": "choice", "prompt": str, "options": [str, ...], "answer": int}`` (index of the
  right option)
- ``{"type": "short", "prompt": str, "answers": [str, ...]}`` (any listed answer is right,
  after trimming spaces and ignoring case; Pashto and Arabic-Indic digits count as 0-9; Peshawar
  and Afghan spellings count as the same, see ``mashal.orthography.fold``)
- ``{"type": "number", "prompt": str, "answer": int | float}`` (same digits rule)

Any question may have ``"picture"``: a path under /static/. Code marks; nothing else does.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from mashal import orthography

# quiz-1 (until Dec 2026) was the same without the spelling fold.
METHOD = "quiz-2"
TYPES = ("choice", "short", "number")
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


class QuestionError(ValueError):
    pass


def normalise(text: str) -> str:
    text = orthography.fold(text).translate(_DIGITS)  # NFC, ے/ي→ی, ۀ→ه, drops ZWNJ
    text = text.replace("\u200d", "")  # zero-width joiner
    return re.sub(r"\s+", " ", text).strip().casefold()


def _number(text: str) -> float | None:
    t = normalise(text).replace("٫", ".").replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def validate(questions: Any) -> list[dict[str, Any]]:
    """Check a question list; raise QuestionError with a plain message if it is wrong."""
    if not isinstance(questions, list) or not questions:
        raise QuestionError("a quiz needs a list of questions")
    for n, q in enumerate(questions, 1):
        if not isinstance(q, dict) or q.get("type") not in TYPES:
            raise QuestionError(f"question {n}: type must be one of {', '.join(TYPES)}")
        if not str(q.get("prompt", "")).strip():
            raise QuestionError(f"question {n}: the prompt is empty")
        if q["type"] == "choice":
            options = q.get("options")
            if not isinstance(options, list) or len(options) < 2:
                raise QuestionError(f"question {n}: a choice needs two or more options")
            answer = q.get("answer")
            if not isinstance(answer, int) or not 0 <= answer < len(options):
                raise QuestionError(f"question {n}: answer must be an option number from 0")
        elif q["type"] == "short":
            answers = q.get("answers")
            if not isinstance(answers, list) or not any(str(a).strip() for a in answers):
                raise QuestionError(f"question {n}: list the accepted answers")
        elif not isinstance(q.get("answer"), int | float) or isinstance(q.get("answer"), bool):
            raise QuestionError(f"question {n}: a number question needs a number answer")
    return questions


def questions_of(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    return list((data or {}).get("questions") or [])


def is_right(question: dict[str, Any], given: str) -> bool:
    kind = question["type"]
    if kind == "choice":
        return given.strip() == str(question["answer"])
    if kind == "short":
        return normalise(given) in {normalise(str(a)) for a in question["answers"]}
    value = _number(given)
    return value is not None and value == float(question["answer"])


@dataclass(frozen=True)
class Marked:
    score: int
    total: int
    right: list[bool]
    method: str = METHOD


def mark(questions: list[dict[str, Any]], answers: list[str]) -> Marked:
    padded = list(answers) + [""] * (len(questions) - len(answers))
    right = [is_right(q, a) for q, a in zip(questions, padded, strict=False)]
    return Marked(score=sum(right), total=len(questions), right=right)
