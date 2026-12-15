import pytest
from sqlalchemy import select

from mashal.core.consent import record_consent
from mashal.core.models import Pupil, Teacher
from mashal.library.models import ElderStory

OGG = b"OggS" + b"\0" * 100


def _one(db, model, **by):
    return db.scalars(select(model).filter_by(**by)).one()


@pytest.fixture
def head(client, db, demo):
    t = _one(db, Teacher, name="Head Teacher")
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    return t


def _add(client, **over):
    form = {
        "title": "د زوړ پل کیسه",
        "title_en": "The old bridge",
        "village": "Demo village",
        "speaker_name": "Elder A",
        "consent_method": "paper_form",
        **over,
    }
    files = {"audio": (over.pop("filename", "story.ogg"), OGG, "audio/ogg")}
    form.pop("filename", None)
    return client.post("/library/teacher/elders/new", data=form, files=files)


def _media(settings):
    return settings.data_dir / "media" / "elder_stories"


def test_add_keeps_recording_on_hub_for_teachers_only(client, db, head, settings):
    r = _add(client)
    assert r.status_code == 303 and "/library/teacher/elders/" in r.headers["location"]
    story = db.scalars(select(ElderStory)).one()
    assert story.status == "kept" and story.audio_type == "audio/ogg"
    assert (_media(settings) / story.audio_file).read_bytes() == OGG
    assert client.get(f"/library/teacher/elders/{story.id}/audio").content == OGG
    page = client.get(f"/library/teacher/elders/{story.id}")
    assert "Teachers only" in page.text and "Paper form" in page.text


def test_consent_is_required(client, db, head):
    r = _add(client, consent_method="")
    assert "consent" in r.headers["location"]
    r = _add(client, consent_method="verbal_witnessed", consent_witness="")
    assert "witness" in r.headers["location"]
    r = _add(client, filename="story.exe")
    assert "sound%20file" in r.headers["location"]
    assert db.scalars(select(ElderStory)).first() is None


def test_pupil_recorder_needs_guardian_consent(client, db, head):
    pupil = _one(db, Pupil, display_name="ملالۍ")
    r = _add(client, recorded_by_pupil_id=str(pupil.id))
    assert "guardian" in r.headers["location"]
    assert pupil.display_name not in client.get("/library/teacher/elders/new").text
    record_consent(
        db,
        pupil_id=pupil.id,
        kind="elder_story_recording",
        granted=True,
        method="paper_form",
        teacher=head,
    )
    db.commit()
    assert pupil.display_name in client.get("/library/teacher/elders/new").text
    assert _add(client, recorded_by_pupil_id=str(pupil.id)).status_code == 303


def test_pupils_hear_only_shared_stories(client, db, head, signin):
    _add(client)
    story = db.scalars(select(ElderStory)).one()
    signin("ملالۍ")
    assert "The old bridge" not in client.get("/library/").text
    assert client.get(f"/library/elders/{story.id}").status_code == 404
    assert client.get(f"/library/elders/{story.id}/audio").status_code == 404

    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    client.post(f"/library/teacher/elders/{story.id}/share", data={"share": 1})
    signin("ملالۍ")
    assert "The old bridge" in client.get("/library/").text
    page = client.get(f"/library/elders/{story.id}")
    assert page.status_code == 200 and "Elder A" not in page.text  # name not shown by default
    audio = client.get(f"/library/elders/{story.id}/audio")
    assert audio.content == OGG and audio.headers["cache-control"] == "private, no-store"


def test_publication_needs_speaker_and_council(client, db, head):
    _add(client)
    story = db.scalars(select(ElderStory)).one()
    url = f"/library/teacher/elders/{story.id}/publish"
    assert (
        "speaker" in client.post(url, data={"council_agreed_on": "2027-10-01"}).headers["location"]
    )
    assert "council" in client.post(url, data={"speaker_agreed": "true"}).headers["location"]
    client.post(url, data={"speaker_agreed": "true", "council_agreed_on": "2027-10-01"})
    db.refresh(story)
    assert story.status == "publish_agreed" and story.council_agreed_on == "2027-10-01"


def test_withdraw_deletes_recording_and_speaker_details(client, db, head, settings):
    _add(client, consent_method="verbal_witnessed", consent_witness="Teacher B")
    story = db.scalars(select(ElderStory)).one()
    path = _media(settings) / story.audio_file
    url = f"/library/teacher/elders/{story.id}/withdraw"
    assert "confirm" in client.post(url, data={}).headers["location"]
    assert path.exists()
    client.post(url, data={"confirm": "true", "note": "speaker's son asked"})
    db.refresh(story)
    assert not path.exists()
    assert story.status == "withdrawn" and story.audio_file == ""
    assert story.speaker_name == "" and story.consent_witness == "" and story.village == ""
    assert client.get(f"/library/teacher/elders/{story.id}/audio").status_code == 404
    page = client.get(f"/library/teacher/elders/{story.id}").text
    assert "withdrawn" in page and "added" in page  # history stays as proof


def test_other_schools_cannot_see_stories(client, db, head):
    from mashal.core import admin

    _add(client)
    story = db.scalars(select(ElderStory)).one()
    other = admin.add_school(db, "Other School", "Khyber")
    t = admin.add_teacher(db, other, "Other Teacher", "1234")
    db.commit()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})
    assert client.get(f"/library/teacher/elders/{story.id}").status_code == 404
    assert client.get(f"/library/teacher/elders/{story.id}/audio").status_code == 404


def test_withdrawal_survives_a_restore_from_an_older_backup(client, db, head, settings):
    import json

    from mashal.ops import retention
    from mashal.ops.config import paths_from_settings

    _add(client)
    story = db.scalars(select(ElderStory)).one()
    file = _media(settings) / story.audio_file
    client.post(f"/library/teacher/elders/{story.id}/withdraw", data={"confirm": "true"})
    p = paths_from_settings(settings)
    lines = [json.loads(x) for x in p.ledger.read_text().splitlines()]
    assert {"file": f"media/elder_stories/{file.name}"}.items() <= lines[0].items()
    assert lines[1]["table"] == "library_elder_story" and lines[1]["id"] == story.id
    # Pretend an older backup was restored: the file is back.
    file.write_bytes(OGG)
    assert retention.replay(p) >= 1
    assert not file.exists()
