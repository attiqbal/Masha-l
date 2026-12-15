"""Core tables: schools, classes, teachers, pupils, guardian consent and content items.

Pupils have no password and no email. A pupil is a name on a class list, chosen on a device
that a teacher has opened for that class. Teachers sign in with a short PIN.
"""

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mashal.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def _ts(**kw) -> Mapped[datetime]:  # type: ignore[no-untyped-def]
    return mapped_column(DateTime(timezone=True), default=utcnow, **kw)


class School(Base):
    __tablename__ = "schools"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = _ts()

    classes: Mapped[list["SchoolClass"]] = relationship(back_populates="school")
    teachers: Mapped[list["Teacher"]] = relationship(back_populates="school")


class_teachers = Table(
    "class_teachers",
    Base.metadata,
    Column("class_id", ForeignKey("classes.id", ondelete="CASCADE"), primary_key=True),
    Column("teacher_id", ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True),
)


class SchoolClass(Base):
    """A class (section) of one grade in one school, e.g. Grade 5 "A"."""

    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("school_id", "name", name="uq_classes_school_name"),
        CheckConstraint("grade between 1 and 12", name="ck_classes_grade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    grade: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    school: Mapped[School] = relationship(back_populates="classes")
    pupils: Mapped[list["Pupil"]] = relationship(
        back_populates="school_class", order_by="Pupil.display_name"
    )
    teachers: Mapped[list["Teacher"]] = relationship(
        secondary=class_teachers, back_populates="classes"
    )


class Teacher(Base):
    """A teacher, or the head teacher. Signs in with a PIN that is stored only as a hash."""

    __tablename__ = "teachers"
    __table_args__ = (CheckConstraint("role in ('teacher','head')", name="ck_teachers_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey("schools.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), default="teacher")
    pin_hash: Mapped[str] = mapped_column(String(200))
    failed_pin_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _ts()

    school: Mapped[School] = relationship(back_populates="teachers")
    classes: Mapped[list[SchoolClass]] = relationship(
        secondary=class_teachers, back_populates="teachers"
    )


class Pupil(Base):
    """A child on a class list. No password, no email, no photo.

    ``sex`` is kept only so device time can be compared for girls and boys (docs/DESIGN.md).
    """

    __tablename__ = "pupils"
    __table_args__ = (CheckConstraint("sex in ('girl','boy','unrecorded')", name="ck_pupils_sex"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    display_name: Mapped[str] = mapped_column(String(200))
    sex: Mapped[str] = mapped_column(String(12), default="unrecorded")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _ts()

    school_class: Mapped[SchoolClass] = relationship(back_populates="pupils")


CONSENT_KINDS = ("participation", "reading_recording", "elder_story_recording", "research")
CONSENT_METHODS = ("paper_form", "verbal_witnessed")


class GuardianConsent(Base):
    """Append-only consent history for one pupil. The latest row per (pupil, kind) is current.

    A teacher records what a parent or guardian agreed to, on paper or spoken in front of a
    witness. Rows are never edited: withdrawing consent is a new row with granted = false.
    No foreign key on pupil_id on purpose: the record outlives a removed pupil as proof.
    """

    __tablename__ = "guardian_consents"
    __table_args__ = (
        CheckConstraint(
            "kind in ('participation','reading_recording','elder_story_recording','research')",
            name="ck_consent_kind",
        ),
        CheckConstraint("method in ('paper_form','verbal_witnessed')", name="ck_consent_method"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pupil_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(32))
    granted: Mapped[bool] = mapped_column(Boolean)
    method: Mapped[str] = mapped_column(String(20))
    guardian_name: Mapped[str] = mapped_column(String(200), default="")
    form_version: Mapped[str] = mapped_column(String(32), default="")
    recorded_by_teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    recorded_at: Mapped[datetime] = _ts()
