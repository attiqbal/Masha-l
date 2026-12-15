"""The reading check end to end: sign-in, pages, saving, per-pupil and per-class results."""

from datetime import UTC, datetime, timedelta

from mashal.core import admin
from mashal.core import content as wf
from mashal.reading_check import results
from mashal.reading_check.models import ReadingCheckResult
from mashal.reading_check.scoring import score_check, split_words


def _save(client, pupil_id, passage_id, last_word, errors="", seconds=60):
    return client.post(
        "/reading-check/results",
        data={
            "pupil_id": pupil_id,
            "passage_id": passage_id,
            "last_word": last_word,
            "seconds": seconds,
            "errors": errors,
        },
    )


def _rid(r):
    return int(r.headers["location"].rsplit("/", 1)[1])


# --- sign-in and school boundaries --------------------------------------------------------


def test_every_page_needs_a_teacher(client, demo, pupils5, passage):
    for url in (
        "/reading-check/",
        "/reading-check/classes/1",
        f"/reading-check/pupils/{pupils5[0].id}",
        f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={passage.id}",
        "/reading-check/api/classes/1/summary",
    ):
        r = client.get(url)
        assert r.status_code == 303, url
        assert r.headers["location"] == "/teacher/signin"
    r = _save(client, pupils5[0].id, passage.id, 5)
    assert r.headers["location"] == "/teacher/signin"


def test_other_schools_are_invisible(signed_in, db, demo, teachers, publish):
    other = admin.add_school(db, "Other School", "Khyber")
    ot = admin.add_teacher(db, other, "Other Teacher", "1234")
    oc = admin.add_class(db, other, "Grade 5", 5, [ot])
    op = admin.add_pupil(db, oc, "بل ماشوم", "girl")
    db.commit()
    other_passage = publish(ot, admin.add_teacher(db, other, "Other B", "1234"), title="بل")
    assert "Other School" not in signed_in.get("/reading-check/").text
    assert signed_in.get(f"/reading-check/classes/{oc.id}").status_code == 404
    assert signed_in.get(f"/reading-check/pupils/{op.id}").status_code == 404
    assert _save(signed_in, op.id, other_passage.id, 3).status_code == 404


# --- running and saving -------------------------------------------------------------------


def test_home_lists_own_classes(signed_in, grade5):
    r = signed_in.get("/reading-check/")
    assert r.status_code == 200
    assert f"/reading-check/classes/{grade5.id}" in r.text


