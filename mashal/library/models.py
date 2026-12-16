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


class ElderStory(Base):
    """An elder's spoken story, recorded with their consent. It belongs to the village.

    The recording stays on the hub (MASHAL_DATA_DIR/media/elder_stories). Who may hear it:
    ``kept`` only teachers; ``school`` pupils of this school too. ``publish_agreed`` records
    that the speaker and the village advisory council have both agreed it may be published
    outside the school; nothing here publishes it. ``withdrawn``: the speaker asked for it to
    be removed, so the recording and the speaker's details are deleted and only this row
    remains, as proof the request was carried out. Never used to train a model.
    """

    __tablename__ = "library_elder_story"

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    title_en: Mapped[str] = mapped_column(String(300), default="")
    village: Mapped[str] = mapped_column(String(200), default="")
    speaker_name: Mapped[str] = mapped_column(String(200), default="")
    show_speaker_name: Mapped[bool] = mapped_column(Boolean, default=False)
    recorded_by_pupil_id: Mapped[int | None] = mapped_column(ForeignKey("pupils.id"))
    added_by_teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    recorded_on: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD
    audio_file: Mapped[str] = mapped_column(String(80), default="")
    audio_type: Mapped[str] = mapped_column(String(40), default="")
    consent_method: Mapped[str] = mapped_column(String(20))  # paper_form | verbal_witnessed
    consent_witness: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(16), default="kept")
    council_agreed_on: Mapped[str] = mapped_column(String(10), default="")
    council_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ElderStoryEvent(Base):
    """Append-only history of what was done to an elder story, and by which teacher."""

    __tablename__ = "library_elder_story_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("library_elder_story.id"), index=True)
    action: Mapped[str] = mapped_column(String(32))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = mapped_column(DateTime)


class MoneyTopic(Base):
    """A teacher's choice of money-path step for a money story, at their school. ``topic``
    None takes the story off the path. Without a row, the story's own ``data.money_topic``
    counts (bundled samples carry one)."""

    __tablename__ = "library_money_topic"

    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("content_items.id"), primary_key=True)
    topic: Mapped[str | None] = mapped_column(String(40))
    set_by_teacher_id: Mapped[int | None] = mapped_column(ForeignKey("teachers.id"))
    set_at: Mapped[datetime | None] = mapped_column(DateTime)


class PupilPrefs(Base):
    """How a pupil's pages look and sound: text size, high contrast, talking buttons.
    Set by the pupil on any tablet, or by a teacher who knows the child reads better that way.
    Kept on the hub so they follow the pupil to whichever tablet they pick up."""

    __tablename__ = "library_pupil_prefs"

    pupil_id: Mapped[int] = mapped_column(ForeignKey("pupils.id"), primary_key=True)
    text_size: Mapped[int] = mapped_column(Integer, default=0)  # 0 normal, 1 large, 2 larger
    high_contrast: Mapped[bool] = mapped_column(Boolean, default=False)
    talking: Mapped[bool] = mapped_column(Boolean, default=False)
    set_by: Mapped[str] = mapped_column(String(10), default="pupil")  # pupil | teacher
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)


class VoiceClip(Base):
    """A teacher's recording of one screen label, for talking buttons. Tied to the label's
    text (a hash): if the label changes, the clip is no longer played until re-recorded."""

    __tablename__ = "library_voice_clip"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    file: Mapped[str] = mapped_column(String(80))
    mime: Mapped[str] = mapped_column(String(40))
    text_hash: Mapped[str] = mapped_column(String(64))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime)
