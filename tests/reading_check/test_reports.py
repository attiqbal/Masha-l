"""Term reports, CSV exports, evaluation rounds and setup."""

import csv
import io
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from mashal.core import admin
from mashal.core.models import Teacher
from mashal.reading_check import reports, results
from mashal.reading_check.models import EvaluationRound, ReadingCheckResult, ReadingTerm
from mashal.reading_check.scoring import score_check


def _at(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, 9, 0, tzinfo=UTC)


def _add(db, teacher, pupil, passage, words, on, errors=(), round_id=None):
    s = score_check(28, words, list(errors), 60)
    return results.save(
        db,
        pupil=pupil,
        passage=passage,
        teacher=teacher,
        score=s,
        checked_at=_at(on),
        round_id=round_id,
    )


def _rows(text):
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))


@pytest.fixture
def term(db, demo, teachers):
    t = ReadingTerm(
        school_id=teachers[0].school_id,
        name="Autumn 2027",
        starts_on=date(2027, 9, 1),
        ends_on=date(2027, 12, 15),
    )
    db.add(t)
    db.commit()
    return t


@pytest.fixture
def head(db, demo):
    return db.scalars(select(Teacher).where(Teacher.role == "head")).one()


# --- term reports -------------------------------------------------------------------------


def test_class_term_uses_only_checks_inside_the_term(db, teachers, grade5, pupils5, passage, term):
    t, p = teachers[0], pupils5[0]
    _add(db, t, p, passage, 5, date(2027, 8, 31))  # before the term: ignored
    _add(db, t, p, passage, 10, date(2027, 9, 1))  # first day counts
    _add(db, t, p, passage, 16, date(2027, 12, 15))  # last day counts
    _add(db, t, p, passage, 28, date(2027, 12, 16))  # after: ignored
    ct = reports.class_term(db, grade5, term)
    row = next(r for r in ct.rows if r.pupil.id == p.id)
    assert row.checks == 2
    assert (row.first.wcpm, row.latest.wcpm, row.change) == (10, 16, 6)
    assert ct.stats.checked == 1 and ct.stats.pupils == len(pupils5)


def test_change_needs_two_checks(db, teachers, grade5, pupils5, passage, term):
    _add(db, teachers[0], pupils5[0], passage, 12, date(2027, 10, 1))
    ct = reports.class_term(db, grade5, term)
    assert ct.stats.with_change == 0 and ct.stats.median_change is None
    assert ct.stats.median_first == ct.stats.median_latest == 12.0


def test_group_stats_split_by_sex(db, teachers, grade5, pupils5, passage, term):
    girls = [p for p in pupils5 if p.sex == "girl"]
    boys = [p for p in pupils5 if p.sex == "boy"]
    for i, g in enumerate(girls):
        _add(db, teachers[0], g, passage, 10 + i, date(2027, 9, 10))
    _add(db, teachers[0], boys[0], passage, 20, date(2027, 9, 10), errors=[1, 2, 3])
    ct = reports.class_term(db, grade5, term)
    assert ct.by_sex["girl"].checked == len(girls)
    assert ct.by_sex["boy"].checked == 1
    assert ct.by_sex["boy"].band_counts["frustration"] == 1  # 17/20 = 85%
    assert ct.stats.checked == len(girls) + 1


def test_reports_page_and_print(signed_in, db, teachers, grade5, pupils5, passage, term):
    _add(db, teachers[0], pupils5[0], passage, 12, date(2027, 9, 10))
    _add(db, teachers[0], pupils5[0], passage, 20, date(2027, 11, 10))
    r = signed_in.get(f"/reading-check/reports?term_id={term.id}")
    assert r.status_code == 200
    assert "Autumn 2027" in r.text and "window.print()" in r.text and "@media print" in r.text
    assert "+8" in r.text
    c = signed_in.get(f"/reading-check/reports/classes/{grade5.id}?term_id={term.id}")
    assert c.status_code == 200 and pupils5[0].display_name in c.text


def test_reports_page_without_terms(signed_in):
    r = signed_in.get("/reading-check/reports")
    assert r.status_code == 200 and "No terms yet" in r.text


