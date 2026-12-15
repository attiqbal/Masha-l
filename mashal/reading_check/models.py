"""Reading-check tables.

``ReadingCheckResult`` is the permanent record. Each row stores the scoring rules
version and every input the rules used, so a score can be recomputed and audited.

``pupil_id`` and ``class_id`` are plain integers for now. When the core models
(School, SchoolClass, Teacher, Pupil) land in mashal/core/models.py they become
foreign keys, and the ``RcStub*`` tables below are deleted; only roster.py reads them.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mashal.db import Base


def _now() -> datetime:
    return datetime.now(UTC)


class ReadingCheckResult(Base):
    __tablename__ = "reading_check_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(Integer, index=True)
    class_id: Mapped[int] = mapped_column(Integer, index=True)
    passage_id: Mapped[int] = mapped_column(Integer)
    passage_version: Mapped[int] = mapped_column(Integer, default=1)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    teacher: Mapped[str] = mapped_column(String(80), default="")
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

    __table_args__ = (Index("ix_rc_results_pupil_time", "pupil_id", "checked_at"),)


# --- Temporary stand-ins until mashal/core/models.py has its tables -----------


class RcStubClass(Base):
    __tablename__ = "rc_stub_classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    grade: Mapped[int] = mapped_column(Integer)


class RcStubPupil(Base):
    __tablename__ = "rc_stub_pupils"

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(80))
    sex: Mapped[str] = mapped_column(
        String(10), default=""
    )  # "girl" / "boy", for equal-access reports


class RcStubPassage(Base):
    __tablename__ = "rc_stub_passages"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    grade: Mapped[int] = mapped_column(Integer)
    body: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="published")
