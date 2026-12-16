"""`mashal-ops`: the commands a school's operator and the district hub use.

mashal-ops backup [--to FOLDER]        back up to the USB stick (found by itself)
mashal-ops verify FILE                 check a backup file without changing anything
mashal-ops restore FILE                replace the hub's data with a backup
mashal-ops restore-test [--from DIR]   prove the newest backup restores (changes nothing)
mashal-ops retention [--apply]         the data clean-up (reports only without --apply)
mashal-ops nightly                     clean-up, a local backup and a restore test
mashal-ops health [--json | --serve]   the health checks
mashal-ops update find|verify|install|rollback|build|keygen
mashal-ops tls init|renew|show          HTTPS with the hub's own certificate authority
mashal-ops serve                       run the school website (HTTP, and HTTPS if set up)
mashal-ops sync key|export|import|report   anonymised class totals to the district by USB
mashal-ops backup-key init|recover|show   the school's key for encrypted backups
mashal-ops disk-encryption on|off|show    record the school's choice on full-disk encryption
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from mashal.security import backup_crypto, disk

from . import backup as bk
from . import health, retention, service, tls, update, usb
from .config import OpsError, Paths, paths


def _confirm(prompt: str, word: str, yes: bool) -> None:
    if yes:
        return
    answer = input(f"{prompt}\nType {word} to continue: ")
    if answer.strip() != word:
        raise OpsError("Cancelled. Nothing was changed.")


def _stopped(fn):  # run fn with the app stopped, and start it again afterwards
    if not service.stop():
        print(
            "Note: could not stop the app automatically; make sure it is stopped.", file=sys.stderr
        )
    try:
        return fn()
    finally:
        if not service.start():
            print("Note: could not start the app again; restart the hub.", file=sys.stderr)


def cmd_backup(p: Paths, a: argparse.Namespace) -> int:
    dest = usb.pick(a.to)
    r = bk.backup(p, dest, keep=a.keep, with_pupil_audio=a.with_pupil_audio)
    print(f"Backup written: {r.file} ({r.bytes / (1 << 20):.1f} MB, {r.rows} rows).")
    bk.verify(r.file, p.home)
    print("Checked: the backup reads back correctly. You can unplug the stick.")
    return 0


def cmd_verify(p: Paths, a: argparse.Namespace) -> int:
    m = bk.verify(Path(a.file), p.home)
    print(
        f"OK: backup of hub {m['hub']} from {m['created']}, "
        f"{len(m['tables'])} tables, {sum(m['tables'].values())} rows."
    )
    return 0


def cmd_restore(p: Paths, a: argparse.Namespace) -> int:
    file = Path(a.file)
    bk.check_restorable(p, file, a.allow_unencrypted)
    m = bk.verify(file, p.home)
    _confirm(
        f"This REPLACES everything on this hub with the backup of hub {m['hub']} "
        f"from {m['created']}. Work since then is lost.",
        "RESTORE",
        a.yes,
    )
    _stopped(
        lambda: bk.restore(p, file, replay=retention.replay, allow_unencrypted=a.allow_unencrypted)
    )
    print(f"Restored. A copy of the data from before the restore is in {p.local_backups}.")
    return 0


def cmd_restore_test(p: Paths, a: argparse.Namespace) -> int:
    folder = Path(a.from_) if a.from_ else p.local_backups
    m = bk.restore_test(p, folder)
    print(f"RESTORE TEST PASSED: {len(m['tables'])} tables, {sum(m['tables'].values())} rows.")
    return 0


def cmd_retention(p: Paths, a: argparse.Namespace) -> int:
    rep = retention.run(p, apply=a.apply)
    print(json.dumps(rep, indent=2))
    return 0 if rep["ok"] else 1


def cmd_nightly(p: Paths, a: argparse.Namespace) -> int:
    """The scheduled job: clean-up, a local backup (kept 7 nights), and a restore test of it.
    Deletes only when MASHAL_RETENTION_APPLY=1, which the school sets once it has agreed the
    retention periods."""
    failed = 0
    rep = retention.run(p, apply=os.environ.get("MASHAL_RETENTION_APPLY") == "1")
    print(json.dumps(rep))
    failed |= not rep["ok"]
    if p.db.exists():
        p.local_backups.mkdir(parents=True, exist_ok=True)
        try:
            r = bk.backup(p, p.local_backups, keep=7, hub="nightly", record_as="local_backup")
            print(f"Local backup: {r.file}")
            bk.restore_test(p, p.local_backups)
            print("Restore test passed.")
        except OpsError as exc:
            print(f"FAILED: {exc}", file=sys.stderr)
            failed = 1
    return failed


def cmd_health(p: Paths, a: argparse.Namespace) -> int:
    url = os.environ.get("MASHAL_APP_URL")
    if a.serve:
        print(f"Health page on http://{a.host}:{a.port}/ (Ctrl-C to stop)")
        health.serve(p, a.host, a.port, url)
        return 0
    rep = health.report(p, url)
    print(json.dumps(rep, indent=2) if a.json else health.text(rep))
    return 0 if rep["status"] in ("ok", "unknown") else 1


def cmd_update(p: Paths, a: argparse.Namespace) -> int:
    if a.action == "keygen":
        key, pub = update.keygen(Path(a.out))
        print(
            f"Secret key: {key} (keep it on the district hub only)\n"
            f"Public key: {pub} (copy to every school hub's keys/ folder)"
        )
    elif a.action == "build":
        out = update.build(Path(a.source), a.version, Path(a.key), Path(a.out), a.notes)
        print(f"Signed update: {out}")
    elif a.action == "find":
        for f in update.find(usb.pick(a.to)):
            print(f)
    elif a.action == "verify":
        m = update.verify(p, Path(a.file))
        print(f"OK: version {m['version']}, signed by {m['signed_by']}. {m.get('notes', '')}")
    elif a.action == "install":
        file = Path(a.file)
        m = update.verify(p, file)
        _confirm(
            f"Install version {m['version']} (now {update.current_version(p) or 'none'})? "
            "A backup is taken first.",
            "INSTALL",
            a.yes,
        )
        r = _stopped(lambda: update.install(p, file, allow_older=a.allow_older))
        print(f"Installed {r['version']}. To undo: mashal-ops update rollback")
    elif a.action == "rollback":
        _confirm(
            "Go back to the previous version"
            + (
                " AND the data from before the update (later work is lost)?"
                if a.with_data
                else "? Data is kept."
            ),
            "ROLLBACK",
            a.yes,
        )
        r = _stopped(lambda: update.rollback(p, with_data=a.with_data))
        print(f"Now running {r['version']}.")
    return 0


def cmd_tls(p: Paths, a: argparse.Namespace) -> int:
    if a.action == "init":
        r = tls.init(p, ips=a.ip or None, force=a.force)
    elif a.action == "renew":
        r = tls.renew(p, ips=a.ip or None)
    else:
        r = tls.info(p)
    if not r.get("enabled"):
        print("HTTPS is not set up on this hub. Run: sudo mashal-ops tls init")
        return 1
    print(f"Hub certificate for: {', '.join(r['names'])}")
    print(f"Valid until {r['server_expires'][:10]} (renew before then: mashal-ops tls renew)")
    print("Certificate authority fingerprint (check it on each tablet):")
    print(f"  {r['fingerprint']}")
    if a.action != "show":
        print("Restart the hub, then set up each tablet: docs/operations/HTTPS.md")
    return 0


def cmd_serve(p: Paths, a: argparse.Namespace) -> int:
    from . import serve

    serve.run(p, a.host, a.port, a.https_port, https=os.environ.get("MASHAL_HTTPS", "1") != "0")
    return 0


def _app_session():
    """A database session through the app's own models (for commands that read results)."""
    import importlib

    from mashal.config import load_settings
    from mashal.db import make_engine, make_sessionmaker

    importlib.import_module("mashal.models")
    return make_sessionmaker(make_engine(load_settings().database_url))()


