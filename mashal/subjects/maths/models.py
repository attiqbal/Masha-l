"""Maths tables: practice rounds, diagnostic quiz results and every marked answer.

Each row names the rules that marked it (``marking.RULES``) and, for generated practice, the
generator version, so any mark can be explained later. Nothing here is scored by AI.
"""

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from mashal.core.models import _ts
from mashal.db import Base


class MathsPracticeRound(Base):
    """One pupil's round of generated questions from one published practice set."""

    __tablename__ = "maths_practice_round"
    __table_args__ = (UniqueConstraint("pupil_id", "version_id", "round", name="uq_maths_round"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"))
    round: Mapped[int] = mapped_column(Integer)
    skill: Mapped[str] = mapped_column(String(40))
    score: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    rules: Mapped[str] = mapped_column(String(32))
    generators: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = _ts()


class MathsDiagnostic(Base):
    """One pupil's sitting of a published diagnostic quiz."""

    __tablename__ = "maths_diagnostic"

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"))
    score: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    rules: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = _ts()


class MathsAnswer(Base):
    """One marked answer, from practice or from a diagnostic quiz."""

    __tablename__ = "maths_answer"

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    skill: Mapped[str] = mapped_column(String(40), index=True)
    round_id: Mapped[int | None] = mapped_column(ForeignKey("maths_practice_round.id"))
    diagnostic_id: Mapped[int | None] = mapped_column(ForeignKey("maths_diagnostic.id"))
    number: Mapped[int] = mapped_column(Integer)  # position in the round or quiz, from 1
    expected: Mapped[str] = mapped_column(String(64))
    given: Mapped[str] = mapped_column(String(64))
    correct: Mapped[bool] = mapped_column(Boolean)
    readable: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = _ts()