def test_run_page_shows_every_word_as_a_tap_target(signed_in, pupils5, passage):
    r = signed_in.get(f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={passage.id}")
    assert r.status_code == 200
    words = split_words(passage.body)
    assert len(words) == 28
    assert r.text.count('class="word"') == len(words)
    assert f'data-pos="{len(words)}"' in r.text
    assert 'dir="rtl"' in r.text


def test_only_published_passages_can_be_used(signed_in, db, teachers, pupils5, publish):
    a, _ = teachers
    draft = wf.create_item(
        db, wf.Actor.of(a), kind="passage", title="مسوده", body="یو دوه", grade=5
    )
    story = publish(a, teachers[1], title="کیسه")
    story.item.kind = "story"
    db.commit()
    for v in (draft, story):
        url = f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={v.id}"
        assert signed_in.get(url).status_code == 404
        assert _save(signed_in, pupils5[0].id, v.id, 1).status_code == 404


def test_save_scores_on_the_server(signed_in, db, teachers, pupils5, passage):
    r = _save(signed_in, pupils5[0].id, passage.id, last_word=20, errors="2, 5,5,25", seconds=50)
    assert r.status_code == 303
    row = db.get(ReadingCheckResult, _rid(r))
    expected = score_check(28, 20, [2, 5, 25], 50)
    assert row.wcpm == expected.wcpm == 22  # 18 * 60 / 50 = 21.6
    assert row.errors == 2
    assert row.error_positions == [2, 5]
    assert row.ignored_marks == [25]
    assert row.band == expected.band == "instructional"  # 18/20 = 90%
    assert row.rules_version == "orf-1"
    assert row.class_id == pupils5[0].class_id
    assert row.passage_version_id == passage.id
    assert row.teacher_id == teachers[0].id  # from the sign-in, not the form

    page = signed_in.get(r.headers["location"])
    assert page.status_code == 200
    assert "Instructional" in page.text and "Teacher A" in page.text


def test_result_keeps_the_version_that_was_read(signed_in, db, teachers, pupils5, passage):
    rid = _rid(_save(signed_in, pupils5[0].id, passage.id, 4, errors="1"))
    a, b = teachers
    v2 = wf.new_version(db, passage.item, wf.Actor.of(a), title="نوی", body="بل متن دلته دی")
    wf.submit_for_review(db, v2, wf.Actor.of(a))
    wf.review(db, v2, wf.Actor.of(b), approve=True)
    wf.publish(db, v2, wf.Actor.of(b))
    db.commit()
    assert passage.status == "retired"
    page = signed_in.get(f"/reading-check/results/{rid}")
    assert page.status_code == 200
    assert "ښوونځي" in page.text  # words of version 1, as read
    assert "version 1" in page.text


def test_save_rejects_bad_input_and_stores_nothing(signed_in, db, pupils5, passage):
    p = pupils5[0].id
    assert _save(signed_in, p, passage.id, last_word=29).status_code == 422
    assert _save(signed_in, p, passage.id, last_word=5, seconds=61).status_code == 422
    assert _save(signed_in, p, passage.id, last_word=5, seconds=0).status_code == 422
    assert _save(signed_in, p, passage.id, last_word=5, errors="1,x").status_code == 422
    assert _save(signed_in, p, passage.id, last_word=5, errors="0").status_code == 422
    assert _save(signed_in, 9999, passage.id, last_word=5).status_code == 404
    assert db.query(ReadingCheckResult).count() == 0


def test_client_cannot_send_its_own_score(signed_in, db, pupils5, passage):
    """Only the inputs are accepted; a posted wcpm, band or teacher is ignored."""
    r = signed_in.post(
        "/reading-check/results",
        data={
            "pupil_id": pupils5[0].id,
            "passage_id": passage.id,
            "last_word": 10,
            "seconds": 60,
            "wcpm": 999,
            "band": "independent",
            "teacher_id": 999,
            "errors": "1,2,3",
        },
    )
    row = db.get(ReadingCheckResult, _rid(r))
    assert row.wcpm == 7
    assert row.band == "frustration"


def test_api_score_preview_matches_rules(signed_in):
    r = signed_in.post(
        "/reading-check/api/score",
        json={
            "words_in_passage": 40,
            "last_word_reached": 40,
            "error_positions": [5, 6],
            "seconds": 45,
        },
    )
    assert r.status_code == 200
    assert r.json() == score_check(40, 40, [5, 6], 45).as_dict()
    bad = signed_in.post(
        "/reading-check/api/score", json={"words_in_passage": 5, "last_word_reached": 6}
    )
    assert bad.status_code == 422


# --- results over time ----------------------------------------------------------------------


def _add(db, teacher, pupil, passage, words_read, days_ago, errors=()):
    score = score_check(28, words_read, list(errors), 60)
    when = datetime.now(UTC) - timedelta(days=days_ago)
    return results.save(
        db, pupil=pupil, passage=passage, teacher=teacher, score=score, checked_at=when
    )


def test_pupil_history_is_oldest_first_and_page_shows_progress(
    signed_in, db, teachers, pupils5, passage
):
    p = pupils5[0]
    _add(db, teachers[0], p, passage, 25, days_ago=1)
    _add(db, teachers[0], p, passage, 12, days_ago=30)
    _add(db, teachers[0], p, passage, 20, days_ago=10)
    hist = signed_in.get(f"/reading-check/api/pupils/{p.id}/results").json()
    assert [h["wcpm"] for h in hist] == [12, 20, 25]
    page = signed_in.get(f"/reading-check/pupils/{p.id}")
    assert page.status_code == 200
    assert "<svg" in page.text and "<polyline" in page.text
    assert page.text.count("<circle") == 3


def test_pupil_page_without_checks_offers_passages(signed_in, pupils5, passage):
    page = signed_in.get(f"/reading-check/pupils/{pupils5[1].id}")
    assert page.status_code == 200
    assert "No checks yet" in page.text and "<svg" not in page.text
    assert f'<option value="{passage.id}">' in page.text


def test_class_summary_uses_latest_check(signed_in, db, teachers, grade5, pupils5, passage):
    t = teachers[0]
    girl = next(p for p in pupils5 if p.sex == "girl")
    boy = next(p for p in pupils5 if p.sex == "boy")
    _add(db, t, girl, passage, 10, days_ago=20, errors=[1, 2, 3])  # first: 7 wcpm, frustration
    _add(db, t, girl, passage, 20, days_ago=2)  # latest: 20, independent
    _add(db, t, boy, passage, 20, days_ago=5, errors=[1, 2])  # 18, instructional (90%)
    s = signed_in.get(f"/reading-check/api/classes/{grade5.id}/summary").json()
    by_id = {p["pupil_id"]: p for p in s["pupils"]}
    assert by_id[girl.id]["first_wcpm"] == 7
    assert by_id[girl.id]["latest_wcpm"] == 20
    assert by_id[girl.id]["change"] == 13
    assert by_id[girl.id]["latest_band"] == "independent"
    assert by_id[boy.id]["latest_band"] == "instructional"
    assert sum(1 for p in s["pupils"] if p["checks"] == 0) == len(pupils5) - 2
    assert s["band_counts"] == {
        "independent": 1,
        "instructional": 1,
        "frustration": 0,
        "not_scored": 0,
    }
    assert s["checked"] == 2
    assert s["median_wcpm"] == 19.0
    assert s["median_wcpm_by_sex"] == {"boy": 18.0, "girl": 20.0}

    page = signed_in.get(f"/reading-check/classes/{grade5.id}")
    assert page.status_code == 200
    assert "+13" in page.text


def test_unrecorded_sex_is_left_out_of_split_medians(signed_in, db, teachers, grade5, passage):
    p = admin.add_pupil(db, grade5, "نامعلوم", "unrecorded")
    db.commit()
    _add(db, teachers[0], p, passage, 15, days_ago=1)
    s = results.class_summary(db, grade5)
    assert s.median_wcpm == 15.0
    assert s.median_wcpm_by_sex == {}


def test_class_page_404(signed_in):
    assert signed_in.get("/reading-check/classes/999").status_code == 404


def test_median():
    assert results.median([]) is None
    assert results.median([5]) == 5.0
    assert results.median([9, 1, 5]) == 5.0
    assert results.median([1, 2, 3, 10]) == 2.5
