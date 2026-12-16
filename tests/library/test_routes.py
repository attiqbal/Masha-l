from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, Teacher
from mashal.library import exercises, practice
from mashal.library.models import PracticeState, ReadingEvent
from mashal.library.samples import import_samples


def test_library_needs_a_signed_in_pupil(client, demo):
    for path in ["/library/", "/library/practice", "/library/letters", "/library/api/deck"]:
        r = client.get(path)
        assert r.status_code == 303 and r.headers["location"] == "/", path


def test_drafts_are_never_shown(client, db, demo, signin):
    import_samples(db)
    db.commit()
    signin("ملالۍ")
    r = client.get("/library/")
    assert "زموږ کلی" not in r.text
    assert "have not published any stories yet" in r.text
    draft = db.scalars(select(ContentVersion)).first()
    assert client.get(f"/library/read/{draft.id}").status_code == 404


def test_import_is_idempotent(db, published):
    assert import_samples(db) == []


def test_pages_render_right_to_left_with_bundled_font(client, pupil, published):
    paths = [
        "/library/",
        f"/library/read/{published['our-village']}",
        "/library/letters",
        "/library/practice",
    ]
    for path in paths:
        r = client.get(path)
        assert r.status_code == 200, path
        assert 'dir="rtl"' in r.text
        assert "/static/fonts/fonts.css" in r.text
        assert f'name="mashal-pupil" content="{pupil.id}"' in r.text
    assert client.get("/static/fonts/NotoNaskhArabic-Regular.subset.woff2").status_code == 200


def test_shelf_lists_stories_and_money_stories(client, pupil, published):
    r = client.get("/library/")
    assert "زموږ کلی" in r.text and "د زرمینې د سپما بکس" in r.text
    assert "sample · not yet checked" in r.text


def test_reader_wraps_each_word_for_read_along(client, pupil, published):
    r = client.get(f"/library/read/{published['our-village']}")
    assert 'data-i="0"' in r.text
    assert "CC BY 4.0" in r.text
    assert "not yet checked by a native Pashto speaker" in r.text
    assert client.get("/library/read/999999").status_code == 404


def test_audio_route_refuses_paths(client, pupil):
    assert client.get("/library/audio/..%2Fletters.json").status_code == 404
    assert client.get("/library/audio/missing.mp3").status_code == 404


def test_service_worker_is_scoped_to_library(client):
    r = client.get("/library/sw.js")
    assert r.status_code == 200
    assert r.headers["service-worker-allowed"] == "/library/"
    assert "mashal-library-" in r.text


def test_pupil_pages_are_marked_for_the_offline_cache(client, db, pupil, published):
    # Each pupil page says whose it is, so the service worker keeps it for that pupil only,
    # and no shared cache keeps it at all.
    for path in [
        "/library/",
        "/library/practice",
        "/library/letters",
        f"/library/read/{published['our-village']}",
    ]:
        r = client.get(path)
        assert r.headers["x-mashal-pupil"] == str(pupil.id), path
        assert r.headers["cache-control"] == "private, no-cache", path
    # Every story on the shelf is offered for keeping.
    shelf = client.get("/library/").text
    assert shelf.count("data-keep") == len(published)
    # The deck and the sync API are never kept as pages.
    assert "x-mashal-pupil" not in client.get("/library/api/deck").headers


def test_service_worker_keeps_only_pupil_pages_and_forgets_on_sign_out(client):
    sw = client.get("/library/sw.js").text
    assert "X-Mashal-Pupil" in sw
    assert 'msg.type === "signed-out"' in sw
    assert "opaqueredirect" in sw  # sent back to sign-in: forget the pupil's pages
    # Only the shelf, practice, letters and stories are kept as pages.
    assert r"^\/library\/(|practice|letters|money|read\/\d+)$" in sw


def test_story_with_recording_gets_player_and_timings(
    client, db, pupil, published, monkeypatch, tmp_path
):
    from mashal.library import content

    (tmp_path / "v.ogg").write_bytes(b"OggS")
    monkeypatch.setattr(content, "AUDIO_DIR", tmp_path)
    v = db.get(ContentVersion, published["our-village"])
    n = len(v.body.split())
    v.data = {
        **v.data,
        "audio": {
            "file": "v.ogg",
            "timings": [i * 0.5 for i in range(n)],
            "recorded_by": "Teacher A",
        },
    }
    db.commit()
    r = client.get(f"/library/read/{v.id}")
    assert "data-timings='[0.0, 0.5," in r.text
    assert 'src="/library/audio/v.ogg"' in r.text
    assert "Read by Teacher A" in r.text
    assert client.get("/library/audio/v.ogg").content == b"OggS"
    # The shelf asks the offline cache to keep the recording with the story.
    assert 'data-audio="/library/audio/v.ogg"' in client.get("/library/").text

    # Timings that no longer fit the text (it was edited) are left out, not misapplied.
    v.data = {**v.data, "audio": {**v.data["audio"], "timings": [0, 1]}}
    db.commit()
    assert "data-timings" not in client.get(f"/library/read/{v.id}").text


def test_timing_tool_is_for_teachers(client, db, published):
    sid = published["our-village"]
    assert client.get(f"/library/timing/{sid}").headers["location"] == "/teacher/signin"
    head = db.scalars(select(Teacher).filter_by(name="Head Teacher")).one()
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    r = client.get(f"/library/timing/{sid}")
    assert r.status_code == 200 and "data-words=" in r.text


