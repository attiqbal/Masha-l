import re
from html import unescape

from sqlalchemy import select
from starter_packs import load_drafts, sign_in

from mashal.core import content as wf
from mashal.subjects.starter import audio, practice, store
from mashal.subjects.starter.models import StarterClip

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 64


def test_pupil_sees_the_published_decks(client, pupil, decks):
    r = client.get("/subjects/starter/home")
    assert r.status_code == 200
    for v in decks.values():
        assert f"/subjects/starter/deck/{v.id}" in r.text
    assert "not yet checked" in r.text


def test_drafts_never_reach_pupils(client, db, demo):
    drafts = load_drafts(db)
    db.commit()
    sign_in(client, db)
    r = client.get("/subjects/starter/home")
    assert r.status_code == 200 and "/subjects/starter/deck/" not in r.text
    assert client.get(f"/subjects/starter/deck/{drafts[0].id}").status_code == 404


def test_deck_page_shows_every_card(client, pupil, decks):
    r = client.get(f"/subjects/starter/deck/{decks['numbers'].id}")
    assert r.status_code == 200
    assert "۱۰۰" in r.text and "سل" in r.text
    r = client.get(f"/subjects/starter/deck/{decks['colours'].id}")
    assert "background: #d62828" in r.text
    r = client.get(f"/subjects/starter/deck/{decks['shapes'].id}")
    assert "<svg" in r.text
    r = client.get(f"/subjects/starter/deck/{decks['pashto-alphabet'].id}")
    assert 'href="/library/letters"' in r.text  # the letter chart shows joined shapes


def test_pages_need_a_pupil(client, decks):
    r = client.get(f"/subjects/starter/deck/{decks['numbers'].id}")
    assert r.status_code in (303, 401, 403)


def _form(html):
    fields = dict(re.findall(r'name="(item_id|seed|i|right)" value="([^"]*)"', html))
    choices = [unescape(c) for c in re.findall(r'name="answer" value="([^"]*)"', html)]
    return fields, choices


def test_a_practice_round_marks_each_answer_and_ends(client, db, pupil, decks):
    v = decks["colours"]
    deck = store.deck_of(v)
    url = f"/subjects/starter/deck/{v.id}/practice"
    r = client.get(url + "?seed=s1")
    right = 0
    for n in range(practice.ROUND):
        fields, choices = _form(r.text)
        it = practice.item(deck, fields["item_id"])
        answer = it.answer if n % 2 == 0 else next(c for c in choices if c != it.answer)
        right += n % 2 == 0
        r = client.post(url, data={**fields, "answer": answer})
        assert r.status_code == 200
        assert ("feedback right" in r.text) == (n % 2 == 0)
        nxt = unescape(re.search(r'href="([^"]*practice\?[^"]*)"', r.text).group(1))
        r = client.get(nxt)
    assert "۵ / ۱۰" in r.text  # right answers, in Pashto digits
    assert right == 5


def test_teacher_records_a_card_and_pupils_hear_it(client, db, teachers, decks):
    v = decks["numbers"]
    a, _ = teachers
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    page = client.get("/subjects/starter/teacher")
    assert page.status_code == 200 and "Numbers 1 to 100" in page.text
    r = client.post(
        f"/subjects/starter/teacher/deck/{v.id}/audio/7",
        files={"audio": ("seven.webm", WEBM, "audio/webm")},
    )
    assert r.status_code == 303 and "error" not in r.headers["location"]
    clip = db.scalars(select(StarterClip)).one()
    assert (clip.deck, clip.card_key) == ("numbers", "7")
    assert client.get(f"/subjects/starter/audio/{clip.file}").content == WEBM
    assert "1 of 100" in client.get(f"/subjects/starter/teacher/deck/{v.id}/audio").text
    # A pupil's card shows a speaker, and "listen" items join practice.
    sign_in(client, db)
    r = client.get(f"/subjects/starter/deck/{v.id}")
    assert f'data-say="/subjects/starter/audio/{clip.file}"' in r.text


def test_a_file_that_is_not_sound_is_refused(teacher_client, db, decks):
    v = decks["numbers"]
    r = teacher_client.post(
        f"/subjects/starter/teacher/deck/{v.id}/audio/7",
        files={"audio": ("seven.webm", b"<html>hi</html>", "audio/webm")},
    )
    assert "error=" in r.headers["location"]
    assert db.scalars(select(StarterClip)).first() is None


def test_audio_is_not_served_to_strangers(client, db, teacher_client, decks):
    v = decks["numbers"]
    teacher_client.post(
        f"/subjects/starter/teacher/deck/{v.id}/audio/7",
        files={"audio": ("seven.webm", WEBM, "audio/webm")},
    )
    clip = db.scalars(select(StarterClip)).one()
    teacher_client.post("/teacher/signout")
    teacher_client.cookies.clear()
    assert client.get(f"/subjects/starter/audio/{clip.file}").status_code == 404


def test_a_recording_goes_out_of_date_when_the_card_changes(teacher_client, db, teachers, decks):
    a, b = teachers
    v = decks["colours"]
    teacher_client.post(
        f"/subjects/starter/teacher/deck/{v.id}/audio/red",
        files={"audio": ("red.webm", WEBM, "audio/webm")},
    )
    new = wf.new_version(db, v.item, wf.Actor.of(a), body=v.body.replace("سور |", "سره |"))
    db.commit()
    page = teacher_client.get(f"/subjects/starter/teacher/deck/{new.id}/audio")
    assert "The card changed since this was recorded." in page.text
    assert "red" not in audio.current(db, store.deck_of(new))
    assert "red" in audio.current(db, store.deck_of(v))


def test_teacher_page_lists_problems_and_review_state(teacher_client, db, teachers):
    a, _ = teachers
    wf.create_item(
        db,
        wf.Actor.of(a),
        kind="exercise",
        title="رنګونه",
        body="سور | red | red",
        data={"starter": "colours", "title_en": "Our colours"},
        subject="starter",
    )
    db.commit()
    page = teacher_client.get("/subjects/starter/teacher")
    assert "Our colours" in page.text and "#rrggbb" in page.text and "not yet" in page.text


def test_starter_is_a_subject_with_its_own_home(client, pupil):
    from mashal.subjects import registry  # noqa: PLC0415

    spec = registry.subjects()["starter"]
    assert spec.url == "/subjects/starter/home"
    assert 'href="/subjects/starter/home"' in client.get("/pupil").text


def test_loading_twice_makes_no_new_drafts(db, decks):
    assert load_drafts(db) == []


def test_another_subject_with_a_starter_tag_is_ignored(db, teachers, decks):
    a, _ = teachers
    wf.create_item(
        db,
        wf.Actor.of(a),
        kind="exercise",
        title="x",
        body="سور | red | #ff0000",
        data={"starter": "colours"},
        subject="pashto",
    )
    db.commit()
    assert {store.deck_type_of(v) for v in store.latest_versions(db, a.school_id)} == set(
        store.DECK_TYPES
    )
    assert len(store.latest_versions(db, a.school_id)) == len(decks)


def test_teachers_find_the_starter_page_from_their_home(teacher_client):
    assert 'href="/subjects/starter/teacher"' in teacher_client.get("/teacher").text
