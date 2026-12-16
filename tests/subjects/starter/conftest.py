import pytest
from starter_packs import load_drafts, one, packs, sign_in

from mashal.core import content as wf
from mashal.core.models import Teacher


@pytest.fixture
def teachers(db, demo):
    return one(db, Teacher, name="Teacher A"), one(db, Teacher, name="Teacher B")


@pytest.fixture
def decks(db, teachers):
    """Every bundled deck, checked by Teacher B and published. By pack name."""
    a, b = teachers
    out = {}
    for name, v in zip(packs(), load_drafts(db), strict=True):
        wf.submit_for_review(db, v, wf.Actor.of(a))
        wf.review(db, v, wf.Actor.of(b), approve=True)
        wf.publish(db, v, wf.Actor.of(b))
        out[name] = v
    db.commit()
    return out


@pytest.fixture
def pupil(client, db, decks):
    return sign_in(client, db)


@pytest.fixture
def teacher_client(client, db, teachers):
    a, _ = teachers
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    return client
