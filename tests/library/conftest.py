import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library.exercises import import_sets
from mashal.library.samples import import_samples


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


@pytest.fixture
def published(db, demo):
    """The sample stories and practice sets, imported as drafts, then approved and published
    by teachers. Returns the stories' version ids by source id."""
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    versions = import_samples(db)
    for v in versions:
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    for v in import_sets(db):  # practice words and letters, through the same workflow
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
    db.commit()
    return {v.data["source_id"]: v.id for v in versions}


def open_device(client, db, class_name="Grade 5"):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name=class_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    return cls


def sign_in(client, db, name, class_name="Grade 5"):
    cls = open_device(client, db, class_name)
    pupil = _one(db, Pupil, display_name=name, class_id=cls.id)
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


@pytest.fixture
def signin(client, db):
    return lambda name, class_name="Grade 5": sign_in(client, db, name, class_name)


@pytest.fixture
def pupil(client, db, published):
    return sign_in(client, db, "ملالۍ")
