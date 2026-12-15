"""Library tables: practice schedule, practice answers and reading activity.

Answers and events are keyed by the id the device made for them, so a
resend after a dropped connection is stored once.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mashal.db import Base


class PracticeState(Base):
    """Where one item stands for one pupil in the review schedule."""

    __tablename__ = "library_practice_state"

    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    box: Mapped[int] = mapped_column(Integer, default=1)
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    answers: Mapped[int] = mapped_column(Integer, default=0)
    misses: Mapped[int] = mapped_column(Integer, default=0)
    schedule_version: Mapped[str] = mapped_column(String(32))


class PracticeAnswer(Base):
    """One answer as the device sent it, and how the hub marked it."""

    __tablename__ = "library_practice_answer"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    item_id: Mapped[str] = mapped_column(String(128))
    answer: Mapped[str] = mapped_column(String(128))
    correct: Mapped[bool] = mapped_column(Boolean)
    rules_version: Mapped[str] = mapped_column(String(32))
    # Device clocks on shared tablets are often wrong, so the schedule uses received_at.
    answered_at_device: Mapped[str] = mapped_column(String(40), default="")
    received_at: Mapped[datetime] = mapped_column(DateTime)


class ReadingEvent(Base):
    """A pupil opened, listened to or finished a story, or spent time on practice
    (kind "practice", no story). Device time is summed per class later
    so equal access for girls and boys can be checked (docs/DESIGN.md)."""

    __tablename__ = "library_reading_event"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), index=True)
    version_id: Mapped[int | None] = mapped_column(ForeignKey("content_versions.id"))
    kind: Mapped[str] = mapped_column(String(16))  # open | listen | finish | practice
    seconds: Mapped[float] = mapped_column(Float, default=0)
    received_at: Mapped[datetime] = mapped_column(DateTime)


class LanguageCheck(Base):
    """A native Pashto speaker's check of one piece of text. Append-only: the latest row for a
    target counts, and only while the text still matches ``text_hash``, so editing the text
    makes it unchecked again.

    Targets: ``version:<content version id>`` (a story), ``word:<id>``, ``letter:<letter>``
    (the letter and its example word) and ``ui:<key>`` (a screen label)."""

    __tablename__ = "library_language_check"

    id: Mapped[int] = mapped_column(primary_key=True)
    target: Mapped[str] = mapped_column(String(80), index=True)
    text_hash: Mapped[str] = mapped_column(String(64))
    verdict: Mapped[str] = mapped_column(String(12))  # ok | needs_fix
    suggestion: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    checked_at: Mapped[datetime] = mapped_column(DateTime)
