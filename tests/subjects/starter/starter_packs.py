"""Bundled starter packs, for the tests."""

import json
from pathlib import Path

from sqlalchemy import select

from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs as packs_loader

PACKS = Path(__file__).parents[3] / "mashal" / "subjects" / "starter" / "content"


def packs() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text("utf-8")) for p in sorted(PACKS.glob("*.json"))}


def load_drafts(db) -> list:
    """The bundled decks as district-wide system drafts, in pack file order."""
    return packs_loader.load(db, "starter").drafts


def one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def open_device(client, db, class_name="Grade 5"):
    head = one(db, Teacher, name="Head Teacher")
    cls = one(db, SchoolClass, name=class_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    return cls


def sign_in(client, db, name="ملالۍ"):
    cls = open_device(client, db)
    pupil = one(db, Pupil, display_name=name, class_id=cls.id)
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil
