"""The hub's health page: one screen an operator can read in a minute.

    python -m mashal_ops health            print the checks
    python -m mashal_ops health --json     the same as JSON (for the app or a script)
    python -m mashal_ops health --serve    a small web page on http://127.0.0.1:8090/

The app can also call `report()` and `render_html()` and show the page itself. Each check is
"ok", "warn", "fail" or "unknown", with one plain sentence that says what to do.
"""

from __future__ import annotations

import html
import json
import shutil
import sqlite3
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from mashal.security import backup_crypto, disk

from .config import OpsError, Paths, now, read_state
from .update import current_version

ORDER = {"ok": 0, "unknown": 1, "warn": 2, "fail": 3}
GB = 1 << 30


def _check(name: str, status: str, message: str, **detail: Any) -> dict[str, Any]:
    return {"name": name, "status": status, "message": message, **detail}


def _age_days(state: dict | None, t: datetime) -> float | None:
    if not state or "at" not in state:
        return None
    try:
        return (t - datetime.fromisoformat(state["at"])).total_seconds() / 86400
    except ValueError:
        return None


def check_disk(p: Paths) -> dict:
    target = p.data if p.data.exists() else p.data.parent
    try:
        free = shutil.disk_usage(target).free
    except OSError:
        return _check("Disk space", "unknown", f"Cannot read the disk at {target}.")
    msg = f"{free / GB:.1f} GB free."
    if free < 2 * GB:
        return _check(
            "Disk space", "fail", msg + " Almost full: call the district hub.", free_bytes=free
        )
    if free < 10 * GB:
        return _check("Disk space", "warn", msg + " Getting full.", free_bytes=free)
    return _check("Disk space", "ok", msg, free_bytes=free)


def check_database(p: Paths) -> dict:
    if not p.db.exists():
        return _check("Database", "fail", "The database file is missing. Restore a backup.")
    try:
        c = sqlite3.connect(f"file:{p.db}?mode=ro", uri=True, timeout=5)
        try:
            row = c.execute("PRAGMA quick_check").fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return _check(
            "Database",
            "fail",
            "The database cannot be opened. Run `mashal-ops verify` for details.",
        )
    size = p.db.stat().st_size
    if not row or row[0] != "ok":
        return _check(
            "Database", "fail", "The database failed its check. Stop the app and restore a backup."
        )
    return _check("Database", "ok", f"Checked, {size / (1 << 20):.1f} MB.", bytes=size)


def check_backup(p: Paths, t: datetime) -> dict:
    s = read_state(p, "backup")  # only backups to a USB stick count here, not the nightly one
    age = _age_days(s, t)
    if age is None:
        return _check("USB backup", "fail", "No backup has been taken yet. Take one today.")
    msg = f"Last backup {age:.0f} days ago."
    if age > 14:
        return _check("USB backup", "fail", msg + " Take a backup today.", age_days=age)
    if age > 7:
        return _check("USB backup", "warn", msg + " A weekly backup is due.", age_days=age)
    return _check("USB backup", "ok", msg, age_days=age)


def check_restore_test(p: Paths, t: datetime) -> dict:
    s = read_state(p, "restore_test")
    age = _age_days(s, t)
    if age is None:
        return _check("Restore test", "warn", "No restore test yet. Run one this month.")
    if not s.get("ok"):
        return _check(
            "Restore test",
            "fail",
            f"The last restore test failed: {s.get('error', 'unknown error')}.",
        )
    msg = f"Last passed {age:.0f} days ago."
    if age > 35:
        return _check("Restore test", "warn", msg + " Run the monthly test.", age_days=age)
    return _check("Restore test", "ok", msg, age_days=age)


def check_retention(p: Paths, t: datetime) -> dict:
    s = read_state(p, "retention")
    age = _age_days(s, t)
    if age is None:
        return _check("Data clean-up", "warn", "The nightly clean-up has not run yet.")
    if not s.get("ok"):
        return _check("Data clean-up", "fail", "The last clean-up had an error. See the log.")
    mode = "" if s.get("mode") == "apply" else " (report only: nothing is deleted yet)"
    if age > 3:
        return _check("Data clean-up", "warn", f"Last ran {age:.0f} days ago{mode}.")
    return _check("Data clean-up", "ok", f"Ran {age * 24:.0f} hours ago{mode}.")


def check_clock(p: Paths, t: datetime) -> dict:
    """An offline hub can lose the time. A wrong clock breaks retention and backup dates."""
    latest = None
    for name in ("backup", "restore_test", "retention", "update", "restore"):
        s = read_state(p, name)
        if s and "at" in s:
            try:
                when = datetime.fromisoformat(s["at"])
            except ValueError:
                continue
            latest = when if latest is None or when > latest else latest
    if t.year < 2026 or (latest and t < latest):
        return _check("Clock", "fail", "The hub's clock looks wrong. Set the date and time.")
    from mashal.web import local

    # Shown in the school's own time, so an operator can compare it with a wall clock.
    return _check("Clock", "ok", f"{local(t)} school time ({t:%H:%M} UTC).")


def check_version(p: Paths) -> dict:
    v = current_version(p)
    s = read_state(p, "update") or {}
    if v is None:
        return _check("Software", "unknown", "No installed release found.")
    extra = " (rolled back)" if s.get("rolled_back") else ""
    return _check("Software", "ok", f"Version {v}{extra}.", version=v)


def check_ai(p: Paths) -> dict:
    s = read_state(p, "ai")
    if not s or not s.get("enabled"):
        return _check("AI", "ok", "Off. Everything works without it.", enabled=False)
    if s.get("breaker_open"):
        return _check(
            "AI",
            "warn",
            "On, but paused after errors. Teachers write by hand until it recovers.",
            enabled=True,
        )
    return _check(
        "AI", "ok", f"On: {', '.join(s.get('features', [])) or 'no features'}.", enabled=True
    )


