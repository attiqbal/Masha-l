import sqlite3

import pytest

from mashal.ops.config import Paths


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
