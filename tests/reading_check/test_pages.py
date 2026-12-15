"""The reading check end to end: pages, saving, per-pupil and per-class results."""

from datetime import UTC, datetime, timedelta

from mashal.reading_check import results, roster
from mashal.reading_check.models import ReadingCheckResult
from mashal.reading_check.scoring import score_check, split_words


def _passage(db, grade=5):
    return roster.list_passages(db, grade)[0]


def _save(client, pupil_id, passage_id, last_word, errors="", seconds=60):
    return client.post(
        "/reading-check/results",
        data={
            "pupil_id": pupil_id,
            "passage_id": passage_id,
            "last_word": last_word,
            "seconds": seconds,
            "errors": errors,
            "teacher": "T1",
        },
        follow_redirects=False,
    )


def test_home_lists_classes(client, seeded):
    r = client.get("/reading-check/")
    assert r.status_code == 200
    assert "Grade 5 A" in r.text and "Grade 6 A" in r.text


def test_run_page_shows_every_word_as_a_tap_target(client, seeded):
    p = _passage(seeded)
    r = client.get(f"/reading-check/run?pupil_id=1&passage_id={p.id}")
    assert r.status_code == 200
    words = split_words(p.body)
    assert r.text.count('class="word"') == len(words)
    assert f'data-pos="{len(words)}"' in r.text
    assert 'dir="rtl"' in r.text


def test_run_page_unknown_pupil_or_passage(client, seeded):
    assert client.get("/reading-check/run?pupil_id=99&passage_id=1").status_code == 404
    assert client.get("/reading-check/run?pupil_id=1&passage_id=99").status_code == 404


def test_save_scores_on_the_server_and_stores_rules_version(client, seeded):
    p = _passage(seeded)
    r = _save(client, 1, p.id, last_word=20, errors="2, 5,5,25", seconds=50)
    assert r.status_code == 303
    rid = int(r.headers["location"].rsplit("/", 1)[1])
    row = seeded.get(ReadingCheckResult, rid)
    expected = score_check(len(split_words(p.body)), 20, [2, 5, 25], 50)
    assert row.wcpm == expected.wcpm == 22  # 18 * 60 / 50 = 21.6
    assert row.errors == 2
    assert row.error_positions == [2, 5]
    assert row.ignored_marks == [25]
    assert row.band == expected.band == "instructional"  # 18/20 = 90%
    assert row.rules_version == "orf-1"
    assert row.class_id == 1
    assert row.teacher == "T1"

    page = client.get(r.headers["location"])
    assert page.status_code == 200
    assert "22" in page.text and "Instructional" in page.text


def test_save_rejects_bad_input_and_stores_nothing(client, seeded):
    p = _passage(seeded)
    n = len(split_words(p.body))
    assert _save(client, 1, p.id, last_word=n + 1).status_code == 422
    assert _save(client, 1, p.id, last_word=5, seconds=61).status_code == 422
    assert _save(client, 1, p.id, last_word=5, seconds=0).status_code == 422
    assert _save(client, 1, p.id, last_word=5, errors="1,x").status_code == 422
    assert _save(client, 1, p.id, last_word=5, errors="0").status_code == 422
    assert _save(client, 99, p.id, last_word=5).status_code == 404
    assert seeded.query(ReadingCheckResult).count() == 0


def test_client_cannot_send_its_own_score(client, seeded):
    """Only the inputs are accepted; a posted wcpm or band is ignored."""
    p = _passage(seeded)
    r = client.post(
        "/reading-check/results",
        data={
            "pupil_id": 1,
            "passage_id": p.id,
            "last_word": 10,
            "seconds": 60,
            "wcpm": 999,
            "band": "independent",
            "errors": "1,2,3",
        },
        follow_redirects=False,
    )
    row = seeded.get(ReadingCheckResult, int(r.headers["location"].rsplit("/", 1)[1]))
    assert row.wcpm == 7
    assert row.band == "frustration"


def test_api_score_preview_matches_rules(client):
    r = client.post(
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
    bad = client.post(
        "/reading-check/api/score", json={"words_in_passage": 5, "last_word_reached": 6}
    )
    assert bad.status_code == 422


def _add(db, pupil_id, wcpm_words, days_ago, errors=()):
    pupil = roster.get_pupil(db, pupil_id)
    passage = _passage(db, 5)
    n = len(split_words(passage.body))
    score = score_check(n, wcpm_words, list(errors), 60)
    when = datetime.now(UTC) - timedelta(days=days_ago)
    return results.save(db, pupil=pupil, passage=passage, score=score, checked_at=when)


def test_pupil_history_is_oldest_first_and_page_shows_progress(client, seeded):
    _add(seeded, 1, 25, days_ago=1)
    _add(seeded, 1, 12, days_ago=30)
    _add(seeded, 1, 20, days_ago=10)
    hist = client.get("/reading-check/api/pupils/1/results").json()
    assert [h["wcpm"] for h in hist] == [12, 20, 25]
    page = client.get("/reading-check/pupils/1")
    assert page.status_code == 200
    assert "<svg" in page.text and "<polyline" in page.text
    assert page.text.count("<circle") == 3


def test_pupil_page_without_checks(client, seeded):
    page = client.get("/reading-check/pupils/2")
    assert page.status_code == 200
    assert "No checks yet" in page.text and "<svg" not in page.text


def test_class_summary_uses_latest_check(client, seeded):
    _add(seeded, 1, 10, days_ago=20, errors=[1, 2, 3])  # first: 7 wcpm, frustration
    _add(seeded, 1, 20, days_ago=2)  # latest: 20, independent
    _add(seeded, 2, 20, days_ago=5, errors=[1, 2])  # 18, instructional (90%)
    # pupil 3: no checks
    s = client.get("/reading-check/api/classes/1/summary").json()
    by_name = {p["name"]: p for p in s["pupils"]}
    assert by_name["Pupil 01"]["first_wcpm"] == 7
    assert by_name["Pupil 01"]["latest_wcpm"] == 20
    assert by_name["Pupil 01"]["change"] == 13
    assert by_name["Pupil 01"]["latest_band"] == "independent"
    assert by_name["Pupil 02"]["latest_band"] == "instructional"
    assert by_name["Pupil 03"]["checks"] == 0
    assert s["band_counts"] == {
        "independent": 1,
        "instructional": 1,
        "frustration": 0,
        "not_scored": 0,
    }
    assert s["checked"] == 2
    assert s["median_wcpm"] == 19.0
    assert s["median_wcpm_by_sex"] == {"boy": 18.0, "girl": 20.0}

    page = client.get("/reading-check/classes/1")
    assert page.status_code == 200
    assert "+13" in page.text and "Pupil 03" in page.text


def test_class_page_404(client, seeded):
    assert client.get("/reading-check/classes/99").status_code == 404


def test_median():
    assert results.median([]) is None
    assert results.median([5]) == 5.0
    assert results.median([9, 1, 5]) == 5.0
    assert results.median([1, 2, 3, 10]) == 2.5
