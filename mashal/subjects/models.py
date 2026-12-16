"""Subjects switched on at this hub, and pupils' quiz attempts."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mashal.core.content_models import ContentVersion
from mashal.core.models import _ts
from mashal.db import Base


class Subject(Base):
    """One row per subject in the registry. Names and icons come from the code; a head teacher
    can switch a subject off for this school's pupils (``enabled``)."""

    __tablename__ = "subjects"

    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    name_ps: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    icon: Mapped[str] = mapped_column(String(20), default="📘")
    sort_order: Mapped[int] = mapped_column(Integer, default=50)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class QuizAttempt(Base):
    """A pupil's answers to one published quiz version, marked by fixed rules (``method``)."""

    __tablename__ = "subject_quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"), index=True)
    method: Mapped[str] = mapped_column(String(20))
    score: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    answers: Mapped[list[Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = _ts()

    version: Mapped[ContentVersion] = relationship()
