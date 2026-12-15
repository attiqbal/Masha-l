"""Reading-check results.

``ReadingCheckResult`` is the permanent record. Each row stores the scoring rules version
and every input the rules used, so a score can be recomputed and audited. The passage is
the exact content version the pupil read, so later edits to the passage never change what
an old result refers to.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text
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
