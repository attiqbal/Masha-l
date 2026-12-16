from urllib.parse import quote

from sqlalchemy import select

from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher
from mashal.library import language


def _teacher(db, name):
    return db.scalars(select(Teacher).filter_by(name=name)).one()


def _sign_in_teacher(client, db, name="Teacher A"):
    t = _teacher(db, name)
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    return t


def _check(client, db, key, verdict, school_id, **extra):
    t = language.find_target(db, school_id, key)
    data = {"key": key, "verdict": verdict, "seen": language.text_hash(t.text), **extra}
    return client.post("/library/teacher/language/item", data=data)


def test_teacher_pages_need_a_teacher(client, demo):
    assert client.get("/library/teacher/language").headers["location"] == "/teacher/signin"


def test_everything_starts_unchecked(client, db, published):
    t = _sign_in_teacher(client, db)
    page = client.get("/library/teacher/language")
    assert page.status_code == 200
    assert "Our village" in page.text and "Screen labels" in page.text
    sts = language.statuses(db, language.all_targets(db, t.school_id))
    assert {s.state for s in sts} == {"unchecked"}
    assert client.get("/library/teacher/").status_code == 200


def test_ok_clears_the_sample_tag_for_pupils(client, db, published, signin):
    t = _sign_in_teacher(client, db)
    key = f"version:{published['our-village']}"
    r = _check(client, db, key, "ok", t.school_id)
    assert r.status_code == 303
    page = client.get("/library/teacher/language/item", params={"key": key})
    assert "Reads correctly" in page.text
    signin("ملالۍ")
    shelf = client.get("/library/").text
    assert shelf.count("not yet checked") == len(published) - 1
    read = client.get(f"/library/read/{published['our-village']}").text
    assert "not yet checked by a native Pashto speaker" not in read


def test_needs_fix_hides_a_story_from_pupils(client, db, published, signin):
    t = _sign_in_teacher(client, db)
    key = f"version:{published['village-spring']}"
    r = _check(client, db, key, "needs_fix", t.school_id, note="ککړه spelling")
    assert r.status_code == 303
    signin("ملالۍ")
    assert "د کلی چینه" not in client.get("/library/").text
    assert client.get(f"/library/read/{published['village-spring']}").status_code == 404


def test_needs_fix_must_say_what(client, db, published):
    t = _sign_in_teacher(client, db)
    r = _check(client, db, "word:apple", "needs_fix", t.school_id, suggestion="", note="")
    assert "error=why" in r.headers["location"]


def test_editing_text_makes_it_unchecked_again(client, db, published):
    t = _sign_in_teacher(client, db)
    key = f"version:{published['our-village']}"
    _check(client, db, key, "ok", t.school_id)
    v = db.get(ContentVersion, published["our-village"])
    v.body = v.body + "\nنوې کرښه"
    db.commit()
    target = language.find_target(db, t.school_id, key)
    assert language.statuses(db, [target])[0].state == "changed"


def test_stale_page_is_refused(client, db, published):
    _sign_in_teacher(client, db)
    r = client.post(
        "/library/teacher/language/item",
        data={"key": "word:apple", "verdict": "ok", "seen": "0" * 64},
    )
    assert "error=changed" in r.headers["location"]


def test_author_cannot_check_own_story(client, db, demo):
    from mashal.core import content as wf

    a = _teacher(db, "Teacher A")
    v = wf.create_item(db, wf.Actor.of(a), kind="story", title="کیسه", body="یو دوه", grade=5)
    db.commit()
    _sign_in_teacher(client, db, "Teacher A")
    r = _check(client, db, f"version:{v.id}", "ok", a.school_id)
    assert "error=own" in r.headers["location"]


def test_word_needing_a_fix_leaves_practice_and_is_exported(client, db, published, signin):
    t = _sign_in_teacher(client, db)
    _check(client, db, "word:apple", "needs_fix", t.school_id, suggestion="مڼې")
    fixes = client.get("/library/teacher/language/fixes.json").json()
    assert fixes == [{"target": "word:apple", "text": "مڼه", "suggestion": "مڼې", "note": ""}]
    signin("ملالۍ")
    deck = client.get("/library/api/deck").json()["items"]
    assert not any(i["id"].endswith(":apple") for i in deck)


def test_item_page_escapes_key(client, db, published):
    _sign_in_teacher(client, db)
    r = client.get("/library/teacher/language/item?key=" + quote("letter:ښ"))
    assert r.status_code == 200 and "ښوونځے" in r.text
    assert client.get("/library/teacher/language/item?key=nope").status_code == 404