def test_deck_starts_with_new_items_in_curriculum_order(client, db, pupil):
    d = client.get("/library/api/deck").json()
    assert d["pupil"] == pupil.id
    pool = exercises.pool(db, pupil.school_class.school_id)
    assert [i["id"] for i in d["items"]] == practice.curriculum(pool=pool)[:4]
    assert d["items"][0]["id"] == "picture:house"  # the first published set: home and family
    assert d["rules_version"] == practice.RULES_VERSION


def _answer(key, pupil_id, item, answer):
    return {"key": key, "pupil": pupil_id, "item": item, "answer": answer, "at": "x"}


def test_sync_marks_answers_and_is_idempotent(client, db, pupil):
    item = practice.item("picture:apple")
    other_class = db.scalars(select(Pupil).filter_by(display_name="وحید")).one()  # Grade 6 only
    batch = {
        "answers": [
            _answer("k-right-0001", pupil.id, item.id, item.answer),
            _answer("k-unknown-01", pupil.id, "first:nope", "x"),
            _answer("k-stranger-1", other_class.id, item.id, item.answer),
        ]
    }
    res = client.post("/library/api/sync", json=batch).json()["results"]
    assert res["k-right-0001"] == {"status": "ok", "correct": True}
    assert res["k-unknown-01"]["status"] == "rejected"
    assert res["k-stranger-1"]["status"] == "rejected"

    again = client.post("/library/api/sync", json=batch).json()["results"]
    assert again["k-right-0001"]["status"] == "duplicate"

    state = db.get(PracticeState, (pupil.id, item.id))
    assert state.box == 2 and state.answers == 1  # counted once

    # A right answer is not due again today, so the deck moves on.
    d = client.get("/library/api/deck").json()
    assert item.id not in [i["id"] for i in d["items"]]


def test_wrong_answer_comes_back_first(client, pupil):
    item = practice.item("first:cat")
    client.post(
        "/library/api/sync", json={"answers": [_answer("k-wrong-0001", pupil.id, item.id, "x")]}
    )
    d = client.get("/library/api/deck").json()
    assert d["items"][0]["id"] == item.id and d["items"][0]["box"] == 1


def test_outbox_from_an_earlier_pupil_on_the_same_device_is_accepted(client, db, pupil):
    first = pupil
    client.post("/signout")
    second = db.scalars(select(Pupil).filter_by(display_name="زرغونه")).one()
    client.post("/signin", data={"pupil_id": second.id})
    item = practice.item("picture:cat")
    res = client.post(
        "/library/api/sync",
        json={
            "answers": [
                _answer("k-first-0001", first.id, item.id, item.answer),
                _answer("k-second-001", second.id, item.id, item.answer),
            ]
        },
    ).json()["results"]
    assert {r["status"] for r in res.values()} == {"ok"}


def test_closed_device_cannot_sync(client, db, published):
    r = client.post("/library/api/sync", json={"answers": []})
    assert r.status_code == 401  # the device keeps its outbox until a teacher opens it


def test_reading_events(client, db, pupil, published):
    sid = published["our-village"]
    ev = {"key": "e-open-00001", "pupil": pupil.id, "story": sid, "kind": "open", "seconds": 95}
    bad = {**ev, "key": "e-bad-000001", "story": 999999}
    res = client.post("/library/api/sync", json={"events": [ev, bad]}).json()["results"]
    assert res == {"e-open-00001": {"status": "ok"}, "e-bad-000001": {"status": "rejected"}}
    again = client.post("/library/api/sync", json={"events": [ev]}).json()["results"]
    assert again["e-open-00001"]["status"] == "duplicate"
    assert db.scalars(select(ReadingEvent)).one().seconds == 95


def test_other_schools_content_is_hidden(client, db, pupil):
    from mashal.core import admin

    other = admin.add_school(db, "Other School", "Khyber")
    t = admin.add_teacher(db, other, "Other Teacher", "1234")
    t2 = admin.add_teacher(db, other, "Other Teacher 2", "1234")
    v = wf.create_item(db, wf.Actor.of(t), kind="story", title="بله کیسه", body="یو دوه", grade=5)
    wf.submit_for_review(db, v, wf.Actor.of(t))
    wf.review(db, v, wf.Actor.of(t2), approve=True)
    wf.publish(db, v, wf.Actor.of(t2))
    db.commit()
    assert "بله کیسه" not in client.get("/library/").text
    assert client.get(f"/library/read/{v.id}").status_code == 404


def test_sync_refuses_malformed_batches(client, pupil):
    r = client.post(
        "/library/api/sync",
        json={"events": [{"key": "short", "pupil": pupil.id, "story": 1, "kind": "open"}]},
    )
    assert r.status_code == 422


def test_levelled_passages_go_to_reading_checks_not_the_shelf(client, db, pupil, published):
    from mashal.reading_check import roster

    teacher = db.scalars(select(Teacher).filter_by(name="Teacher A")).one()
    titles = {v.title for v in roster.list_passages(db, teacher, 5)}
    assert "زما پیشو" in titles and "د مېوې دوکان" in titles
    assert "زموږ چرګه" not in titles  # a grade 6 passage
    assert "زما پیشو" not in client.get("/library/").text


def test_passages_wait_for_a_native_speaker_check(client, db, published):
    head = db.scalars(select(Teacher).filter_by(name="Head Teacher")).one()
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    r = client.get("/library/teacher/language")
    assert "Reading-check passages" in r.text and "My cat" in r.text
