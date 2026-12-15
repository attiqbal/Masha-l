from sqlalchemy import select

from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher


def _signin(client, db, name):
    t = db.scalars(select(Teacher).where(Teacher.name == name)).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})


def test_teacher_pages_take_content_to_published(client, db, demo):
    _signin(client, db, "Teacher A")
    r = client.post(
        "/teacher/content/new",
        data={"kind": "story", "title": "د اوبو کیسه", "body": "متن", "grade": 5},
    )
    vid = int(r.headers["location"].rsplit("/", 1)[1])
    assert "د اوبو کیسه" in client.get(f"/teacher/content/{vid}").text
    client.post(f"/teacher/content/{vid}/submit")

    r = client.post(f"/teacher/content/{vid}/approve")
    assert "error=" in r.headers["location"]
    assert "another teacher must approve" in client.get(r.headers["location"]).text

    client.post("/teacher/signout")
    _signin(client, db, "Teacher B")
    client.post(f"/teacher/content/{vid}/approve")
    client.post(f"/teacher/content/{vid}/publish")
    db.expire_all()
    assert db.get(ContentVersion, vid).status == "published"
    assert "د اوبو کیسه" in client.get("/teacher/content?status=published").text


def test_content_pages_need_a_teacher(client, demo):
    assert client.get("/teacher/content").headers["location"] == "/teacher/signin"
    r = client.post("/teacher/content/new", data={"kind": "story", "title": "x"})
    assert r.headers["location"] == "/teacher/signin"
