import os
import stat

import pytest

from mashal.reading_check.recording import SUFFIX, RecordingDisabled, RecordingPolicy


def test_recording_is_off_by_default(tmp_path):
    with pytest.raises(RecordingDisabled):
        with RecordingPolicy(tmp_path / "audio").ephemeral(b"abc"):
            pass
    assert not (tmp_path / "audio").exists()


def test_file_exists_only_inside_the_block(tmp_path):
    policy = RecordingPolicy(tmp_path / "audio", enabled=True)
    with policy.ephemeral(b"\x01\x02\x03") as path:
        assert path.read_bytes() == b"\x01\x02\x03"
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        assert stat.S_IMODE(os.stat(policy.folder).st_mode) == 0o700
    assert not path.exists()
    assert list(policy.folder.iterdir()) == []


def test_file_is_deleted_when_the_block_fails(tmp_path):
    policy = RecordingPolicy(tmp_path / "audio", enabled=True)
    with pytest.raises(RuntimeError):
        with policy.ephemeral(b"abc") as path:
            raise RuntimeError("speech model crashed")
    assert not path.exists()


def test_file_already_removed_inside_block_is_fine(tmp_path):
    policy = RecordingPolicy(tmp_path / "audio", enabled=True)
    with policy.ephemeral(b"abc") as path:
        path.unlink()
    assert not path.exists()


def test_too_long_recording_is_refused(tmp_path):
    policy = RecordingPolicy(tmp_path / "audio", enabled=True, max_bytes=2)
    with pytest.raises(ValueError):
        with policy.ephemeral(b"abc"):
            pass
    assert not any((tmp_path / "audio").glob("*")) if (tmp_path / "audio").exists() else True


def test_purge_leftovers_after_power_cut(tmp_path):
    folder = tmp_path / "audio"
    folder.mkdir()
    (folder / ("a" + SUFFIX)).write_bytes(b"x")
    (folder / ("b" + SUFFIX)).write_bytes(b"y")
    (folder / "keep.txt").write_text("not audio")
    assert RecordingPolicy(folder).purge_leftovers() == 2
    assert [p.name for p in folder.iterdir()] == ["keep.txt"]
    assert RecordingPolicy(tmp_path / "missing").purge_leftovers() == 0