def _date(text: str | None, default: date) -> date:
    if not text:
        return default
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise OpsError(f"Write dates as YYYY-MM-DD, not {text!r}.") from exc


def cmd_sync(p: Paths, a: argparse.Namespace) -> int:
    from . import sync

    if a.action == "key":
        _, public = sync.hub_key(p)
        print(f"This hub's sync key: {public.hex()}")
        print(f"Short check code:    {sync.short_fingerprint(public)}")
        return 0
    if a.action == "export":
        end = _date(a.until, date.today())
        start = _date(a.from_, end - timedelta(days=365))
        with _app_session() as db:
            out = sync.export(p, db, usb.pick(a.to), start, end)
        print(f"Written: {out}. It holds class totals only, no pupil names or results.")
        return 0
    if a.action == "import":
        done = sync.import_files(p, [Path(f) for f in a.files], trust_new=a.trust_new)
        for d in done:
            print(
                f"Imported {d['hub']} ({d['school']['name']}), {d['period']['from']} to "
                f"{d['period']['until']}"
            )
        return 0
    n = sync.report(p, Path(a.out))
    print(f"Report: {a.out} ({n} classes)")
    return 0


def cmd_backup_key(p: Paths, a: argparse.Namespace) -> int:
    try:
        if a.action == "init":
            code, key = backup_crypto.init_key(p.home, force=a.force)
            print(
                "The school's backup key is made. Its recovery code is shown ONCE:\n\n"
                f"    {code}\n\n"
                "Write it on the backup-key card, seal it in the envelope and give it to the "
                "district hub. Without it, the USB backups cannot be opened on a new hub.\n"
                f"Key id: {key.key_id.hex()}"
            )
        elif a.action == "recover":
            if a.from_:
                _, _, salt, _ = backup_crypto.read_header(Path(a.from_))
            else:
                salt = bytes.fromhex(input("Salt (from `backup-key show` on the old hub): "))
            import getpass

            code = getpass.getpass("Recovery code (input hidden): ")
            key = backup_crypto.derive(code, salt)
            if a.from_:
                _, kid, _, _ = backup_crypto.read_header(Path(a.from_))
                if key.key_id != kid:
                    raise backup_crypto.BackupKeyError("That code does not open this backup.")
            backup_crypto.save_key(p.home, key)
            print(f"Backup key restored (key id {key.key_id.hex()}). Backups can now be restored.")
        else:
            key = backup_crypto.load_key(p.home)
            if key is None:
                print("No backup key: backups are NOT encrypted. Run: mashal-ops backup-key init")
                return 1
            print(f"Key id {key.key_id.hex()}, salt {key.salt.hex()}")
    except backup_crypto.BackupKeyError as exc:
        raise OpsError(str(exc)) from exc
    return 0


