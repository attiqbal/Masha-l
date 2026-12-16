"""Round-4 stress test: USB sticks that change between the check and the use, forged plain
backups, and formulas in district reports (docs/security/AUDIT.md, B5-B8)."""

import csv
import json
from datetime import date

import pytest

from mashal.ops import backup as bk
from mashal.ops import sync, update
from mashal.ops.config import OpsError, Paths
from mashal.security import backup_crypto as bc

START, END = date(2027, 9, 1), date(2028, 3, 31)


def release(tmp_path, version):
    src = tmp_path / f"src-{version}"
    (src / "app").mkdir(parents=True)
    (src / "app" / "VERSION").write_text(version)
    return src


@pytest.fixture
def signer(tmp_path, hub):
    key, pub = update.keygen(tmp_path / "district.key")
    hub.keys.mkdir(parents=True)
    (hub.keys / "district.pub").write_text(pub.read_text())
    return key


def test_update_installs_the_bytes_it_checked(tmp_path, hub, usb, signer, monkeypatch):
    """A stick that serves the signed bundle to the check and another file afterwards."""
    good = update.build(release(tmp_path, "1.0.0"), "1.0.0", signer, usb)
    other, _ = update.keygen(tmp_path / "evil.key")
    out = tmp_path / "evil"
    out.mkdir()
    evil = update.build(release(tmp_path, "9.9.9"), "1.0.0", other, out)
    real_verify = update.verify

    def verify_then_swap(p, bundle):
        manifest = real_verify(p, bundle)
        good.write_bytes(evil.read_bytes())  # the stick changes its answer
        return manifest

    monkeypatch.setattr(update, "verify", verify_then_swap)
    update.install(hub, good)
    assert (hub.current / "app" / "VERSION").read_text() == "1.0.0"
    assert update.current_version(hub) == "1.0.0"
    assert not (hub.releases / "9.9.9").exists()


def test_forged_plain_backup_is_refused_on_a_hub_with_a_key(hub, usb, tmp_path):
    plain = bk.backup(hub, usb).file  # anyone can make one of these
    assert not bc.is_encrypted(plain)
    bc.init_key(hub.home)
    with pytest.raises(OpsError, match="not encrypted"):
        bk.restore(hub, plain)
    bk.restore(hub, plain, allow_unencrypted=True)  # the school's own old backup
    enc = bk.backup(hub, usb).file
    bk.restore(hub, enc)


def test_restore_unpacks_the_bytes_it_checked(hub, usb, monkeypatch):
    bc.init_key(hub.home)
    good = bk.backup(hub, usb).file
    real_unpack = bk.unpack
    seen = []

    def unpack(file, into, home=None):
        seen.append(file)
        return real_unpack(file, into, home)

    monkeypatch.setattr(bk, "unpack", unpack)
    bk.restore(hub, good)
    assert seen and seen[0] != good and seen[0].parent.parent == hub.data


def test_district_keeps_the_bytes_it_checked(db, school, settings, usb, tmp_path, monkeypatch):
    hub_paths = Paths(tmp_path / "home", settings.data_dir, settings.data_dir / "mashal.db")
    f = sync.export(hub_paths, db, usb, START, END, hub="khyber-1")
    district = Paths(tmp_path / "district", tmp_path / "district" / "data", tmp_path / "d.db")
    signed = f.read_bytes()
    real = sync.check_bytes

    def check_then_swap(p, shown, raw, trust_new=False):
        payload = real(p, shown, raw, trust_new)
        env = json.loads(raw)
        env["payload"]["school"]["name"] = "Changed after the check"
        f.write_text(json.dumps(env))
        return payload

    monkeypatch.setattr(sync, "check_bytes", check_then_swap)
    sync.import_files(district, [f], trust_new=True)
    assert (district.data / "sync" / "inbox" / "khyber-1.json").read_bytes() == signed


def test_district_report_cannot_carry_formulas(db, school, settings, usb, tmp_path):
    from mashal.core.models import School

    db.query(School).one().name = '=HYPERLINK("http://example.invalid","Open")'
    db.commit()
    hub_paths = Paths(tmp_path / "home", settings.data_dir, settings.data_dir / "mashal.db")
    f = sync.export(hub_paths, db, usb, START, END, hub="khyber-1")
    district = Paths(tmp_path / "district", tmp_path / "district" / "data", tmp_path / "d.db")
    sync.import_files(district, [f], trust_new=True)
    out = tmp_path / "r.csv"
    sync.report(district, out)
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert rows and all(r["school"].startswith("'=") for r in rows)
