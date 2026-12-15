import csv
import json
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from mashal.core import admin
from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library.models import ReadingEvent
from mashal.ops import sync
from mashal.ops.config import OpsError, Paths
from mashal.reading_check import results
from mashal.reading_check.scoring import score_check

GIRLS = ["ملالۍ", "زرغونه", "پلوشه", "نازو", "ګلالۍ", "شبنم"]
BOYS = ["احمد", "خوشحال", "ایمل"]
START, END = date(2027, 9, 1), date(2028, 3, 31)


@pytest.fixture
def school(db, demo):
    """Grade 5 with 6 girls and 3 boys checked twice; Grade 6 left as the demo made it."""
    cls = db.scalars(select(SchoolClass).where(SchoolClass.grade == 5)).one()
    for p in db.scalars(select(Pupil).where(Pupil.class_id == cls.id)):
        p.is_active = False
    for n in GIRLS:
        admin.add_pupil(db, cls, n, "girl")
    for n in BOYS:
        admin.add_pupil(db, cls, n, "boy")
    teacher = db.scalars(select(Teacher).where(Teacher.name == "Teacher A")).one()
    passage = wf.create_item(db, wf.Actor.of(teacher), kind="passage", title="ک", body="یو دوه")
    db.commit()
    pupils = list(db.scalars(select(Pupil).where(Pupil.class_id == cls.id, Pupil.is_active)))
    for i, p in enumerate(pupils):
        for month, extra in ((9, 0), (3, 10)):
            year = 2027 if month == 9 else 2028
            score = score_check(100, 30 + i * 5 + extra, [])
            results.save(
                db,
                pupil=p,
                passage=passage,
                teacher=teacher,
                score=score,
                checked_at=datetime(year, month, 10, 9, tzinfo=UTC),
            )
        db.add(
            ReadingEvent(
                key=f"e{p.id}",
                pupil_id=p.id,
                version_id=passage.id,
                kind="listen",
                seconds=600,
                received_at=datetime(2027, 10, 1),
            )
        )
    db.commit()
    return pupils


@pytest.fixture
def hub_paths(tmp_path, settings):
    return Paths(tmp_path / "home", settings.data_dir, settings.data_dir / "mashal.db")


def exported(hub_paths, db, usb):
    f = sync.export(hub_paths, db, usb, START, END, hub="khyber-1")
    return f, json.loads(f.read_text())["payload"]


def test_summary_has_class_totals_and_no_pupil_data(db, school, hub_paths, usb):
    f, payload = exported(hub_paths, db, usb)
    raw = f.read_text()
    for p in school:
        assert p.display_name not in raw
    assert "pupil_id" not in raw and "display_name" not in raw
    g5 = next(c for c in payload["classes"] if c["grade"] == 5)
    assert g5["on_roll"] == {"girl": 6, "boy": "<5", "unrecorded": 0}
    rc = g5["reading_checks"]
    assert rc["pupils_checked"] == 9 and rc["checks"] == 18
    assert rc["median_wcpm_latest"] > rc["median_wcpm_first"]
    assert rc["median_wcpm_latest_by_sex"]["girl"] is not None
    assert rc["median_wcpm_latest_by_sex"]["boy"] is None  # 3 boys: too few to show
    assert g5["device_minutes"]["girl"] == 60 and g5["device_minutes"]["boy"] is None
    for v in rc["bands_latest"].values():
        assert v == 0 or v == "<5" or v >= 5


def test_period_limits_the_checks(db, school, hub_paths, usb):
    f = sync.export(hub_paths, db, usb, date(2027, 9, 1), date(2027, 12, 31), hub="khyber-1")
    rc = next(c for c in json.loads(f.read_text())["payload"]["classes"] if c["grade"] == 5)
    assert rc["reading_checks"]["checks"] == 9


def test_district_imports_signed_files_and_reports(db, school, hub_paths, usb, tmp_path):
    f, _ = exported(hub_paths, db, usb)
    district = Paths(tmp_path / "district", tmp_path / "district" / "data", tmp_path / "d.db")
    with pytest.raises(OpsError, match="not registered"):
        sync.import_files(district, [f])
    (done,) = sync.import_files(district, [f], trust_new=True)
    assert done["school"]["name"] == "Demo Primary School"
    sync.import_files(district, [f])  # now registered: no flag needed
    out = tmp_path / "report.csv"
    assert sync.report(district, out) == 2
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    g5 = next(r for r in rows if r["grade"] == "5")
    assert g5["boys_on_roll"] == "<5" and g5["median_wcpm_latest_boys"] == ""


def test_changed_file_is_refused(db, school, hub_paths, usb, tmp_path):
    f, _ = exported(hub_paths, db, usb)
    env = json.loads(f.read_text())
    env["payload"]["classes"][0]["reading_checks"]["median_wcpm_latest"] = 99
    f.write_text(json.dumps(env))
    district = Paths(tmp_path / "d", tmp_path / "d" / "data", tmp_path / "d.db")
    with pytest.raises(OpsError, match="signature"):
        sync.import_files(district, [f], trust_new=True)


def test_another_hub_cannot_use_a_registered_name(db, school, hub_paths, usb, tmp_path):
    f, _ = exported(hub_paths, db, usb)
    district = Paths(tmp_path / "d", tmp_path / "d" / "data", tmp_path / "d.db")
    sync.import_files(district, [f], trust_new=True)
    impostor = Paths(tmp_path / "other", hub_paths.data, hub_paths.db)
    g = sync.export(impostor, db, usb, START, END, hub="khyber-1")
    with pytest.raises(OpsError, match="not registered"):
        sync.import_files(district, [g])


def test_hub_key_is_private_and_stable(hub_paths):
    s1, p1 = sync.hub_key(hub_paths)
    s2, p2 = sync.hub_key(hub_paths)
    assert (s1, p1) == (s2, p2)
    assert (hub_paths.home / "sync" / "hub.key").stat().st_mode & 0o077 == 0
    assert not (hub_paths.home / "keys").exists()  # never mixed with trusted update keys


def test_small_cells():
    assert [sync.cell(n) for n in (0, 1, 4, 5, 12)] == [0, "<5", "<5", 5, 12]
    assert sync.safe_median([10, 20, 30, 40]) is None
    assert sync.safe_median([10, 20, 30, 40, 50]) == 30.0


def test_sync_commands_are_wired_into_mashal_ops(hub, monkeypatch, capsys, tmp_path):
    from mashal.ops import cli

    monkeypatch.setattr(cli, "paths", lambda: hub)
    assert cli.main(["sync", "key"]) == 0
    assert "check code" in capsys.readouterr().out
    args = cli.parser().parse_args(
        ["sync", "export", "--to", str(tmp_path), "--from", "2027-09-01", "--until", "2027-12-20"]
    )
    assert (args.action, args.from_, args.until) == ("export", "2027-09-01", "2027-12-20")
    args = cli.parser().parse_args(["sync", "import", "a.json", "b.json", "--trust-new"])
    assert args.files == ["a.json", "b.json"] and args.trust_new
