"""Reading-check results.

``ReadingCheckResult`` is the permanent record. Each row stores the scoring rules version
and every input the rules used, so a score can be recomputed and audited. The passage is
the exact content version the pupil read, so later edits to the passage never change what
an old result refers to.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from mashal.core.models import utcnow
from mashal.db import Base


class ReadingCheckResult(Base):
    __tablename__ = "reading_check_results"
    __table_args__ = (Index("ix_rc_results_pupil_time", "pupil_id", "checked_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    # The pupil's class at the time of the check (a pupil may move class later).
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    passage_version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    note: Mapped[str] = mapped_column(Text, default="")
    # Set when the check is part of a baseline, mid-point or endline round; None = routine.
    round_id: Mapped[int | None] = mapped_column(ForeignKey("reading_eval_rounds.id"), index=True)

    # Inputs and outputs of the fixed scoring rules (mashal/reading_check/scoring.py).
    rules_version: Mapped[str] = mapped_column(String(20))
    words_in_passage: Mapped[int] = mapped_column(Integer)
    seconds: Mapped[int] = mapped_column(Integer)
    words_attempted: Mapped[int] = mapped_column(Integer)
    errors: Mapped[int] = mapped_column(Integer)
    error_positions: Mapped[list[int]] = mapped_column(JSON, default=list)
    ignored_marks: Mapped[list[int]] = mapped_column(JSON, default=list)
    words_correct: Mapped[int] = mapped_column(Integer)
    wcpm: Mapped[int] = mapped_column(Integer)
    accuracy_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    band: Mapped[str] = mapped_column(String(20))


class ReadingTerm(Base):
    """A school term, for term reports. Dates are inclusive."""

    __tablename__ = "reading_terms"
    __table_args__ = (CheckConstraint("ends_on >= starts_on", name="ck_reading_terms_dates"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)


EVAL_KINDS = ("baseline", "midline", "endline")


class EvaluationRound(Base):
    """A baseline, mid-point or endline testing window (docs/PLAN.md milestones).

    During an open round the teacher screen offers it as the check's purpose. Only checks
    saved with a round count in the evaluation view; routine checks never do.
    """

    __tablename__ = "reading_eval_rounds"
    __table_args__ = (
        CheckConstraint("kind in ('baseline','midline','endline')", name="ck_eval_kind"),
        CheckConstraint("ends_on >= starts_on", name="ck_eval_dates"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(100))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
