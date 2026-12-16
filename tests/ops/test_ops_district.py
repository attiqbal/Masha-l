import json
import shutil
from datetime import date

import pytest
from sqlalchemy import select

from mashal.core.models import Teacher
from mashal.ops import district, sync
from mashal.ops import usb as usb_sticks
from mashal.ops.config import Paths, paths_from_settings

START, END = date(2027, 9, 1), date(2028, 3, 31)


@pytest.fixture
def district_paths(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("MASHAL_HOME", str(tmp_path / "district-home"))
    return paths_from_settings(settings)


@pytest.fixture
def school_file(db, school, tmp_path, usb):
    """A signed file from one school hub, on the stick."""
    hub = Paths(tmp_path / "school-home", tmp_path / "school-data", tmp_path / "s.db")
    return sync.export(hub, db, usb, START, END, hub="khyber-1")


def _sign_in(client, db, name="Head Teacher"):
    t = db.scalars(select(Teacher).where(Teacher.name == name)).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})


def test_spans_never_turn_a_small_cell_into_a_number():
    total = district.Span.of(6) + district.Span.of("<5") + district.Span.of(0)
    assert (total.low, total.high, str(total)) == (7, 10, "7 to 10")
    assert str(district.Span.of(12) + district.Span.of(5)) == "17"
    assert district.Span.of(None) == district.Span()


def test_summary_adds_up_classes_by_grade(district_paths, school_file):
    sync.import_files(district_paths, [school_file], trust_new=True)
    s = district.summary(district_paths)
    assert [f.hub for f in s["schools"]] == ["khyber-1"] and not s["problems"]
    g5 = next(g for g in s["grades"] if g.grade == 5)
    assert str(g5.girls) == "6" and str(g5.boys) == "1 to 4"
    assert g5.median_of_class_latest > g5.median_of_class_first
    row = next(r for r in s["rows"] if r.grade == 5)
    assert row.gain and row.gain > 0
    assert row.access_gap is None  # 3 boys: their minutes are never sent, so nothing is judged


def test_access_gap_is_flagged_when_girls_get_less_time():
    row = district._class_row(
        "h",
        "s",
        {
            "class": "5A",
            "grade": 5,
            "on_roll": {"girl": 10, "boy": 10},
            "device_minutes": {"girl": 100, "boy": 200},
        },
    )
    assert row.access_gap is True
    row.minutes_girls = 190
    assert row.access_gap is False


def test_a_changed_inbox_file_is_shown_as_a_problem(district_paths, school_file):
    sync.import_files(district_paths, [school_file], trust_new=True)
    held = sync._inbox(district_paths) / "khyber-1.json"
    env = json.loads(held.read_text())
    env["payload"]["classes"][0]["on_roll"]["girl"] = 40
    held.write_text(json.dumps(env))
    s = district.summary(district_paths)
    assert not s["schools"] and "signature" in s["problems"][0].problem
    assert s["grades"] == []


def test_stick_scan_sorts_files(district_paths, school_file, usb):
    (found,) = district.scan_sticks(district_paths, [usb])
    assert found.status == "unregistered"
    assert district.import_from_sticks(district_paths, [usb]) == []  # never trusts a new hub
    sync.import_files(district_paths, [school_file], trust_new=True)
    (found,) = district.scan_sticks(district_paths, [usb])
    assert found.status == "already-held"
    broken = usb / "mashal-sync-bad-2028-01-01.json"
    broken.write_text("{}")
    assert {f.status for f in district.scan_sticks(district_paths, [usb])} == {
        "already-held",
        "bad",
    }


def test_newer_file_on_the_stick_is_imported(district_paths, school_file, db, tmp_path):
    sync.import_files(district_paths, [school_file], trust_new=True)
    later = tmp_path / "later"
    later.mkdir()
    hub = Paths(tmp_path / "school-home", tmp_path / "school-data", tmp_path / "s.db")
    newer = sync.export(hub, db, later, START, date(2028, 5, 31), hub="khyber-1")
    (found,) = district.scan_sticks(district_paths, [later])
    assert found.status == "new-data"
    (done,) = district.import_from_sticks(district_paths, [later])
    assert done["period"]["until"] == "2028-05-31"
    shutil.copy(school_file, later)
    statuses = {f.path.name: f.status for f in district.scan_sticks(district_paths, [later])}
    assert statuses[school_file.name] == "older" and statuses[newer.name] == "already-held"


def test_page_needs_a_head_teacher(client, db, demo):
    assert client.get("/ops/district").headers["location"] == "/teacher/signin"
    _sign_in(client, db, "Teacher A")
    assert client.get("/ops/district").headers["location"] == "/teacher/signin"
    assert client.get("/ops/district.csv").status_code in (302, 303)
    assert client.post("/ops/district/import").status_code in (302, 303)


def test_page_shows_totals_and_imports_from_the_stick(
    client, db, district_paths, school_file, usb, monkeypatch
):
    monkeypatch.setattr(usb_sticks, "mounted_sticks", lambda: [usb])
    _sign_in(client, db)
    page = client.get("/ops/district").text
    assert "not registered yet" in page and "--trust-new" in page
    sync.import_files(district_paths, [school_file], trust_new=True)
    page = client.get("/ops/district").text
    assert "Already imported" in page and "Demo Primary School" in page
    assert "1 to 4" in page  # the boys' total of grade 5, never a single number
    for name in ("ملالۍ", "احمد"):
        assert name not in page
    csv = client.get("/ops/district.csv")
    assert csv.status_code == 200 and "khyber-1" in csv.text
    r = client.post("/ops/district/import")
    assert "Nothing" in client.get(r.headers["location"]).text
