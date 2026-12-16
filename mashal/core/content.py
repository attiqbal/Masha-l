"""The content approval workflow. No AI ever approves or publishes; teachers decide.

    draft --submit--> in_review --approve (enough teachers)--> approved --publish--> published
      ^                   |                                                            |
      +--request_changes--+                                     retire <---------------+

Who acts is an ``Actor``: a teacher, the system (imports, updates) or the AI. The AI may only
create drafts. Rules:

- Human-written content needs one approval from a teacher who is not its author.
- AI-drafted content needs approvals from two different teachers (the teacher who asked for
  the draft may be one of them, since they did not write it).
- A request for changes sends the version back to draft; earlier approvals then no longer
  count, because each submission starts a new review round.
- Publishing a new version retires the one it replaces. Pupils only ever see published text.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from mashal.core.content_models import (
    CONTENT_KINDS,
    DEFAULT_SUBJECT,
    ContentEvent,
    ContentItem,
    ContentReview,
    ContentVersion,
)
from mashal.core.models import Teacher

APPROVALS_NEEDED_HUMAN = 1
APPROVALS_NEEDED_AI = 2


class WorkflowError(Exception):
    """A step that is not allowed from the version's current state."""


class NotATeacher(WorkflowError):
    """Only a signed-in teacher may review, approve, publish or retire content."""


@dataclass(frozen=True)
class Actor:
    kind: str  # "teacher", "system" or "ai"
    teacher: Teacher | None = None

    @classmethod
    def of(cls, teacher: Teacher) -> "Actor":
        return cls("teacher", teacher)

    @classmethod
    def ai(cls, requested_by: Teacher | None = None) -> "Actor":
        return cls("ai", requested_by)

    @classmethod
    def system(cls) -> "Actor":
        return cls("system")

    @property
    def is_teacher(self) -> bool:
        return self.kind == "teacher" and self.teacher is not None


def _require_teacher(actor: Actor, version: ContentVersion | None = None) -> Teacher:
    if not actor.is_teacher:
        raise NotATeacher(f"{actor.kind} cannot do this; only a teacher can")
    teacher = actor.teacher
    if teacher is None or not teacher.is_active:
        raise NotATeacher("this teacher account is not active")
    if version is not None:
        school_id = version.item.school_id
        if school_id is not None and school_id != teacher.school_id:
            raise NotATeacher("this content belongs to another school")
    return teacher


def _move(db: Session, version: ContentVersion, to: str, actor: Actor, note: str = "") -> None:
    db.add(
        ContentEvent(
            version_id=version.id,
            from_status=version.status,
            to_status=to,
            actor_kind=actor.kind,
            actor_teacher_id=actor.teacher.id
            if actor.kind == "teacher" and actor.teacher
            else None,
            note=note,
        )
    )
    version.status = to
    db.flush()


def _expect(version: ContentVersion, *statuses: str) -> None:
    if version.status not in statuses:
        raise WorkflowError(f"version is {version.status}, expected {' or '.join(statuses)}")


# --- creating and editing ---------------------------------------------------------------


def create_item(
    db: Session,
    actor: Actor,
    *,
    kind: str,
    title: str,
    body: str = "",
    data: dict[str, Any] | None = None,
    grade: int | None = None,
    language: str = "ps",
    school_id: int | None = None,
    subject: str = DEFAULT_SUBJECT,
) -> ContentVersion:
    """A new item with version 1 as a draft. Teachers, the system and the AI may draft."""
    if kind not in CONTENT_KINDS:
        raise WorkflowError(f"unknown content kind {kind!r}")
    from mashal.subjects.registry import subject_keys

    if subject not in subject_keys():
        raise WorkflowError(f"unknown subject {subject!r}")
    if actor.is_teacher and actor.teacher is not None:
        school_id = actor.teacher.school_id if school_id is None else school_id
        if school_id != actor.teacher.school_id:
            raise NotATeacher("teachers create content for their own school")
    item = ContentItem(
        kind=kind, grade=grade, language=language, school_id=school_id, subject=subject
    )
    db.add(item)
    db.flush()
    return _new_version(db, item, actor, title=title, body=body, data=data, number=1)


def _new_version(
    db: Session,
    item: ContentItem,
    actor: Actor,
    *,
    title: str,
    body: str,
    data: dict[str, Any] | None,
    number: int,
) -> ContentVersion:
    version = ContentVersion(
        item_id=item.id,
        version=number,
        title=title,
        body=body,
        data=data,
        ai_drafted=actor.kind == "ai",
        author_teacher_id=actor.teacher.id if actor.teacher else None,
    )
    db.add(version)
    db.flush()
    db.add(
        ContentEvent(
            version_id=version.id,
            from_status=None,
            to_status="draft",
            actor_kind=actor.kind,
            actor_teacher_id=actor.teacher.id if actor.is_teacher else None,
        )
    )
    db.flush()
    db.refresh(version)
    db.expire(item, ["versions"])
    return version


