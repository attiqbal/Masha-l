import sqlite3
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from mashal.core import admin
from mashal.core import content as wf
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library.models import ReadingEvent
from mashal.ops.config import Paths
from mashal.reading_check import results
from mashal.reading_check.scoring import score_check

GIRLS = ["ملالۍ", "زرغونه", "پلوشه", "نازو", "ګلالۍ", "شبنم"]
BOYS = ["احمد", "خوشحال", "ایمل"]


@pytest.fixture
def hub(tmp_path, monkeypatch):
    """A hub laid out in a temporary folder, with a small database and some media."""
    monkeypatch.setenv("MASHAL_SERVICE_CONTROL", "none")
    home, data = tmp_path / "home", tmp_path / "home" / "data"
    data.mkdir(parents=True)
    p = Paths(home, data, data / "mashal.db")
    c = sqlite3.connect(p.db)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE passages (id INTEGER PRIMARY KEY, title TEXT)")
    c.executemany("INSERT INTO passages (title) VALUES (?)", [("زمری",), ("باران",)])
    c.commit()
    c.close()
    (p.media / "stories").mkdir(parents=True)
    (p.media / "stories" / "s1.mp3").write_bytes(b"story audio")
    (p.media / "pupil_recordings").mkdir()
    (p.media / "pupil_recordings" / "r1.wav").write_bytes(b"child audio")
    return p


@pytest.fixture
def usb(tmp_path):
    d = tmp_path / "USB"
    d.mkdir()
    return d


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
