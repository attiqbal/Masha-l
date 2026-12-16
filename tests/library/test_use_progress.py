from sqlalchemy import select

from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library import practice, progress


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _sync(client, answers=(), events=()):
    return client.post("/library/api/sync", json={"answers": list(answers), "events": list(events)})


def test_class_page_counts_use_and_equal_access(client, db, published, signin):
    girl = signin("ملالۍ")  # Grade 5 girl
    boy = _one(db, Pupil, display_name="احمد")
    sid = published["our-village"]
    item = practice.item("first:cat")
    _sync(
        client,
        answers=[
            {"key": "a-girl-00001", "pupil": girl.id, "item": item.id, "answer": "x"},
            {"key": "a-boy-000001", "pupil": boy.id, "item": item.id, "answer": "x"},
            {"key": "a-boy-000002", "pupil": boy.id, "item": "picture:cat", "answer": "پیشو"},
        ],
        events=[
            {"key": "e-girl-00001", "pupil": girl.id, "story": sid, "kind": "open", "seconds": 600},
            {"key": "e-girl-00002", "pupil": girl.id, "story": sid, "kind": "finish"},
            {
                "key": "e-boy-000001",
                "pupil": boy.id,
                "story": None,
                "kind": "practice",
                "seconds": 300,
            },
        ],
    )
    cls = _one(db, SchoolClass, name="Grade 5")
    cu = progress.class_use(db, cls)
    by_sex = {r.sex: r for r in cu.access}
    assert by_sex["girl"].seconds == 600 and by_sex["boy"].seconds == 300
    assert by_sex["girl"].pupils == 4 and by_sex["boy"].pupils == 2
    assert cu.hard_words[0] == ("پیشو", "cat", 2)
    names = [u.pupil.display_name for u in cu.pupils]
    assert names == sorted(names)  # by name, never ranked
    g = next(u for u in cu.pupils if u.pupil.id == girl.id)
    assert g.stories_finished == {sid} and g.reading_seconds == 600

    head = _one(db, Teacher, name="Head Teacher")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    page = client.get(f"/library/teacher/classes/{cls.id}")
    assert page.status_code == 200
    assert "Equal access" in page.text and "10 min" in page.text
    detail = client.get(f"/library/teacher/pupils/{boy.id}")
    assert detail.status_code == 200 and "Still learning" in detail.text


def test_practice_time_needs_no_story_and_stories_need_one(client, db, published, signin):
    p = signin("ملالۍ")
    r = _sync(
        client,
        events=[
            {"key": "e-prac-00001", "pupil": p.id, "kind": "practice", "seconds": 60},
            {"key": "e-prac-00002", "pupil": p.id, "kind": "practice", "story": 1, "seconds": 60},
            {"key": "e-open-00001", "pupil": p.id, "kind": "open", "seconds": 60},
        ],
    ).json()["results"]
    assert r["e-prac-00001"]["status"] == "ok"
    assert r["e-prac-00002"]["status"] == "rejected"
    assert r["e-open-00001"]["status"] == "rejected"


def test_teacher_sees_only_own_classes(client, db, published):
    a = _one(db, Teacher, name="Teacher A")  # teaches Grade 5 only
    grade6 = _one(db, SchoolClass, name="Grade 6")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    assert client.get(f"/library/teacher/classes/{grade6.id}").status_code == 404
    only6 = _one(db, Pupil, display_name="وحید")
    assert client.get(f"/library/teacher/pupils/{only6.id}").status_code == 404
    home = client.get("/library/teacher/").text
    assert "Grade 5" in home and f"/library/teacher/classes/{grade6.id}" not in home