def check_https(p: Paths, t: datetime) -> dict:
    from . import tls

    if not tls.enabled(p):
        return _check("HTTPS", "ok", "Not set up (optional). Pages still work over Wi-Fi.")
    try:
        ends = datetime.fromisoformat(tls.info(p)["server_expires"])
    except (OSError, ValueError, KeyError, OpsError):
        return _check("HTTPS", "fail", "The hub certificate cannot be read. Run: tls renew")
    days = (ends - t).total_seconds() / 86400
    if days < 0:
        return _check("HTTPS", "fail", "The hub certificate has expired. Run: tls renew")
    if days < 30:
        return _check(
            "HTTPS", "warn", f"The hub certificate ends in {days:.0f} days. Run: tls renew"
        )
    return _check("HTTPS", "ok", f"On. Certificate valid until {ends:%Y-%m-%d}.")


def check_disk_encryption(p: Paths, state: str | None = None) -> dict:
    name = "Disk encryption"
    state = state or disk.status(p.data)
    choice = disk.read_choice(p.home)
    if state == "on":
        return _check(name, "ok", "The disk is encrypted: a stolen hub gives nothing away.")
    if state == "unknown":
        return _check(name, "unknown", "Cannot tell whether the disk is encrypted.")
    if choice == "off":
        return _check(
            name,
            "warn",
            "The school chose to run without disk encryption: if the hub is stolen, pupils' "
            "records can be read. Keep it in the locked cabinet.",
        )
    return _check(
        name,
        "fail",
        "The disk is not encrypted. Turn on FileVault (docs/security/THREAT_MODEL.md) or "
        "record the school's choice with the installer.",
    )


def check_backup_encryption(p: Paths) -> dict:
    name = "Backup encryption"
    try:
        key = backup_crypto.load_key(p.home)
    except (OSError, ValueError):
        return _check(name, "fail", "The backup key is damaged. Call the district hub.")
    if key is None:
        return _check(
            name,
            "warn",
            "Backups are not encrypted: a lost USB stick gives away pupils' records. "
            "Run: sudo mashal-ops backup-key init",
        )
    return _check(name, "ok", "Backups are encrypted with the school's key.")


def check_app(url: str | None) -> dict:
    if not url:
        return _check("App", "unknown", "Not checked (MASHAL_APP_URL is not set).")
    try:
        with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310 - local URL from config
            ok = 200 <= r.status < 400
    except OSError:
        ok = False
    if ok:
        return _check("App", "ok", "The school website answers.")
    return _check("App", "fail", "The school website does not answer. Restart the hub.")


def report(
    p: Paths, app_url: str | None = None, at: datetime | None = None, in_app: bool = False
) -> dict:
    """All checks. in_app: called by the running app itself, so the app is known to answer."""
    t = at or now()
    app = _check("App", "ok", "The school website answers.") if in_app else check_app(app_url)
    checks = [
        app,
        check_database(p),
        check_disk(p),
        check_backup(p, t),
        check_restore_test(p, t),
        check_retention(p, t),
        check_clock(p, t),
        check_version(p),
        check_https(p, t),
        check_ai(p),
        check_disk_encryption(p),
        check_backup_encryption(p),
    ]
    known = [c["status"] for c in checks if c["status"] != "unknown"]
    worst = max(known, key=ORDER.__getitem__) if known else "unknown"
    return {"status": worst, "at": t.isoformat(timespec="seconds"), "checks": checks}


_COLOURS = {"ok": "#1b7f3b", "warn": "#a86b00", "fail": "#b3261e", "unknown": "#5f6368"}
_WORDS = {"ok": "OK", "warn": "Check soon", "fail": "Act now", "unknown": "Not known"}


def render_html(rep: dict) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(c['name'])}</td>"
        f'<td><span class="b" style="background:{_COLOURS[c["status"]]}">'
        f"{_WORDS[c['status']]}</span></td><td>{html.escape(c['message'])}</td></tr>"
        for c in rep["checks"]
    )
    top = rep["status"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="60"><title>Masha'l hub health</title>
<style>body{{font:16px/1.45 system-ui,sans-serif;margin:1.5rem;max-width:56rem;color:#1f1f1f}}
table{{border-collapse:collapse;width:100%}}td{{padding:.55rem .5rem;border-bottom:1px solid #ddd;
vertical-align:top}}.b{{color:#fff;border-radius:.3rem;padding:.1rem .5rem;white-space:nowrap}}
h1{{font-size:1.4rem}}</style></head><body>
<h1>Hub health: <span class="b" style="background:{_COLOURS[top]}">{_WORDS[top]}</span></h1>
<p>Checked {html.escape(rep["at"])}. This page refreshes every minute.</p>
<table>{rows}</table></body></html>"""


def serve(p: Paths, host: str = "127.0.0.1", port: int = 8090, app_url: str | None = None) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            rep = report(p, app_url)
            if self.path.startswith("/health.json"):
                body, ctype = json.dumps(rep).encode(), "application/json"
            elif self.path in ("/", "/health"):
                body, ctype = render_html(rep).encode(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            pass

    ThreadingHTTPServer((host, port), Handler).serve_forever()


def text(rep: dict) -> str:
    lines = [f"Hub health: {_WORDS[rep['status']]}"]
    lines += [f"  [{_WORDS[c['status']]:>10}] {c['name']}: {c['message']}" for c in rep["checks"]]
    return "\n".join(lines)


__all__ = ["report", "render_html", "serve", "text", "Path"]
