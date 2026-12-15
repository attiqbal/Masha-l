"""Saving results and summarising them per pupil and per class."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher

from . import roster
from .models import ReadingCheckResult
from .scoring import BANDS, ReadingScore


def save(
    db: Session,
    *,
    pupil: Pupil,
    passage: ContentVersion,
    teacher: Teacher,
    score: ReadingScore,
    note: str = "",
    checked_at: datetime | None = None,
    round_id: int | None = None,
) -> ReadingCheckResult:
    row = ReadingCheckResult(
        round_id=round_id,
        pupil_id=pupil.id,
        class_id=pupil.class_id,
        passage_version_id=passage.id,
        teacher_id=teacher.id,
        note=note,
        rules_version=score.rules_version,
        words_in_passage=score.words_in_passage,
        seconds=score.seconds,
        words_attempted=score.words_attempted,
        errors=score.errors,
        error_positions=list(score.error_positions),
        ignored_marks=list(score.ignored_marks),
        words_correct=score.words_correct,
        wcpm=score.wcpm,
        accuracy_pct=score.accuracy_pct,
        band=score.band,
    )
    if checked_at is not None:
        row.checked_at = checked_at
    db.add(row)
    db.commit()
    return row


def for_pupil(db: Session, pupil_id: int) -> list[ReadingCheckResult]:
    """Oldest first."""
    q = (
        select(ReadingCheckResult)
        .where(ReadingCheckResult.pupil_id == pupil_id)
        .order_by(ReadingCheckResult.checked_at, ReadingCheckResult.id)
    )
    return list(db.scalars(q))


def as_dict(r: ReadingCheckResult) -> dict:
    return {
        "id": r.id,
        "pupil_id": r.pupil_id,
        "class_id": r.class_id,
        "passage_version_id": r.passage_version_id,
        "teacher_id": r.teacher_id,
        "round_id": r.round_id,
        "checked_at": r.checked_at.isoformat(),
        "rules_version": r.rules_version,
        "words_in_passage": r.words_in_passage,
        "seconds": r.seconds,
        "words_attempted": r.words_attempted,
        "errors": r.errors,
        "error_positions": list(r.error_positions),
        "ignored_marks": list(r.ignored_marks),
        "words_correct": r.words_correct,
        "wcpm": r.wcpm,
        "accuracy_pct": r.accuracy_pct,
        "band": r.band,
    }


@dataclass
class PupilSummary:
    pupil_id: int
    name: str
    sex: str
    checks: int
    first_wcpm: int | None = None
    latest_wcpm: int | None = None
    change: int | None = None
    latest_accuracy: float | None = None
    latest_band: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class ClassSummary:
    pupils: list[PupilSummary]
    band_counts: dict[str, int]
    checked: int
    median_wcpm: float | None
    median_wcpm_by_sex: dict[str, float | None]

    def as_dict(self) -> dict:
        d = asdict(self)
        d["pupils"] = [p.as_dict() for p in self.pupils]
        return d


def median(values: list[int]) -> float | None:
    """Median of whole numbers; the mean of the middle two when the count is even."""
    vals = sorted(values)
    if not vals:
        return None
    mid = len(vals) // 2
    if len(vals) % 2:
        return float(vals[mid])
    return (vals[mid - 1] + vals[mid]) / 2


def class_summary(db: Session, cls: SchoolClass) -> ClassSummary:
    """Each pupil's first and latest check. Band counts and medians use the latest check.

    Medians by sex leave out pupils whose sex is unrecorded."""
    pupils: list[PupilSummary] = []
    band_counts = {b: 0 for b in BANDS}
    latest: list[int] = []
    by_sex: dict[str, list[int]] = {}
    for p in roster.list_pupils(db, cls):
        rs = for_pupil(db, p.id)
        if not rs:
            pupils.append(PupilSummary(p.id, p.display_name, p.sex, 0))
            continue
        first, last = rs[0], rs[-1]
        band_counts[last.band] += 1
        latest.append(last.wcpm)
        if p.sex in ("girl", "boy"):
            by_sex.setdefault(p.sex, []).append(last.wcpm)
        pupils.append(
            PupilSummary(
                p.id,
                p.display_name,
                p.sex,
                len(rs),
                first.wcpm,
                last.wcpm,
                last.wcpm - first.wcpm,
                last.accuracy_pct,
                last.band,
            )
        )
    return ClassSummary(
        pupils=pupils,
        band_counts=band_counts,
        checked=len(latest),
        median_wcpm=median(latest),
        median_wcpm_by_sex={k: median(v) for k, v in sorted(by_sex.items())},
    )
