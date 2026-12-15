import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from mashal.ops import retention
from mashal.ops.config import OpsError

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def iso(days_ago):
    return (NOW - timedelta(days=days_ago)).isoformat(timespec="seconds")


@pytest.fixture
def drafts(hub):
    c = sqlite3.connect(hub.db)
    c.execute("CREATE TABLE ai_drafts (id INTEGER PRIMARY KEY, state TEXT, created_at TEXT)")
    c.executemany(
        "INSERT INTO ai_drafts (state, created_at) VALUES (?, ?)",
        [("rejected", iso(100)), ("rejected", iso(10)), ("draft", iso(200))],
    )
    c.commit()
    c.close()
    old = hub.media / "pupil_recordings" / "r1.wav"
    t = (NOW - timedelta(days=40)).timestamp()
    os.utime(old, (t, t))
    (hub.media / "pupil_recordings" / "r2.wav").write_bytes(b"new")
    os.utime(hub.media / "pupil_recordings" / "r2.wav", (NOW.timestamp(),) * 2)
    return hub


def count(p, table):
    c = sqlite3.connect(p.db)
    try:
        return c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
    finally:
        c.close()


def test_report_only_by_default(drafts):
    rep = retention.run(drafts, at=NOW)
    assert rep["mode"] == "report_only"
    assert rep["rules"]["rejected AI drafts"] == {"status": "would_delete", "count": 1}
    assert rep["rules"]["pupil reading recordings"]["count"] == 1
    assert count(drafts, "ai_drafts") == 3
    assert (drafts.media / "pupil_recordings" / "r1.wav").exists()


def test_apply_deletes_and_writes_ledger(drafts):
    rep = retention.run(drafts, apply=True, at=NOW)
    assert rep["ok"]
    assert count(drafts, "ai_drafts") == 2
    assert not (drafts.media / "pupil_recordings" / "r1.wav").exists()
    assert (drafts.media / "pupil_recordings" / "r2.wav").exists()
    entries = [json.loads(x) for x in drafts.ledger.read_text().splitlines()]
    assert any(e.get("table") == "ai_drafts" and e["id"] == 1 for e in entries)
    assert any(e.get("file") == "media/pupil_recordings/r1.wav" for e in entries)
    assert not any("name" in e for e in entries)


def test_missing_tables_are_skipped_not_errors(hub):
    rep = retention.run(hub, apply=True, at=NOW)
    assert rep["ok"]
    assert rep["rules"]["AI call log"]["status"] == "skipped"


def test_rules_from_file_are_validated(hub):
    hub.home.mkdir(parents=True, exist_ok=True)
    hub.retention_config.write_text(
        json.dumps(
            {
                "rules": [
                    {
                        "kind": "rows",
                        "table": "x; DROP TABLE passages",
                        "time_column": "t",
                        "days": 1,
                    }
                ]
            }
        )
    )
    with pytest.raises(OpsError):
        retention.run(hub)
    hub.retention_config.write_text(
        json.dumps({"rules": [{"kind": "files", "dir": "../../etc", "days": 1}]})
    )
    with pytest.raises(OpsError):
        retention.run(hub)
