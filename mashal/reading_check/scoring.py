"""Fixed, deterministic scoring rules for the one-minute oral reading check.

No AI is involved anywhere in this module. Every result stores RULES_VERSION,
so a score can always be traced to the exact rules that produced it. If any
rule below changes, bump RULES_VERSION and add a test for the new behaviour;
never change the meaning of an existing version.

Rules, version "orf-1":

1. Words. The passage is split on whitespace. A token made only of
   punctuation (Pashto or Latin) is not a word and is never counted.
2. Time. The check lasts at most CHECK_SECONDS (60). If the pupil reads the
   whole passage sooner, the time actually taken is used. Time must be a
   whole number of seconds from 1 to 60.
3. Words attempted = the position (1-based) of the last word the pupil
   reached. 0 means the pupil read nothing.
4. Errors = distinct words the teacher marked as read wrongly or skipped,
   counting only marks at or before the last word reached. Marks after the
   last word are ignored (and reported as ignored). A self-corrected word is
   correct, so the teacher does not mark it.
5. Words correct = words attempted - errors.
6. Words correct per minute (WCPM) = words correct x 60 / seconds, rounded
   to the nearest whole number, halves rounded up. Integer arithmetic only.
7. Accuracy = words correct / words attempted, as a percentage to one
   decimal place, halves rounded up. Nothing attempted gives no accuracy.
8. Accuracy band, compared exactly with integers (no rounding):
     independent   accuracy >= 95%
     instructional 90% <= accuracy < 95%
     frustration   accuracy < 90%
     not_scored    nothing attempted
9. Next step, from the band only:
     independent   -> try a harder passage
     instructional -> keep practising at this level
     frustration   -> practise with an easier passage
     not_scored    -> repeat the check with the teacher's support
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field

RULES_VERSION = "orf-1"
CHECK_SECONDS = 60

# Band thresholds as whole percentages; compared as correct*100 >= T*attempted.
INDEPENDENT_MIN_PCT = 95
INSTRUCTIONAL_MIN_PCT = 90

BAND_INDEPENDENT = "independent"
BAND_INSTRUCTIONAL = "instructional"
BAND_FRUSTRATION = "frustration"
BAND_NOT_SCORED = "not_scored"
BANDS = (BAND_INDEPENDENT, BAND_INSTRUCTIONAL, BAND_FRUSTRATION, BAND_NOT_SCORED)

BAND_LABELS = {
    BAND_INDEPENDENT: "Independent",
    BAND_INSTRUCTIONAL: "Instructional",
    BAND_FRUSTRATION: "Frustration",
    BAND_NOT_SCORED: "Not scored",
}

NEXT_STEPS = {
    BAND_INDEPENDENT: "Try a harder passage next time.",
    BAND_INSTRUCTIONAL: "Keep practising at this level.",
    BAND_FRUSTRATION: "Practise with an easier passage.",
    BAND_NOT_SCORED: "Repeat the check with the teacher's support.",
}


class ScoringError(ValueError):
    """Raised when the inputs to a reading check are not valid."""


def _is_punctuation_only(token: str) -> bool:
    return all(unicodedata.category(ch).startswith("P") for ch in token)


def split_words(text: str) -> list[str]:
    """Rule 1: split a passage into the words the pupil reads."""
    return [t for t in text.split() if not _is_punctuation_only(t)]


@dataclass(frozen=True)
class ReadingScore:
    rules_version: str
    words_in_passage: int
    seconds: int
    words_attempted: int
    errors: int
    error_positions: tuple[int, ...]
    ignored_marks: tuple[int, ...]
    words_correct: int
    wcpm: int
    accuracy_pct: float | None
    band: str
    next_step: str = field(default="")

    def as_dict(self) -> dict:
        d = asdict(self)
        d["error_positions"] = list(self.error_positions)
        d["ignored_marks"] = list(self.ignored_marks)
        return d


def _round_half_up_div(numerator: int, denominator: int) -> int:
    """Round numerator/denominator to the nearest int, halves up (non-negative)."""
    return (2 * numerator + denominator) // (2 * denominator)


def band_for(words_correct: int, words_attempted: int) -> str:
    """Rule 8: the accuracy band, using exact integer comparison."""
    if words_attempted == 0:
        return BAND_NOT_SCORED
    if words_correct * 100 >= INDEPENDENT_MIN_PCT * words_attempted:
        return BAND_INDEPENDENT
    if words_correct * 100 >= INSTRUCTIONAL_MIN_PCT * words_attempted:
        return BAND_INSTRUCTIONAL
    return BAND_FRUSTRATION


def _check_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ScoringError(f"{name} must be a whole number")
    return value


def score_check(
    words_in_passage: int,
    last_word_reached: int,
    error_positions: Iterable[int],
    seconds: int = CHECK_SECONDS,
) -> ReadingScore:
    """Score one reading check.

    words_in_passage: number of words from split_words(passage).
    last_word_reached: 1-based position of the last word reached (0 = none).
    error_positions: 1-based positions the teacher marked wrong or skipped.
    seconds: time taken, 1..60. Use 60 if the timer ran out.
    """
    words_in_passage = _check_int("words_in_passage", words_in_passage)
    last_word_reached = _check_int("last_word_reached", last_word_reached)
    seconds = _check_int("seconds", seconds)
    if words_in_passage < 1:
        raise ScoringError("the passage must have at least one word")
    if not 0 <= last_word_reached <= words_in_passage:
        raise ScoringError("last word reached must be between 0 and the number of words")
    if not 1 <= seconds <= CHECK_SECONDS:
        raise ScoringError(f"seconds must be between 1 and {CHECK_SECONDS}")

    marks: set[int] = set()
    for p in error_positions:
        p = _check_int("error position", p)
        if not 1 <= p <= words_in_passage:
            raise ScoringError("an error mark is outside the passage")
        marks.add(p)

    counted = tuple(sorted(p for p in marks if p <= last_word_reached))
    ignored = tuple(sorted(p for p in marks if p > last_word_reached))
    attempted = last_word_reached
    errors = len(counted)
    correct = attempted - errors

    wcpm = _round_half_up_div(correct * 60, seconds)
    if attempted:
        # Accuracy in tenths of a percent, halves up: correct*1000/attempted.
        accuracy = _round_half_up_div(correct * 1000, attempted) / 10
    else:
        accuracy = None
    band = band_for(correct, attempted)

    return ReadingScore(
        rules_version=RULES_VERSION,
        words_in_passage=words_in_passage,
        seconds=seconds,
        words_attempted=attempted,
        errors=errors,
        error_positions=counted,
        ignored_marks=ignored,
        words_correct=correct,
        wcpm=wcpm,
        accuracy_pct=accuracy,
        band=band,
        next_step=NEXT_STEPS[band],
    )
