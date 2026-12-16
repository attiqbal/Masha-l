import pytest

from mashal.ops import backup as bk
from mashal.ops.config import OpsError
from mashal.security import backup_crypto as bc


@pytest.fixture
def code(hub):
    code, _ = bc.init_key(hub.home)
    return code


def test_backup_is_encrypted_and_restores(hub, usb, code):
    r = bk.backup(hub, usb)
    assert r.file.name.endswith(".tar.enc")
    assert bc.is_encrypted(r.file)
    raw = r.file.read_bytes()
    assert "زمری".encode() not in raw and b"child audio" not in raw and b"story audio" not in raw
    assert sorted(p.name for p in usb.iterdir()) == [r.file.name]  # no plain copy left behind
    assert bk.verify(r.file, hub.home)["tables"] == {"passages": 2}
    assert bk.list_backups(usb) == [r.file]
    bk.restore(hub, r.file)


def test_tampered_or_cut_backup_is_refused(hub, usb, code):
    r = bk.backup(hub, usb)
    data = bytearray(r.file.read_bytes())
    data[bc.HEADER_LEN + 5] ^= 1
    r.file.write_bytes(bytes(data))
    with pytest.raises(OpsError, match="damaged or was changed"):
        bk.verify(r.file, hub.home)
    r.file.write_bytes(bytes(data[: bc.HEADER_LEN]))
    with pytest.raises(OpsError):
        bk.verify(r.file, hub.home)


def test_multi_chunk_round_trip_and_truncation(tmp_path):
    key = bc.derive(bc.new_recovery_code(), b"s" * 16)
    plain = tmp_path / "p"
    plain.write_bytes(bytes(range(256)) * (bc.CHUNK // 256 * 2 + 3))
    enc, out = tmp_path / "e", tmp_path / "o"
    bc.encrypt_file(plain, enc, key)
    bc.decrypt_file(enc, out, key)
    assert out.read_bytes() == plain.read_bytes()
    # Dropping the last chunk must be noticed, not read as a shorter file.
    enc.write_bytes(enc.read_bytes()[: bc.HEADER_LEN + 2 * (bc.CHUNK + bc.TAG)])
    with pytest.raises(bc.BackupKeyError):
        bc.decrypt_file(enc, out, key)


def test_empty_file_round_trip(tmp_path):
    key = bc.derive(bc.new_recovery_code(), b"s" * 16)
    (tmp_path / "p").write_bytes(b"")
    bc.encrypt_file(tmp_path / "p", tmp_path / "e", key)
    bc.decrypt_file(tmp_path / "e", tmp_path / "o", key)
    assert (tmp_path / "o").read_bytes() == b""


def test_new_hub_needs_the_recovery_code(hub, usb, code, tmp_path, monkeypatch):
    r = bk.backup(hub, usb)
    new_home = tmp_path / "new-hub"
    with pytest.raises(OpsError, match="another school key"):
        bk.verify(r.file, new_home)
    monkeypatch.setenv(bc.RECOVERY_CODE_ENV, "AAAAA-AAAAA-AAAAA-AAAAA-AAAAA-AAAAA")
    with pytest.raises(OpsError, match="does not open"):
        bk.verify(r.file, new_home)
    # Read back from paper: lower case, no dashes, O for 0 all still work.
    monkeypatch.setenv(bc.RECOVERY_CODE_ENV, code.lower().replace("-", " ").replace("0", "o"))
    assert bk.verify(r.file, new_home)["tables"] == {"passages": 2}


def test_recovered_key_matches(hub, usb, code, tmp_path):
    r = bk.backup(hub, usb)
    _, kid, salt, _ = bc.read_header(r.file)
    key = bc.derive(code, salt)
    assert key.key_id == kid
    bc.save_key(tmp_path / "new", key)
    assert bk.verify(r.file, tmp_path / "new")


def test_key_file_is_private(hub, code):
    assert bc.key_path(hub.home).stat().st_mode & 0o077 == 0
    with pytest.raises(bc.BackupKeyError):
        bc.init_key(hub.home)


def test_plain_backups_still_work_without_a_key(hub, usb):
    r = bk.backup(hub, usb)
    assert r.file.suffix == ".tar" and not bc.is_encrypted(r.file)


def test_bad_codes_are_refused():
    with pytest.raises(bc.BackupKeyError):
        bc.normalise_code("too-short")


def test_health_shows_encryption(hub, monkeypatch):
    from mashal.ops import health
    from mashal.security import disk

    assert health.check_backup_encryption(hub)["status"] == "warn"
    bc.init_key(hub.home)
    assert health.check_backup_encryption(hub)["status"] == "ok"
    assert health.check_disk_encryption(hub, "on")["status"] == "ok"
    assert health.check_disk_encryption(hub, "off")["status"] == "fail"
    disk.record_choice(hub.home, "off", "head teacher, 16 Dec")
    assert health.check_disk_encryption(hub, "off")["status"] == "warn"
    assert health.check_disk_encryption(hub, "unknown")["status"] == "unknown"


def test_replayed_ledger_cannot_delete_outside_the_data_folder(hub, tmp_path):
    import json

    from mashal.ops import retention

    outside = tmp_path / "precious.txt"
    outside.write_text("keep me")
    hub.state.mkdir(parents=True, exist_ok=True)
    hub.ledger.write_text(
        json.dumps({"file": str(outside)}) + "\n" + json.dumps({"file": "../precious.txt"}) + "\n"
    )
    retention.replay(hub)
    assert outside.read_text() == "keep me"
