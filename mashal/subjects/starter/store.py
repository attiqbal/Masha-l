"""Finding starter decks: ``exercise`` items of subject "starter" whose data names a deck type.

Pupils see only published decks of their school (or district-wide ones); teachers see every
version. A deck whose type appears twice (say a school edited its own numbers deck) shows each.
"""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from mashal.core.content_models import ContentItem, ContentVersion
from mashal.subjects.starter.decks import DECK_ORDER, DECK_TYPES, Deck, parse  # noqa: F401

SUBJECT_KEY = "starter"


def deck_type_of(v: ContentVersion | None) -> str | None:
    if v is None or v.item.kind != "exercise" or v.item.subject != SUBJECT_KEY:
        return None
    t = (v.data or {}).get("starter")
    return t if t in DECK_TYPES else None


def deck_of(v: ContentVersion) -> Deck:
    return parse(deck_type_of(v) or "", v.body)


def _sort_key(v: ContentVersion) -> tuple:
    return (DECK_ORDER.index(deck_type_of(v)), v.item_id, v.version)


def versions(db: Session, school_id: int, status: str | None = "published") -> list[ContentVersion]:
    stmt = (
        select(ContentVersion)
        .join(ContentItem)
        .where(
            ContentItem.kind == "exercise",
            ContentItem.subject == SUBJECT_KEY,
            or_(ContentItem.school_id.is_(None), ContentItem.school_id == school_id),
        )
    )
    if status is not None:
        stmt = stmt.where(ContentVersion.status == status)
    return sorted((v for v in db.scalars(stmt) if deck_type_of(v)), key=_sort_key)


def latest_versions(db: Session, school_id: int) -> list[ContentVersion]:
    """For teachers: each deck item's newest version (whatever its state)."""
    newest: dict[int, ContentVersion] = {}
    for v in versions(db, school_id, status=None):
        if v.item_id not in newest or v.version > newest[v.item_id].version:
            newest[v.item_id] = v
    return sorted(newest.values(), key=_sort_key)


def published(db: Session, school_id: int, version_id: int) -> ContentVersion | None:
    v = db.get(ContentVersion, version_id)
    if (
        deck_type_of(v) is None
        or v.status != "published"
        or v.item.school_id not in (None, school_id)
    ):
        return None
    return v


def for_teacher(db: Session, school_id: int, version_id: int) -> ContentVersion | None:
    v = db.get(ContentVersion, version_id)
    if deck_type_of(v) is None or v.item.school_id not in (None, school_id):
        return None
    return v