def new_version(
    db: Session,
    item: ContentItem,
    actor: Actor,
    *,
    title: str | None = None,
    body: str | None = None,
    data: dict[str, Any] | None = None,
) -> ContentVersion:
    """Edit an item that is already approved or published: a new draft version, by a teacher.

    The published version stays visible to pupils until the new one is published.
    """
    _require_teacher(actor, item.versions[-1] if item.versions else None)
    if any(v.status in ("draft", "in_review", "approved") for v in item.versions):
        raise WorkflowError("this item already has a version being worked on")
    latest = item.versions[-1]
    number = db.scalar(
        select(func.max(ContentVersion.version)).where(ContentVersion.item_id == item.id)
    )
    return _new_version(
        db,
        item,
        actor,
        title=latest.title if title is None else title,
        body=latest.body if body is None else body,
        data=latest.data if data is None else data,
        number=(number or 0) + 1,
    )


def edit_draft(
    db: Session,
    version: ContentVersion,
    actor: Actor,
    *,
    title: str | None = None,
    body: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    """Teachers edit drafts. An AI-drafted version stays marked as AI-drafted after edits."""
    _require_teacher(actor, version)
    _expect(version, "draft")
    if title is not None:
        version.title = title
    if body is not None:
        version.body = body
    if data is not None:
        version.data = data
    db.flush()


# --- review -----------------------------------------------------------------------------


def approvals_needed(version: ContentVersion) -> int:
    return APPROVALS_NEEDED_AI if version.ai_drafted else APPROVALS_NEEDED_HUMAN


def current_approvals(version: ContentVersion) -> list[ContentReview]:
    return [
        r for r in version.reviews if r.round == version.review_round and r.decision == "approve"
    ]


def submit_for_review(db: Session, version: ContentVersion, actor: Actor) -> None:
    _require_teacher(actor, version)
    _expect(version, "draft")
    version.review_round += 1
    _move(db, version, "in_review", actor)


def review(
    db: Session, version: ContentVersion, actor: Actor, *, approve: bool, note: str = ""
) -> None:
    """A teacher approves, or asks for changes. Only teachers; never the AI."""
    teacher = _require_teacher(actor, version)
    _expect(version, "in_review")
    if approve and not version.ai_drafted and version.author_teacher_id == teacher.id:
        raise WorkflowError("another teacher must approve what you wrote")
    if any(r.teacher_id == teacher.id and r.round == version.review_round for r in version.reviews):
        raise WorkflowError("you have already reviewed this version")
    if not approve and not note.strip():
        raise WorkflowError("say what needs to change")
    db.add(
        ContentReview(
            version_id=version.id,
            round=version.review_round,
            teacher_id=teacher.id,
            decision="approve" if approve else "request_changes",
            note=note,
        )
    )
    db.flush()
    db.refresh(version)
    if not approve:
        _move(db, version, "draft", actor, note)
    elif len({r.teacher_id for r in current_approvals(version)}) >= approvals_needed(version):
        _move(db, version, "approved", actor)


def publish(db: Session, version: ContentVersion, actor: Actor) -> None:
    """Make an approved version the one pupils see; retire the version it replaces."""
    _require_teacher(actor, version)
    _expect(version, "approved")
    for other in version.item.versions:
        if other.id != version.id and other.status == "published":
            _move(db, other, "retired", actor, f"replaced by version {version.version}")
    version.published_at = datetime.now(UTC)
    _move(db, version, "published", actor)


def retire(db: Session, version: ContentVersion, actor: Actor, note: str = "") -> None:
    _require_teacher(actor, version)
    _expect(version, "published")
    _move(db, version, "retired", actor, note)


def send_back_to_draft(db: Session, version: ContentVersion, actor: Actor, note: str) -> None:
    """Withdraw an approved (not yet published) version for more work."""
    _require_teacher(actor, version)
    _expect(version, "approved")
    _move(db, version, "draft", actor, note)


# --- reading ----------------------------------------------------------------------------


def published(
    db: Session,
    *,
    school_id: int | None = None,
    kind: str | None = None,
    grade: int | None = None,
    subject: str | None = None,
) -> list[ContentVersion]:
    """What pupils and adults may see: published versions, district-wide or this school's."""
    stmt = (
        select(ContentVersion)
        .join(ContentItem)
        .where(ContentVersion.status == "published")
        .order_by(ContentItem.id)
    )
    if school_id is not None:
        stmt = stmt.where(or_(ContentItem.school_id.is_(None), ContentItem.school_id == school_id))
    if kind is not None:
        stmt = stmt.where(ContentItem.kind == kind)
    if grade is not None:
        stmt = stmt.where(ContentItem.grade == grade)
    if subject is not None:
        stmt = stmt.where(ContentItem.subject == subject)
    return list(db.scalars(stmt))


def get_published(db: Session, version_id: int) -> ContentVersion | None:
    version = db.get(ContentVersion, version_id)
    return version if version is not None and version.status == "published" else None


def versions_for_teacher(
    db: Session, teacher: Teacher, status: str | None = None, subject: str | None = None
) -> list[ContentVersion]:
    stmt = (
        select(ContentVersion)
        .join(ContentItem)
        .where(or_(ContentItem.school_id.is_(None), ContentItem.school_id == teacher.school_id))
        .order_by(ContentVersion.id.desc())
    )
    if status:
        stmt = stmt.where(ContentVersion.status == status)
    if subject:
        stmt = stmt.where(ContentItem.subject == subject)
    return list(db.scalars(stmt))
