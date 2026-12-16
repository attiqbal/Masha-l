"""The money path: money stories in a fixed order of everyday money ideas."""

from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher
from mashal.library import content, money


def _teacher(db, name):
    return db.scalars(select(Teacher).filter_by(name=name)).one()


def _finish(client, pupil, version_id, key):
    r = client.post(
        "/library/api/sync",
        json={"events": [{"key": key, "pupil": pupil.id, "story": version_id, "kind": "finish"}]},
    )
    assert r.json()["results"][key]["status"] == "ok"


def test_track_has_eight_steps_and_every_sample_money_story_is_on_one():
    assert [s.topic for s in money.steps()] == [
        "needs-wants",
        "prices-change",
        "saving",
        "earning",
        "planning",
        "records",
        "borrowing",
        "keeping-safe",
    ]
    money_samples = [s for s in content.samples() if s.kind == "money_story"]
    assert {s.data["money_topic"] for s in money_samples} == money.topics()


def test_path_follows_the_track_and_marks_the_next_step(client, db, pupil, published):
    r = client.get("/library/money")
    assert r.status_code == 200
    assert r.headers["x-mashal-pupil"] == str(pupil.id)
    steps = money.path(db, pupil.school_class.school_id, pupil)
    assert [p.step.topic for p in steps] == [s.topic for s in money.steps()]
    assert steps[0].is_next and not any(p.done for p in steps)

    _finish(client, pupil, published["needs-and-wants"], "finish-needs-1")
    steps = money.path(db, pupil.school_class.school_id, pupil)
    assert steps[0].done and steps[1].is_next
    page = client.get("/library/money").text
    assert page.count('class="path-step done') == 1
    assert 'class="path-step next' in page


def test_shelf_and_reader_link_to_the_path(client, pupil, published):
    shelf = client.get("/library/").text
    assert 'href="/library/money"' in shelf and "path-banner" in shelf
    r = client.get(f"/library/read/{published['savings-box']}").text
    assert "path-crumb" in r and 'href="/library/money" data-finish' in r
    plain = client.get(f"/library/read/{published['our-village']}").text
    assert "path-crumb" not in plain and 'href="/library/" data-finish' in plain


def test_teacher_puts_a_new_money_story_on_a_step(client, db, demo, published):
    a, b = _teacher(db, "Teacher A"), _teacher(db, "Teacher B")
    v = wf.create_item(
        db, wf.Actor.of(a), kind="money_story", title="د بازار ورځ", body="یوه کیسه.", grade=5
    )
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(b), approve=True)
    wf.publish(db, v, wf.Actor.of(b))
    db.commit()
    assert all(v.id not in [s.id for s in p.stories] for p in money.path(db, demo.id))

    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    assert "د بازار ورځ" in client.get("/library/teacher/money").text
    r = client.post(
        "/library/teacher/money",
        data={"item_id": v.item_id, "topic": "saving"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    saving = next(p for p in money.path(db, demo.id) if p.step.topic == "saving")
    assert v.id in [s.id for s in saving.stories]

    # Taking a sample off the path: the step disappears for pupils if it has no other story.
    box = db.get(ContentVersion, published["savings-box"])
    client.post("/library/teacher/money", data={"item_id": box.item_id, "topic": ""})
    client.post("/library/teacher/money", data={"item_id": v.item_id, "topic": ""})
    assert "saving" not in [p.step.topic for p in money.path(db, demo.id)]
    # Not a money story, or an unknown step: refused.
    story = db.get(ContentVersion, published["our-village"])
    assert (
        client.post(
            "/library/teacher/money", data={"item_id": story.item_id, "topic": "saving"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/library/teacher/money", data={"item_id": box.item_id, "topic": "lottery"}
        ).status_code
        == 400
    )


def test_class_page_counts_girls_and_boys_per_step(client, db, demo, published, signin):
    pupil = signin("ملالۍ")  # a girl in the demo
    _finish(client, pupil, published["needs-and-wants"], "finish-needs-2")
    cls = pupil.school_class
    first = money.class_steps(db, cls)[0]
    assert first.step.topic == "needs-wants"
    assert first.done[pupil.sex] == 1 and sum(first.done.values()) == 1
    head = _teacher(db, "Head Teacher")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    page = client.get(f"/library/teacher/classes/{cls.id}").text
    assert "Money path" in page and "1. Needs and wants" in page


def test_a_story_marked_needs_fix_leaves_the_path(client, db, pupil, published):
    from mashal.library import language

    school_id = pupil.school_class.school_id
    t = language.find_target(db, school_id, f"version:{published['eid-plan']}")
    language.record(
        db, _teacher(db, "Head Teacher"), t, "needs_fix", language.text_hash(t.text), note="x"
    )
    assert "planning" not in [p.step.topic for p in money.path(db, school_id)]
