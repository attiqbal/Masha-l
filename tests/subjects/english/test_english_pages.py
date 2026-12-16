"""English pupil pages, word practice and listening recordings, through the real workflow."""

import io

import pytest
from sqlalchemy import select

from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.subjects import packs as framework_packs

MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 64


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


def _publish(db, v):
    a, b = _one(db, Teacher, name="Teacher A"), _one(db, Teacher, name="Teacher B")
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(b), approve=True)
    wf.publish(db, v, wf.Actor.of(b))


@pytest.fixture
def english(db, demo):
    """Every bundled pack as a draft; Grade 5 published, Grade 6 left as drafts."""
    out = {}
    for v in framework_packs.load(db, "english").drafts:
        if v.item.grade == 5:
            _publish(db, v)
        out[v.data["source"].removeprefix("english/").removesuffix(".json")] = v.id
    db.commit()
    return out


def _pupil(client, db, class_name="Grade 5"):
    head = _one(db, Teacher, name="Head Teacher")
    cls = _one(db, SchoolClass, name=class_name)
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post("/teacher/device/open", data={"class_id": cls.id})
    pupil = db.scalars(select(Pupil).filter_by(class_id=cls.id)).first()
    client.post("/signin", data={"pupil_id": pupil.id})
    return pupil


def _teacher(client, db, name="Teacher A"):
    t = _one(db, Teacher, name=name)
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    return t


def test_pupils_must_sign_in(client):
    r = client.get("/subjects/english/home")
    assert r.status_code in (302, 303, 307)


def test_home_lists_only_published_lessons_left_to_right(client, db, english):
    _pupil(client, db)
    r = client.get("/subjects/english/home?grade=5")
    assert r.status_code == 200
    assert 'dir="ltr"' in r.text and 'lang="en"' in r.text
    assert "Gul and the Hen" in r.text and "Phonics 2" in r.text
    assert f"/subjects/english/read/{english['g5-reader-gul-and-the-hen']}" in r.text
    assert f"/subjects/english/quiz/{english['g5-quiz-grammar']}" in r.text
    assert f"/subjects/english/study/{english['g5-phonics-2-digraphs']}" in r.text
    r6 = client.get("/subjects/english/home?grade=6")
    assert "The Old Well" not in r6.text  # still a draft
    assert "No English lessons yet" in r6.text


def test_reader_shows_glosses_and_marks_questions_without_saving(client, db, english):
    _pupil(client, db)
    vid = english["g5-reader-gul-and-the-hen"]
    r = client.get(f"/subjects/english/read/{vid}")
    assert r.status_code == 200
    assert 'class="reader en-reader"' in r.text and "/static/library/reader.js" in r.text
    assert '<dd lang="ps" dir="rtl">چرګه</dd>' in r.text
    r = client.post(
        f"/subjects/english/read/{vid}", data={"q0": "1", "q1": "0", "q2": "2", "q3": "gul"}
    )
    assert "3 / 4" in r.text and "english-check-1" in r.text and "not saved" in r.text


def test_study_pages_show_sounds_words_and_rules_with_glosses(client, db, english):
    _pupil(client, db)
    r = client.get(f"/subjects/english/study/{english['g5-phonics-2-digraphs']}")
    assert '<th scope="row" class="sound">sh</th>' in r.text and "ship, shop, fish" in r.text
    r = client.get(f"/subjects/english/study/{english['g5-vocab-family']}")
    assert "<strong>mother</strong>" in r.text and ">مور</span>" in r.text
    r = client.get(f"/subjects/english/study/{english['g5-grammar-articles']}")
    assert "Use an before a vowel sound" in r.text and 'name="q3"' in r.text
    r = client.post(
        f"/subjects/english/study/{english['g5-grammar-articles']}", data={"q0": "1", "q3": "an"}
    )
    assert "2 / 4" in r.text


def test_unit_quiz_uses_the_framework_quiz_page(client, db, english):
    _pupil(client, db)
    r = client.get(f"/subjects/english/quiz/{english['g5-quiz-grammar']}")
    assert r.status_code == 200 and "one goat, two ___" in r.text


def test_drafts_and_wrong_strands_are_not_found(client, db, english):
    _pupil(client, db)
    assert client.get(f"/subjects/english/read/{english['g6-reader-old-well']}").status_code == 404
    assert client.get(f"/subjects/english/read/{english['g5-vocab-family']}").status_code == 404
    assert client.get(f"/subjects/english/listen/{english['g5-reader-rain']}").status_code == 404


def test_word_practice_is_repeatable_and_marked_by_fixed_rules(client, db, english):
    _pupil(client, db)
    a = client.get("/subjects/english/words?grade=5&round=3").text
    assert a == client.get("/subjects/english/words?grade=5&round=3").text
    assert 'name="q7"' in a and 'name="q8"' not in a
    r = client.post("/subjects/english/words", data={"grade": "5", "round": "3"})
    assert "0 / 8" in r.text and "english-words-1" in r.text


def test_listening_without_audio_asks_the_teacher_to_read(client, db, english):
    _pupil(client, db)
    r = client.get(f"/subjects/english/listen/{english['g5-listening-classroom']}")
    assert "Your teacher will read this" in r.text and "<audio" not in r.text
    assert "Open your books at page ten" not in r.text  # the script is not shown before answering


def test_teacher_audio_goes_through_review_before_pupils_hear_it(client, db, english):
    vid = english["g5-listening-classroom"]  # published
    _teacher(client, db, "Teacher A")
    page = client.get("/subjects/english/teacher")
    assert page.status_code == 200 and "Classroom instructions".lower() in page.text.lower()
    r = client.post(
        f"/subjects/english/teacher/audio/{vid}",
        files={"audio": ("script.mp3", io.BytesIO(MP3), "audio/mpeg")},
    )
    assert r.status_code == 303
    new_id = int(r.headers["location"].rsplit("/", 1)[1])
    assert new_id != vid
    db.expire_all()
    from mashal.core.content_models import ContentVersion

    new = db.get(ContentVersion, new_id)
    assert new.status == "draft" and new.data["audio"]["recorded_by"] == "Teacher A"
    # Pupils still get the published version, with no audio, until another teacher approves.
    _pupil(client, db)
    assert "<audio" not in client.get(f"/subjects/english/listen/{vid}").text
    _publish(db, new)
    db.commit()
    _pupil(client, db)
    r = client.get(f"/subjects/english/listen/{new_id}")
    assert "<audio" in r.text
    src = r.text.split('<audio controls preload="none" src="', 1)[1].split('"', 1)[0]
    assert client.get(src).content == MP3


def test_a_file_that_is_not_sound_is_refused(client, db, english):
    _teacher(client, db)
    vid = english["g6-listening-weather"]
    r = client.post(
        f"/subjects/english/teacher/audio/{vid}",
        files={"audio": ("x.mp3", io.BytesIO(b"<html>"), "audio/mpeg")},
    )
    assert r.status_code == 303 and "msg=" in r.headers["location"]


def test_audio_needs_a_signed_in_pupil_or_teacher(client):
    assert client.get("/subjects/english/audio/" + "a" * 32 + ".mp3").status_code == 403