def cmd_disk_encryption(p: Paths, a: argparse.Namespace) -> int:
    if a.action in disk.CHOICES:
        disk.record_choice(p.home, a.action, a.note or "")
    print(f"School's choice: {disk.read_choice(p.home) or 'not recorded'}")
    print(f"Disk encryption now: {disk.status(p.data)}")
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="mashal-ops", description="Masha'l hub care.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup", help="back up to a USB stick")
    b.add_argument("--to", help="folder to write to (default: the one USB stick plugged in)")
    b.add_argument("--keep", type=int, default=10, help="backups to keep there (default 10)")
    b.add_argument(
        "--with-pupil-audio",
        action="store_true",
        help="also copy pupils' reading recordings (off by default)",
    )
    v = sub.add_parser("verify", help="check a backup file")
    v.add_argument("file")
    r = sub.add_parser("restore", help="replace the hub's data with a backup")
    r.add_argument("file")
    r.add_argument("--yes", action="store_true", help="do not ask to confirm")
    r.add_argument(
        "--allow-unencrypted",
        action="store_true",
        help="restore a plain backup on a hub that has a backup key (only your own old backups)",
    )
    rt = sub.add_parser("restore-test", help="prove the newest backup restores")
    rt.add_argument("--from", dest="from_", help="folder with backups (default data/backups)")
    rn = sub.add_parser("retention", help="data clean-up")
    rn.add_argument("--apply", action="store_true", help="delete (default: only report)")
    sub.add_parser("nightly", help="clean-up, local backup and restore test")
    h = sub.add_parser("health", help="health checks")
    h.add_argument("--json", action="store_true")
    h.add_argument("--serve", action="store_true")
    h.add_argument("--host", default="127.0.0.1")
    h.add_argument("--port", type=int, default=8090)
    u = sub.add_parser("update", help="signed offline updates")
    us = u.add_subparsers(dest="action", required=True)
    k = us.add_parser("keygen", help="(district hub) make a signing key")
    k.add_argument("--out", required=True)
    bu = us.add_parser("build", help="(district hub) build and sign an update")
    bu.add_argument("--source", required=True)
    bu.add_argument("--version", required=True)
    bu.add_argument("--key", required=True)
    bu.add_argument("--out", required=True)
    bu.add_argument("--notes", default="")
    f = us.add_parser("find", help="list updates on the USB stick")
    f.add_argument("--to")
    uv = us.add_parser("verify", help="check an update's signature")
    uv.add_argument("file")
    ui = us.add_parser("install", help="install a signed update")
    ui.add_argument("file")
    ui.add_argument("--yes", action="store_true")
    ui.add_argument("--allow-older", action="store_true")
    ur = us.add_parser("rollback", help="go back to the previous version")
    ur.add_argument("--with-data", action="store_true")
    ur.add_argument("--yes", action="store_true")
    t = sub.add_parser("tls", help="HTTPS with the hub's own certificate authority")
    ts = t.add_subparsers(dest="action", required=True)
    for name, text in (
        ("init", "make the authority and certificate"),
        ("renew", "a new hub certificate"),
        ("show", "show the fingerprint"),
    ):
        x = ts.add_parser(name, help=text)
        if name != "show":
            x.add_argument("--ip", action="append", help="the hub's address on the school Wi-Fi")
        if name == "init":
            x.add_argument(
                "--force",
                action="store_true",
                help="replace the authority (every tablet must be set up again)",
            )
    sv = sub.add_parser("serve", help="run the school website (HTTP, and HTTPS if set up)")
    sv.add_argument("--host", default="0.0.0.0")  # noqa: S104 - serves the school Wi-Fi
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--https-port", type=int, default=8443)
    sy = sub.add_parser("sync", help="anonymised class totals to the district by USB")
    ss = sy.add_subparsers(dest="action", required=True)
    ss.add_parser("key", help="show this hub's sync key and check code")
    se = ss.add_parser("export", help="(school hub) write class totals to the USB stick")
    se.add_argument("--to", help="folder to write to (default: the USB stick)")
    se.add_argument("--from", dest="from_", help="first day, YYYY-MM-DD (default: a year ago)")
    se.add_argument("--until", help="last day, YYYY-MM-DD (default: today)")
    si = ss.add_parser("import", help="(district hub) check and import school files")
    si.add_argument("files", nargs="+")
    si.add_argument(
        "--trust-new", action="store_true", help="register hubs seen for the first time"
    )
    sr = ss.add_parser("report", help="(district hub) one CSV of all imported classes")
    sr.add_argument("--out", required=True)
    bkey = sub.add_parser("backup-key", help="the school's key for encrypted backups")
    bkey.add_argument("action", choices=["init", "recover", "show"])
    bkey.add_argument("--from", dest="from_", help="(recover) a backup file the code must open")
    bkey.add_argument("--force", action="store_true", help="(init) replace an existing key")
    de = sub.add_parser("disk-encryption", help="the school's choice on full-disk encryption")
    de.add_argument("action", choices=["on", "off", "show"])
    de.add_argument("--note", help="who decided, for the record")
    return ap


COMMANDS = {
    "backup-key": cmd_backup_key,
    "disk-encryption": cmd_disk_encryption,
    "backup": cmd_backup,
    "verify": cmd_verify,
    "restore": cmd_restore,
    "restore-test": cmd_restore_test,
    "retention": cmd_retention,
    "nightly": cmd_nightly,
    "health": cmd_health,
    "update": cmd_update,
    "tls": cmd_tls,
    "serve": cmd_serve,
    "sync": cmd_sync,
}


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    try:
        return COMMANDS[a.cmd](paths(), a)
    except OpsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
