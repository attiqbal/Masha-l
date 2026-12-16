"""Classes, pupils and passages a signed-in teacher may use for reading checks.

A teacher sees only the classes they teach; the head teacher sees every class in the school
(decided 16 Dec 2026, docs/security/AUDIT.md A9). Passages are published content versions of kind
"passage" (``mashal.core.content``), for the class's grade, district-wide or this school's.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import content
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher

PASSAGE_KIND = "passage"


def may_see(teacher: Teacher, cls: SchoolClass) -> bool:
    return cls.school_id == teacher.school_id and (teacher.role == "head" or cls in teacher.classes)


def list_classes(db: Session, teacher: Teacher) -> list[SchoolClass]:
    stmt = (
        select(SchoolClass)
        .where(SchoolClass.school_id == teacher.school_id, SchoolClass.is_active.is_(True))
        .order_by(SchoolClass.grade, SchoolClass.name)
    )
    return [c for c in db.scalars(stmt) if may_see(teacher, c)]


def get_class(db: Session, teacher: Teacher, class_id: int) -> SchoolClass | None:
    cls = db.get(SchoolClass, class_id)
    return cls if cls is not None and may_see(teacher, cls) else None


def list_pupils(db: Session, cls: SchoolClass) -> list[Pupil]:
    stmt = (
        select(Pupil)
        .where(Pupil.class_id == cls.id, Pupil.is_active.is_(True))
        .order_by(Pupil.display_name)
    )
    return list(db.scalars(stmt))


def get_pupil(db: Session, teacher: Teacher, pupil_id: int) -> Pupil | None:
    pupil = db.get(Pupil, pupil_id)
    if pupil is None or not may_see(teacher, pupil.school_class):
        return None
    return pupil


def list_passages(db: Session, teacher: Teacher, grade: int) -> list[ContentVersion]:
    return content.published(db, school_id=teacher.school_id, kind=PASSAGE_KIND, grade=grade)


def get_passage(db: Session, teacher: Teacher, version_id: int) -> ContentVersion | None:
    """A passage that may be used for a new check: published, and visible to this school."""
    v = content.get_published(db, version_id)
    if v is None or v.item.kind != PASSAGE_KIND:
        return None
    if v.item.school_id is not None and v.item.school_id != teacher.school_id:
        return None
    return v