def test_school_csv_has_names(signed_in, db, teachers, pupils5, passage, term):
    _add(db, teachers[0], pupils5[0], passage, 12, date(2027, 9, 10))
    r = signed_in.get(f"/reading-check/reports/school.csv?term_id={term.id}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    assert r.text.startswith("﻿")
    rows = _rows(r.text)
    me = next(x for x in rows if x["pupil"] == pupils5[0].display_name)
    assert me["latest_wcpm"] == "12" and me["checks_in_term"] == "1"
    assert me["rules_version"] == "orf-1"


def test_district_csv_has_no_names_and_suppresses_small_groups(
    signed_in, db, teachers, grade5, pupils5, passage, term
):
    for i, p in enumerate(pupils5):  # 6 pupils: 4 girls, 2 boys
        _add(db, teachers[0], p, passage, 10 + i, date(2027, 9, 10))
    r = signed_in.get(f"/reading-check/reports/district.csv?term_id={term.id}")
    text = r.text
    for p in pupils5:
        assert p.display_name not in text
    assert "pupil" not in _rows(text)[0]
    rows = [x for x in _rows(text) if x["class"] == grade5.name]
    by_group = {x["group"]: x for x in rows}
    assert by_group["all"]["checked"] == "6"
    assert by_group["all"]["median_latest_wcpm"] == "12.5"
    assert by_group["girl"]["checked"] == "4"
    assert by_group["girl"]["median_latest_wcpm"] == ""  # fewer than 5: blank
    assert by_group["boy"]["median_latest_wcpm"] == ""
    assert by_group["all"]["min_cell"] == str(reports.MIN_CELL)


def test_unknown_term_is_404(signed_in):
    assert signed_in.get("/reading-check/reports?term_id=999").status_code == 404
    assert signed_in.get("/reading-check/reports/district.csv").status_code == 404


def test_reports_need_a_teacher(client, demo):
    for url in (
        "/reading-check/reports",
        "/reading-check/reports/school.csv",
        "/reading-check/evaluation",
        "/reading-check/evaluation.csv",
        "/reading-check/setup",
    ):
        assert client.get(url).headers["location"] == "/teacher/signin", url


# --- setup ----------------------------------------------------------------------------------


def _sign_in(client, teacher):
    client.post("/teacher/signin", data={"teacher_id": teacher.id, "pin": "1234"})
    return client


def test_only_head_teacher_can_set_up(client, db, teachers, head):
    _sign_in(client, teachers[0])
    form = {"name": "T1", "starts_on": "2027-09-01", "ends_on": "2027-12-15"}
    assert client.post("/reading-check/setup/terms", data=form).status_code == 403
    assert client.post("/reading-check/setup/plan-rounds").status_code == 403
    assert "Only the head teacher" in client.get("/reading-check/setup").text
    _sign_in(client, head)
    assert client.post("/reading-check/setup/terms", data=form).status_code == 303
    bad = {**form, "ends_on": "2027-08-01"}
    assert client.post("/reading-check/setup/terms", data=bad).status_code == 422
    assert db.query(ReadingTerm).count() == 1


def test_plan_rounds_match_the_plan_and_are_added_once(client, db, head):
    _sign_in(client, head)
    client.post("/reading-check/setup/plan-rounds")
    client.post("/reading-check/setup/plan-rounds")
    rounds = reports.rounds(db, head.school_id)
    assert [(r.kind, r.starts_on, r.ends_on) for r in rounds] == [
        ("baseline", date(2027, 9, 1), date(2027, 11, 30)),
        ("midline", date(2027, 12, 1), date(2028, 2, 29)),
        ("endline", date(2028, 3, 1), date(2028, 5, 31)),
    ]


def test_add_round_validates_kind(client, head):
    _sign_in(client, head)
    form = {"kind": "midterm", "name": "x", "starts_on": "2027-09-01", "ends_on": "2027-09-02"}
    assert client.post("/reading-check/setup/rounds", data=form).status_code == 422


# --- saving a check for a round -------------------------------------------------------------


def _open_round(db, school_id, kind="baseline"):
    today = reports.today()
    r = EvaluationRound(
        school_id=school_id,
        kind=kind,
        name=kind,
        starts_on=today - timedelta(days=1),
        ends_on=today + timedelta(days=1),
    )
    db.add(r)
    db.commit()
    return r


def test_run_page_offers_open_rounds_only(signed_in, db, teachers, pupils5, passage):
    url = f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={passage.id}"
    assert 'name="round_id"' not in signed_in.get(url).text
    rnd = _open_round(db, teachers[0].school_id)
    page = signed_in.get(url).text
    assert f'<option value="{rnd.id}">' in page and "Routine check" in page


def test_save_with_round_and_routine(signed_in, db, teachers, pupils5, passage):
    rnd = _open_round(db, teachers[0].school_id)
    base = {"pupil_id": pupils5[0].id, "passage_id": passage.id, "last_word": 10, "seconds": 60}
    r1 = signed_in.post("/reading-check/results", data={**base, "round_id": rnd.id})
    r2 = signed_in.post("/reading-check/results", data={**base, "round_id": ""})
    ids = [int(r.headers["location"].rsplit("/", 1)[1]) for r in (r1, r2)]
    assert db.get(ReadingCheckResult, ids[0]).round_id == rnd.id
    assert db.get(ReadingCheckResult, ids[1]).round_id is None


def test_closed_or_foreign_round_is_refused(signed_in, db, teachers, pupils5, passage):
    closed = EvaluationRound(
        school_id=teachers[0].school_id,
        kind="endline",
        name="old",
        starts_on=date(2020, 1, 1),
        ends_on=date(2020, 2, 1),
    )
    other = admin.add_school(db, "Other", "Khyber")
    db.flush()
    foreign = _open_round(db, other.id)
    db.add(closed)
    db.commit()
    base = {"pupil_id": pupils5[0].id, "passage_id": passage.id, "last_word": 10, "seconds": 60}
    for rid in (closed.id, foreign.id):
        r = signed_in.post("/reading-check/results", data={**base, "round_id": rid})
        assert r.status_code == 422
    assert db.query(ReadingCheckResult).count() == 0


# --- evaluation -----------------------------------------------------------------------------


@pytest.fixture
def plan_rounds(db, teachers):
    reports.add_plan_rounds(db, teachers[0].school_id)
    return {r.kind: r for r in reports.rounds(db, teachers[0].school_id)}


def test_evaluation_pairs_baseline_and_endline(db, teachers, grade5, pupils5, passage, plan_rounds):
    t = teachers[0]
    b, e = plan_rounds["baseline"], plan_rounds["endline"]
    p0, p1, p2 = pupils5[:3]
    _add(db, t, p0, passage, 10, date(2027, 9, 20), errors=[1, 2], round_id=b.id)  # 8, frustr.
    _add(db, t, p0, passage, 12, date(2027, 9, 22), round_id=b.id)  # retest: latest counts
    _add(db, t, p0, passage, 25, date(2028, 3, 20), round_id=e.id)
    _add(db, t, p0, passage, 28, date(2028, 3, 21))  # routine, ignored
    _add(db, t, p1, passage, 20, date(2027, 9, 20), errors=[1, 2], round_id=b.id)  # 18, instr.
    _add(db, t, p1, passage, 20, date(2028, 3, 20), round_id=e.id)
    _add(db, t, p2, passage, 15, date(2027, 9, 20), round_id=b.id)  # no endline
    ce = reports.class_eval(db, grade5, b, plan_rounds["midline"], e)
    s = ce.stats
    assert (s.with_baseline, s.with_endline, s.with_both) == (3, 2, 2)
    assert s.median_baseline == 15.0  # 12 and 18
    assert s.median_endline == 22.5  # 25 and 20
    assert s.median_change == 7.5  # +13 and +2
    assert s.mean_change == 7.5
    assert s.transitions["independent"]["independent"] == 1  # p0: 12/12 -> 25/25
    assert s.transitions["instructional"]["independent"] == 1  # p1
    assert sum(sum(r.values()) for r in s.transitions.values()) == 2


def test_evaluation_page_and_csv(signed_in, db, teachers, grade5, pupils5, passage, plan_rounds):
    t, p = teachers[0], pupils5[0]
    _add(db, t, p, passage, 12, date(2027, 9, 20), round_id=plan_rounds["baseline"].id)
    _add(db, t, p, passage, 20, date(2028, 3, 20), round_id=plan_rounds["endline"].id)
    page = signed_in.get("/reading-check/evaluation")
    assert page.status_code == 200
    assert "Baseline (Sep-Nov 2027)" in page.text and "+8" in page.text
    r = signed_in.get("/reading-check/evaluation.csv")
    assert p.display_name not in r.text
    rows = _rows(r.text)
    assert [x["round"] for x in rows] == ["baseline", "endline"]
    assert rows[0]["pupil_code"] == rows[1]["pupil_code"]
    assert rows[0]["pupil_code"].startswith("P") and len(rows[0]["pupil_code"]) == 11
    assert str(p.id) != rows[0]["pupil_code"][1:]


def test_pupil_code_is_stable_and_secret_dependent():
    a = reports.pupil_code(b"secret-1", 7)
    assert a == reports.pupil_code(b"secret-1", 7)
    assert a != reports.pupil_code(b"secret-2", 7)
    assert a != reports.pupil_code(b"secret-1", 8)


def test_evaluation_page_without_rounds(signed_in):
    r = signed_in.get("/reading-check/evaluation")
    assert r.status_code == 200 and "Not set up" in r.text
