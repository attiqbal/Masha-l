"""Comprehension questions after a reading, and their fixed marking rules ("comp-2").

Questions belong to the passage's content version, in ``version.data["questions"]``, so
they are approved by teachers with the passage (the same shape the library uses)::

    {"ps": "question in Pashto", "en": "optional English",
     "type": "open" | "choice" | "short",
     "choices": ["...", "..."], "answer": 0,     # type "choice": index of the right choice
     "answers": ["...", "..."]}                  # type "short": accepted answers

Marking, version "comp-2" (comp-1, until Dec 2026, mapped ے to ې and did not fold spellings):

- ``open``: the teacher marks the spoken answer right or wrong. Nothing else decides it.
- ``choice``: right if the choice picked is the ``answer`` index.
- ``short``: right if the typed answer equals an accepted answer after normalising both:
  NFC, Peshawar and Afghan spellings folded to one (``mashal.orthography.fold``: ے and ي to ی,
  ۀ to ه), look-alike Arabic/Urdu letters mapped to the Pashto ones, short vowel marks, tatweel
  and zero-width characters removed, Eastern digits made Western, punctuation removed,
  spaces collapsed, Latin letters lower-cased. No fuzzy matching.
- A question the teacher did not ask is left out of the score.
- Score = right / asked, as a whole percent rounded half up.
- Level: "well" from 80%, "some" from 50% to under 80%, "little" under 50%, compared
  exactly (right*100 >= 80*asked). Nothing asked gives "not_asked".
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from mashal import orthography

COMP_RULES_VERSION = "comp-2"
QUESTION_TYPES = ("open", "choice", "short")
WELL_MIN_PCT = 80
SOME_MIN_PCT = 50

LEVEL_LABELS = {
    "well": "Understood well",
    "some": "Understood some",
    "little": "Understood little",
    "not_asked": "No questions asked",
}

# Same list the library checks content against (mashal/library/content.py). ے is not a
# look-alike: it is the Peshawar spelling of final -ay, folded by orthography.fold.
LOOKALIKES = {"ك": "ک", "گ": "ګ", "ہ": "ه", "ھ": "ه", "ى": "ی"}
_DIGITS = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
_DIGITS.update({ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")})
_DROP = {"ـ", "‌", "‍", "‎", "‏", "﻿"}


class QuestionError(ValueError):
    pass


@dataclass(frozen=True)
class Question:
    index: int
    ps: str
    en: str
    type: str
    choices: tuple[str, ...] = ()
    answer: int | None = None
    answers: tuple[str, ...] = ()


def parse_questions(data: dict | None) -> list[Question]:
    """The passage's questions, checked. Raises QuestionError on a malformed question."""
    raw = (data or {}).get("questions") or []
    out = []
    for i, q in enumerate(raw):
        if not isinstance(q, dict) or not str(q.get("ps", "")).strip():
            raise QuestionError(f"question {i + 1} has no text")
        kind = q.get("type", "open")
        if kind not in QUESTION_TYPES:
            raise QuestionError(f"question {i + 1}: unknown type {kind!r}")
        choices = tuple(str(c) for c in q.get("choices", []) if str(c).strip())
        answers = tuple(str(a) for a in q.get("answers", []) if str(a).strip())
        answer = q.get("answer")
        if kind == "choice":
            if len(choices) < 2:
                raise QuestionError(f"question {i + 1}: a choice question needs 2 or more choices")
            if not isinstance(answer, int) or isinstance(answer, bool):
                raise QuestionError(f"question {i + 1}: say which choice is right")
            if not 0 <= answer < len(choices):
                raise QuestionError(f"question {i + 1}: the right choice is not in the list")
        if kind == "short" and not answers:
            raise QuestionError(f"question {i + 1}: a short-answer question needs an answer")
        out.append(
            Question(
                i,
                str(q["ps"]).strip(),
                str(q.get("en", "")).strip(),
                kind,
                choices,
                answer if kind == "choice" else None,
                answers,
            )
        )
    return out


def normalise(text: str) -> str:
    text = orthography.fold(text).translate(_DIGITS)
    kept = []
    for ch in text:
        ch = LOOKALIKES.get(ch, ch)
        cat = unicodedata.category(ch)
        if ch in _DROP or cat == "Mn" or cat.startswith("P"):
            kept.append(" " if cat.startswith("P") else "")
            continue
        kept.append(ch)
    return " ".join("".join(kept).split()).casefold()


def mark(q: Question, response: str) -> bool | None:
    """Fixed-rule marking for choice and short questions. None for open questions."""
    if q.type == "choice":
        return response.strip().isdigit() and int(response) == q.answer
    if q.type == "short":
        given = normalise(response)
        return bool(given) and given in {normalise(a) for a in q.answers}
    return None


def score(right: int, asked: int) -> tuple[int | None, str]:
    """(percent, level) by the comp-2 rules."""
    if asked == 0:
        return None, "not_asked"
    pct = (200 * right + asked) // (2 * asked)
    if right * 100 >= WELL_MIN_PCT * asked:
        return pct, "well"
    if right * 100 >= SOME_MIN_PCT * asked:
        return pct, "some"
    return pct, "little"


def to_data(questions: list[dict], existing: dict | None) -> dict:
    """Passage data with its questions replaced, everything else kept."""
    data = dict(existing or {})
    data["questions"] = questions
    parse_questions(data)  # validate
    return data
