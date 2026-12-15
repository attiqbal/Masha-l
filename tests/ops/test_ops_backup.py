import json
import sqlite3
import tarfile

import pytest

from mashal.ops import backup as bk
from mashal.ops import retention
from mashal.ops.config import OpsError, read_state


def rows(p):
    c = sqlite3.connect(p.db)
    try:
        return [r[0] for r in c.execute("SELECT title FROM passages ORDER BY id")]
    finally:
        c.close()


def test_backup_writes_checked_file_and_records_state(hub, usb):
    r = bk.backup(hub, usb, hub="school1")
    assert r.file.parent == usb and r.file.name.startswith("mashal-backup-school1-")
    m = bk.verify(r.file)
    assert m["tables"] == {"passages": 2}
    assert "media/stories/s1.mp3" in m["files"]
    assert read_state(hub, "backup")["ok"] is True


def test_pupil_recordings_left_out_unless_asked(hub, usb):
    m = bk.verify(bk.backup(hub, usb).file)
    assert not any("pupil_recordings" in k for k in m["files"])
    m = bk.verify(bk.backup(hub, usb, with_pupil_audio=True).file)
    assert "media/pupil_recordings/r1.wav" in m["files"]


def test_keeps_only_newest(hub, usb):
    for i in range(4):
        bk.backup(hub, usb, keep=2, hub=f"h{i}")
    assert len(bk.list_backups(usb)) == 2


def test_missing_usb_is_a_plain_error(hub, tmp_path):
    with pytest.raises(OpsError, match="USB stick"):
        bk.backup(hub, tmp_path / "nope")


def test_damaged_backup_is_refused(hub, usb):
    f = bk.backup(hub, usb).file
    data = bytearray(f.read_bytes())
    i = data.find(b"story audio")
    data[i] ^= 1
    f.write_bytes(bytes(data))
    with pytest.raises(OpsError, match="damaged"):
        bk.verify(f)


def test_unsafe_paths_are_refused(hub, usb, tmp_path):
    evil = usb / "mashal-backup-evil.tar"
    src = tmp_path / "x"
    src.write_text("x")
    with tarfile.open(evil, "w") as t:
        t.add(src, arcname="../../escape")
    with pytest.raises(OpsError, match="unsafe"):
        bk.verify(evil)


def test_restore_round_trip_with_safety_copy(hub, usb):
    f = bk.backup(hub, usb).file
    c = sqlite3.connect(hub.db)
    c.execute("INSERT INTO passages (title) VALUES ('later')")
    c.commit()
    c.close()
    (hub.media / "stories" / "s1.mp3").unlink()
    bk.restore(hub, f)
    assert rows(hub) == ["زمری", "باران"]
    assert (hub.media / "stories" / "s1.mp3").read_bytes() == b"story audio"
    # The state before the restore was kept and can itself be restored.
    safety = bk.list_backups(hub.local_backups)
    assert len(safety) == 1
    bk.restore(hub, safety[0])
    assert rows(hub) == ["زمری", "باران", "later"]


def test_restore_replays_deletions(hub, usb):
    f = bk.backup(hub, usb).file
    c = sqlite3.connect(hub.db)
    c.execute("DELETE FROM passages WHERE id = 2")
    c.commit()
    c.close()
    hub.state.mkdir(parents=True, exist_ok=True)
    hub.ledger.write_text(
        json.dumps(
            {"at": "2026-12-15T00:00:00+00:00", "table": "passages", "id_column": "id", "id": 2}
        )
        + "\n"
    )
    bk.restore(hub, f, replay=retention.replay)
    assert rows(hub) == ["زمری"]  # deleted after the backup: stays deleted


def test_restore_test_records_pass_and_fail(hub, usb):
    with pytest.raises(OpsError):
        bk.restore_test(hub, usb)
    assert read_state(hub, "restore_test")["ok"] is False
    bk.backup(hub, usb)
    bk.restore_test(hub, usb)
    assert read_state(hub, "restore_test")["ok"] is True
