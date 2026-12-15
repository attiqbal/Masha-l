import os
import sqlite3
import stat

import pytest

from mashal.ops import update
from mashal.ops.config import OpsError, read_state


@pytest.fixture
def signer(tmp_path, hub):
    key, pub = update.keygen(tmp_path / "district.key")
    hub.keys.mkdir(parents=True)
    (hub.keys / "district.pub").write_text(pub.read_text())
    return key


def release(tmp_path, version, migrate=None):
    src = tmp_path / f"src-{version}"
    (src / "app").mkdir(parents=True)
    (src / "app" / "VERSION").write_text(version)
    if migrate is not None:
        (src / "bin").mkdir()
        m = src / "bin" / "migrate"
        m.write_text(migrate)
        m.chmod(m.stat().st_mode | stat.S_IXUSR)
    return src


def test_keygen_is_private_and_never_overwrites(tmp_path):
    key, _ = update.keygen(tmp_path / "k.key")
    assert stat.S_IMODE(key.stat().st_mode) == 0o600
    with pytest.raises(OpsError):
        update.keygen(tmp_path / "k.key")


def test_install_then_rollback(tmp_path, hub, usb, signer):
    b1 = update.build(release(tmp_path, "1.0.0"), "1.0.0", signer, usb)
    b2 = update.build(release(tmp_path, "1.1.0"), "1.1.0", signer, usb, notes="Fixes")
    assert update.verify(hub, b2)["notes"] == "Fixes"
    update.install(hub, b1)
    assert update.current_version(hub) == "1.0.0"
    r = update.install(hub, b2)
    assert r["previous"] == "1.0.0" and r["safety_backup"]
    assert (hub.current / "app" / "VERSION").read_text() == "1.1.0"
    with pytest.raises(OpsError, match="already runs"):
        update.install(hub, b1)
    update.rollback(hub)
    assert update.current_version(hub) == "1.0.0"
    assert read_state(hub, "update")["rolled_back"] is True


def test_untrusted_or_tampered_updates_are_refused(tmp_path, hub, usb, signer):
    other, _ = update.keygen(tmp_path / "other.key")
    out = tmp_path / "o"
    out.mkdir()
    bad = update.build(release(tmp_path, "2.0.0"), "2.0.0", other, out)
    with pytest.raises(OpsError, match="does not trust"):
        update.verify(hub, bad)
    good = update.build(release(tmp_path, "2.0.1"), "2.0.1", signer, usb)
    data = bytearray(good.read_bytes())
    i = data.find(b'"2.0.1"')
    data[i + 1 : i + 6] = b"9.9.9"  # change the signed manifest
    good.write_bytes(bytes(data))
    with pytest.raises(OpsError, match="signature"):
        update.verify(hub, good)
    assert update.current_version(hub) is None


def test_no_keys_means_no_updates(tmp_path, hub, usb):
    key, _ = update.keygen(tmp_path / "k.key")
    b = update.build(release(tmp_path, "1.0.0"), "1.0.0", key, usb)
    with pytest.raises(OpsError, match="No trusted"):
        update.verify(hub, b)


def test_failed_migration_restores_data_and_keeps_old_release(tmp_path, hub, usb, signer):
    update.install(hub, update.build(release(tmp_path, "1.0.0"), "1.0.0", signer, usb))
    script = (
        '#!/bin/sh\nsqlite3_path="${MASHAL_DATABASE_URL#sqlite:///}"\n'
        'python3 -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); '
        'c.execute(\'DELETE FROM passages\'); c.commit()" "$sqlite3_path"\nexit 3\n'
    )
    b = update.build(release(tmp_path, "1.1.0", migrate=script), "1.1.0", signer, usb)
    with pytest.raises(OpsError, match="database step failed"):
        update.install(hub, b)
    assert update.current_version(hub) == "1.0.0"
    c = sqlite3.connect(hub.db)
    assert c.execute("SELECT count(*) FROM passages").fetchone()[0] == 2
    c.close()


def test_rollback_with_nothing_to_go_back_to(hub):
    with pytest.raises(OpsError):
        update.rollback(hub)
    assert not os.path.lexists(hub.current)
