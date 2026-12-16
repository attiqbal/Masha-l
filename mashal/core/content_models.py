"""Content items and their versions, reviews and history.

Every passage, story, money story, exercise or knowledge page moves
draft -> in_review -> approved -> published -> retired, one version at a time.
Editing a published item makes a new version; the old one stays published until the new one
is published, then it is retired.

The database itself refuses two things, so a bug elsewhere cannot get round them:

- a history event in which anything other than a teacher approves or publishes;
- a version becoming approved without enough teacher approvals in its current review round
  (one, or two different teachers if AI drafted it). ``ai_drafted`` can never be changed.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    DDL,
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    inspect,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mashal.core.models import Teacher, _ts
from mashal.db import Base

CONTENT_KINDS = (
    "passage",
    "story",
    "money_story",
    "exercise",
    "knowledge_page",
    "lesson",
    "quiz",
)
# Content that existed before subjects were added is Pashto reading.
DEFAULT_SUBJECT = "pashto"
STATUSES = ("draft", "in_review", "approved", "published", "retired")
ACTOR_KINDS = ("teacher", "system", "ai")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} in ({','.join(repr(v) for v in values)})"


class ContentItem(Base):
    __tablename__ = "content_items"
    __table_args__ = (CheckConstraint(_in("kind", CONTENT_KINDS), name="ck_content_kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # NULL means district-wide content (prepared on the district hub, delivered by update).
    school_id: Mapped[int | None] = mapped_column(ForeignKey("schools.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    grade: Mapped[int | None] = mapped_column(Integer)
    language: Mapped[str] = mapped_column(String(10), default="ps")
    # Subject key from mashal.subjects.registry ("pashto", "maths", ...).
    subject: Mapped[str] = mapped_column(
        String(30), default=DEFAULT_SUBJECT, server_default=DEFAULT_SUBJECT, index=True
    )
    created_at: Mapped[datetime] = _ts()

    versions: Mapped[list["ContentVersion"]] = relationship(
        back_populates="item", order_by="ContentVersion.version"
    )


class ContentVersion(Base):
    __tablename__ = "content_versions"
    __table_args__ = (
        UniqueConstraint("item_id", "version", name="uq_content_version"),
        CheckConstraint(_in("status", STATUSES), name="ck_content_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("content_items.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="draft", index=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    # Structured parts (questions and answers, glossary, audio file names), if any.
    data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    ai_drafted: Mapped[bool] = mapped_column(Boolean, default=False)
    # The teacher who wrote it, or who asked the AI for the draft.
    author_teacher_id: Mapped[int | None] = mapped_column(ForeignKey("teachers.id"))
    review_round: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = _ts()
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    item: Mapped[ContentItem] = relationship(back_populates="versions")
    author: Mapped[Teacher | None] = relationship()
    reviews: Mapped[list["ContentReview"]] = relationship(
        back_populates="version", order_by="ContentReview.id"
    )
    events: Mapped[list["ContentEvent"]] = relationship(order_by="ContentEvent.id")


class ContentReview(Base):
    """One teacher's decision on one review round of a version. Only teachers review."""

    __tablename__ = "content_reviews"
    __table_args__ = (
        UniqueConstraint("version_id", "round", "teacher_id", name="uq_review_once_per_round"),
        CheckConstraint("decision in ('approve','request_changes')", name="ck_review_decision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))  # NOT NULL: a person
    decision: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = _ts()

    version: Mapped[ContentVersion] = relationship(back_populates="reviews")
    teacher: Mapped[Teacher] = relationship()


class ContentEvent(Base):
    """Append-only history of status changes."""

    __tablename__ = "content_events"
    __table_args__ = (
        CheckConstraint(_in("actor_kind", ACTOR_KINDS), name="ck_event_actor_kind"),
        CheckConstraint(
            "actor_kind = 'teacher' or to_status not in ('approved','published')",
            name="ck_no_ai_approval",
        ),
        CheckConstraint(
            "actor_kind <> 'teacher' or actor_teacher_id is not null", name="ck_teacher_named"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("content_versions.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(12))
    to_status: Mapped[str] = mapped_column(String(12))
    actor_kind: Mapped[str] = mapped_column(String(10))
    actor_teacher_id: Mapped[int | None] = mapped_column(ForeignKey("teachers.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = _ts()


_APPROVAL_GUARD = DDL(
    """
CREATE TRIGGER IF NOT EXISTS content_approval_needs_teachers
BEFORE UPDATE OF status ON content_versions
WHEN NEW.status = 'approved' AND OLD.status <> 'approved' AND (
  SELECT COUNT(DISTINCT teacher_id) FROM content_reviews
  WHERE version_id = NEW.id AND round = NEW.review_round AND decision = 'approve'
) < (CASE WHEN NEW.ai_drafted THEN 2 ELSE 1 END)
BEGIN
  SELECT RAISE(ABORT, 'approval needs teacher reviews');
END
"""
)

_AI_FLAG_FROZEN = DDL(
    """
CREATE TRIGGER IF NOT EXISTS content_ai_drafted_frozen
BEFORE UPDATE OF ai_drafted ON content_versions
WHEN NEW.ai_drafted IS NOT OLD.ai_drafted
BEGIN
  SELECT RAISE(ABORT, 'ai_drafted cannot change');
END
"""
)

_EVENTS_APPEND_ONLY = DDL(
    """
CREATE TRIGGER IF NOT EXISTS content_events_append_only
BEFORE UPDATE ON content_events
BEGIN
  SELECT RAISE(ABORT, 'content history is append-only');
END
"""
)

event.listen(ContentReview.__table__, "after_create", _APPROVAL_GUARD.execute_if(dialect="sqlite"))
event.listen(ContentVersion.__table__, "after_create", _AI_FLAG_FROZEN.execute_if(dialect="sqlite"))
event.listen(
    ContentEvent.__table__, "after_create", _EVENTS_APPEND_ONLY.execute_if(dialect="sqlite")
)


def upgrade_content_tables(engine: Engine) -> None:
    """Bring a hub database made before subjects existed up to date (adds the subject column).

    Hubs made before this change keep their old check on content kinds, so "lesson" and "quiz"
    need a database made after it; no school hub was running then.
    """
    columns = {c["name"] for c in inspect(engine).get_columns("content_items")}
    if "subject" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE content_items ADD COLUMN subject VARCHAR(30) "
                    f"NOT NULL DEFAULT '{DEFAULT_SUBJECT}'"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_content_items_subject ON content_items (subject)"
                )
            )
