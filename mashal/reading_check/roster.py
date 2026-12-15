"""Where the reading check gets classes, pupils and passages from.

This is the only module that reads the temporary ``RcStub*`` tables. When the core
models and the content-approval workflow land, these functions switch to them and
the rest of the reading check stays the same.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import RcStubClass, RcStubPassage, RcStubPupil


@dataclass(frozen=True)
class ClassInfo:
    id: int
    name: str
    grade: int


@dataclass(frozen=True)
class PupilInfo:
    id: int
    class_id: int
    name: str
    sex: str


@dataclass(frozen=True)
class PassageInfo:
    id: int
    title: str
    grade: int
    body: str
    version: int


def _class(c: RcStubClass) -> ClassInfo:
    return ClassInfo(c.id, c.name, c.grade)


def _pupil(p: RcStubPupil) -> PupilInfo:
    return PupilInfo(p.id, p.class_id, p.name, p.sex)


def _passage(p: RcStubPassage) -> PassageInfo:
    return PassageInfo(p.id, p.title, p.grade, p.body, p.version)


def list_classes(db: Session) -> list[ClassInfo]:
    rows = db.scalars(select(RcStubClass).order_by(RcStubClass.grade, RcStubClass.name))
    return [_class(c) for c in rows]


def get_class(db: Session, class_id: int) -> ClassInfo | None:
    c = db.get(RcStubClass, class_id)
    return _class(c) if c else None


def list_pupils(db: Session, class_id: int) -> list[PupilInfo]:
    rows = db.scalars(
        select(RcStubPupil).where(RcStubPupil.class_id == class_id).order_by(RcStubPupil.name)
    )
    return [_pupil(p) for p in rows]


def get_pupil(db: Session, pupil_id: int) -> PupilInfo | None:
    p = db.get(RcStubPupil, pupil_id)
    return _pupil(p) if p else None


def list_passages(db: Session, grade: int | None = None) -> list[PassageInfo]:
    """Only published passages can be used for a check."""
    q = select(RcStubPassage).where(RcStubPassage.status == "published")
    if grade is not None:
        q = q.where(RcStubPassage.grade == grade)
    return [_passage(p) for p in db.scalars(q.order_by(RcStubPassage.grade, RcStubPassage.title))]


def get_passage(db: Session, passage_id: int) -> PassageInfo | None:
    p = db.get(RcStubPassage, passage_id)
    return _passage(p) if p and p.status == "published" else None
