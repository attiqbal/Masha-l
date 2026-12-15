"""Setting up a school from the command line: schools, teachers, classes and class lists.

Used by the ``mashal`` command and by tests. Pupils are imported from a CSV with the
columns ``name`` and optionally ``sex`` (girl, boy).
"""

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from mashal.core.models import Pupil, School, SchoolClass, Teacher
from mashal.core.security import hash_pin


def add_school(db: Session, name: str, district: str = "") -> School:
    school = School(name=name, district=district)
    db.add(school)
    db.flush()
    return school


def add_teacher(db: Session, school: School, name: str, pin: str, role: str = "teacher") -> Teacher:
    teacher = Teacher(school_id=school.id, name=name, pin_hash=hash_pin(pin), role=role)
    db.add(teacher)
    db.flush()
    return teacher


def set_teacher_pin(db: Session, teacher: Teacher, pin: str) -> None:
    teacher.pin_hash = hash_pin(pin)
    teacher.failed_pin_attempts = 0
    teacher.locked_until = None
    db.flush()


def add_class(
    db: Session, school: School, name: str, grade: int, teachers: list[Teacher] | None = None
) -> SchoolClass:
    cls = SchoolClass(school_id=school.id, name=name, grade=grade)
    cls.teachers = list(teachers or [])
    db.add(cls)
    db.flush()
    return cls


def add_pupil(db: Session, cls: SchoolClass, name: str, sex: str = "unrecorded") -> Pupil:
    pupil = Pupil(class_id=cls.id, display_name=name.strip(), sex=sex or "unrecorded")
    db.add(pupil)
    db.flush()
    return pupil


def import_class_list(db: Session, cls: SchoolClass, csv_path: Path) -> list[Pupil]:
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    pupils = []
    for row in rows:
        name = (row.get("name") or "").strip()
        if not name:
            continue
        sex = (row.get("sex") or "").strip().lower()
        pupils.append(add_pupil(db, cls, name, sex if sex in ("girl", "boy") else "unrecorded"))
    return pupils
