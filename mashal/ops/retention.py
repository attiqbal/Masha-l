"""Data-retention jobs: delete what the school no longer needs to keep, on a schedule.

The rules live in a JSON file (MASHAL_HOME/retention.json; defaults in DEFAULT_RULES below).
Two kinds of rule:

    {"kind": "rows",  "table": "...", "time_column": "...", "days": N, "where": "...",
     "id_column": "id", "ledger": true}
        delete rows older than N days (time_column holds UTC date-time text, as SQLAlchemy
        writes it) that also match
        the optional `where` condition
    {"kind": "files", "dir": "media/pupil_recordings", "days": N, "ledger": true}
        delete files under MASHAL_DATA_DIR/<dir> last changed more than N days ago

A rule whose table or folder does not exist yet is reported as "skipped" and is not an error,
so the job can ship before every part of the app does.

By default the job only REPORTS what it would delete. `--apply` deletes. Each deleted id or file
is written to the deletion ledger (ids and paths only, never names), and a restore replays the
ledger, so data deleted after a backup was taken does not come back with that backup.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .config import OpsError, Paths, now, write_state

LEDGER_KEEP_DAYS = 60  # longer than any backup is kept

# Proposed defaults. The periods are for the school and its advisory council to confirm
# (docs/RETENTION.md); change them in MASHAL_HOME/retention.json, not here.
DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "name": "pupil reading recordings",
        "kind": "files",
        "dir": "media/pupil_recordings",
        "days": 30,
        "ledger": True,
    },
    {
        "name": "AI call log",
        "kind": "rows",
        "table": "ai_calls",
        "time_column": "at",
        "days": 180,
        "ledger": False,
    },
    {
        "name": "help-desk question log",
        "kind": "rows",
        "table": "helpdesk_questions",
        "time_column": "at",
        "days": 180,
        "ledger": False,
    },
    {"name": "hub logs", "kind": "files", "dir": "logs", "days": 90, "ledger": False},
    {
        "name": "safety backups on the hub",
        "kind": "files",
        "dir": "backups",
        "days": 35,
        "ledger": False,
    },
]

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_rules(p: Paths) -> list[dict[str, Any]]:
    if p.retention_config.exists():
        try:
            rules = json.loads(p.retention_config.read_text())["rules"]
        except (ValueError, KeyError) as exc:
            raise OpsError(f"{p.retention_config} is not a valid retention file ({exc}).") from exc
    else:
        rules = DEFAULT_RULES
    for r in rules:
        if (
            r.get("kind") not in ("rows", "files")
            or not isinstance(r.get("days"), int)
            or r["days"] < 1
        ):
            raise OpsError(f"Bad retention rule: {r}")
        if r["kind"] == "rows":
            for key in ("table", "time_column", "id_column"):
                if key in r and not _IDENT.match(str(r[key])):
                    raise OpsError(f"Bad name in retention rule: {r[key]!r}")
            if ";" in r.get("where", ""):
                raise OpsError(f"A retention condition may not contain ';': {r['where']!r}")
        else:
            d = Path(r["dir"])
            if d.is_absolute() or ".." in d.parts:
                raise OpsError(f"A retention folder must be inside the data folder: {r['dir']}")
    return rules


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def _db_time(t: datetime) -> str:
    """A cutoff in the form SQLAlchemy stores dates in SQLite ("2026-12-15 19:24:00", UTC).
    Text comparison then orders correctly; an ISO value with a "T" is at most a day late."""
    return t.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def _has_columns(c: sqlite3.Connection, table: str, cols: list[str]) -> bool:
    found = {r[1] for r in c.execute(f'PRAGMA table_info("{table}")')}
    return bool(found) and all(col in found for col in cols)


def _rows_rule(
    c: sqlite3.Connection, r: dict, cutoff: datetime, apply: bool, ledger: list[dict]
) -> dict:
    table, tcol, idcol = r["table"], r["time_column"], r.get("id_column", "id")
    if not _has_columns(c, table, [tcol, idcol]):
        return {"status": "skipped", "reason": f"no table {table} with {tcol} and {idcol}"}
    cond = f'"{tcol}" < ?' + (f" AND ({r['where']})" if r.get("where") else "")
    ids = [
        row[0]
        for row in c.execute(f'SELECT "{idcol}" FROM "{table}" WHERE {cond}', (_db_time(cutoff),))  # noqa: S608 - names checked; condition from the root-owned rules file
    ]
    if apply and ids:
        c.execute(f'DELETE FROM "{table}" WHERE {cond}', (_db_time(cutoff),))  # noqa: S608
        if r.get("ledger"):
            at = _iso(now())
            ledger.extend({"at": at, "table": table, "id_column": idcol, "id": i} for i in ids)
    return {"status": "deleted" if apply else "would_delete", "count": len(ids)}


def _files_rule(p: Paths, r: dict, cutoff: datetime, apply: bool, ledger: list[dict]) -> dict:
    folder = p.data / r["dir"]
    if not folder.is_dir():
        return {"status": "skipped", "reason": f"no folder {r['dir']}"}
    limit = cutoff.timestamp()
    old = [
        f
        for f in folder.rglob("*")
        if f.is_file() and not f.is_symlink() and f.stat().st_mtime < limit
    ]
    if apply:
        at = _iso(now())
        for f in old:
            f.unlink()
            if r.get("ledger"):
                ledger.append({"at": at, "file": f.relative_to(p.data).as_posix()})
    return {"status": "deleted" if apply else "would_delete", "count": len(old)}


def run(p: Paths, apply: bool = False, at: datetime | None = None) -> dict[str, Any]:
    t = at or now()
    rules = load_rules(p)
    report: dict[str, Any] = {"mode": "apply" if apply else "report_only", "rules": {}}
    ledger: list[dict] = []
    conn = sqlite3.connect(p.db) if p.db.exists() else None
    try:
        for r in rules:
            name = r.get("name") or r.get("table") or r.get("dir")
            cutoff = t - timedelta(days=r["days"])
            try:
                if r["kind"] == "rows":
                    if conn is None:
                        out = {"status": "skipped", "reason": "no database"}
                    else:
                        with conn:  # one transaction per rule
                            out = _rows_rule(conn, r, cutoff, apply, ledger)
                else:
                    out = _files_rule(p, r, cutoff, apply, ledger)
            except (sqlite3.Error, OSError) as exc:  # one failed rule does not stop the others
                out = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
            report["rules"][name] = out
    finally:
        if conn is not None:
            conn.close()
    if ledger:
        p.state.mkdir(parents=True, exist_ok=True)
        with p.ledger.open("a") as f:
            for e in ledger:
                f.write(json.dumps(e, sort_keys=True) + "\n")
    _trim_ledger(p, t)
    ok = all(v["status"] != "error" for v in report["rules"].values())
    write_state(p, "retention", {"ok": ok, **report})
    report["ok"] = ok
    return report


def _trim_ledger(p: Paths, t: datetime) -> None:
    if not p.ledger.exists():
        return
    cutoff = _iso(t - timedelta(days=LEDGER_KEEP_DAYS))
    keep = [
        line
        for line in p.ledger.read_text().splitlines()
        if line.strip() and json.loads(line).get("at", "") >= cutoff
    ]
    p.ledger.write_text("".join(x + "\n" for x in keep))


def replay(p: Paths) -> int:
    """After a restore: delete again everything in the ledger. Returns how many were found."""
    if not p.ledger.exists():
        return 0
    entries = [json.loads(x) for x in p.ledger.read_text().splitlines() if x.strip()]
    n = 0
    conn = sqlite3.connect(p.db) if p.db.exists() else None
    try:
        for e in entries:
            if "file" in e:
                # The ledger comes back with a restored backup, so treat it as untrusted: an
                # absolute path or a link must never let it delete outside the data folder.
                rel = Path(str(e["file"]))
                f = p.data / rel
                inside = (
                    not rel.is_absolute()
                    and ".." not in rel.parts
                    and p.data.resolve() in f.resolve().parents
                )
                if inside and f.is_file() and not f.is_symlink():
                    f.unlink()
                    n += 1
            elif (
                conn is not None
                and _IDENT.match(e.get("table", ""))
                and _IDENT.match(e.get("id_column", ""))
                and _has_columns(conn, e["table"], [e["id_column"]])
            ):
                with conn:
                    cur = conn.execute(
                        f'DELETE FROM "{e["table"]}" WHERE "{e["id_column"]}" = ?',  # noqa: S608
                        (e["id"],),
                    )
                n += cur.rowcount
    finally:
        if conn is not None:
            conn.close()
    return n
