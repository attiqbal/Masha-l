import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher

# 28 words, made up for tests.
PASSAGE_5 = (
    "زه ښوونځي ته ځم . زما نوم احمد دی . زموږ کلی ښکلی دی . ماشومان کتابونه لولي . "
    "زموږ ښوونځی لوی دی . ښوونکی موږ ته کیسې وايي . زه هره ورځ لولم ."
)


def publish_passage(db, author, approver, *, title="زموږ کلی", body=PASSAGE_5, grade=5, **kw):
    v = wf.create_item(
        db, wf.Actor.of(author), kind="passage", title=title, body=body, grade=grade, **kw
    )
    wf.submit_for_review(db, v, wf.Actor.of(author))
    wf.review(db, v, wf.Actor.of(approver), approve=True)
    wf.publish(db, v, wf.Actor.of(approver))
    db.commit()
    return v


@pytest.fixture
def teachers(db, demo):
    t = {x.name: x for x in db.scalars(select(Teacher))}
    return t["Teacher A"], t["Teacher B"]


@pytest.fixture
def grade5(db, demo):
    return db.scalars(select(SchoolClass).where(SchoolClass.grade == 5)).one()


@pytest.fixture
def pupils5(db, grade5):
    return list(db.scalars(select(Pupil).where(Pupil.class_id == grade5.id).order_by(Pupil.id)))


@pytest.fixture
def passage(db, teachers):
    a, b = teachers
    return publish_passage(db, a, b)


@pytest.fixture
def signed_in(client, teachers):
    r = client.post("/teacher/signin", data={"teacher_id": teachers[0].id, "pin": "1234"})
    assert r.status_code == 303
    return client


@pytest.fixture
def publish(db):
    """publish(author, approver, **kw): a published passage version."""
    return lambda author, approver, **kw: publish_passage(db, author, approver, **kw)
