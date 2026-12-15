import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from mashal.ops import retention
from mashal.ops.config import OpsError

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def db_time(days_ago):
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S.%f")


@pytest.fixture
def old_data(hub):
    c = sqlite3.connect(hub.db)
    c.execute("CREATE TABLE ai_calls (id INTEGER PRIMARY KEY, at DATETIME, ok BOOLEAN)")
    c.executemany(
        "INSERT INTO ai_calls (at, ok) VALUES (?, ?)",
        [(db_time(200), 1), (db_time(181), 0), (db_time(179), 1)],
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


def test_report_only_by_default(old_data):
    rep = retention.run(old_data, at=NOW)
    assert rep["mode"] == "report_only"
    assert rep["rules"]["AI call log"] == {"status": "would_delete", "count": 2}
    assert rep["rules"]["pupil reading recordings"]["count"] == 1
    assert count(old_data, "ai_calls") == 3
    assert (old_data.media / "pupil_recordings" / "r1.wav").exists()


def test_apply_deletes_and_writes_ledger(old_data):
    rep = retention.run(old_data, apply=True, at=NOW)
    assert rep["ok"]
    assert count(old_data, "ai_calls") == 1
    assert not (old_data.media / "pupil_recordings" / "r1.wav").exists()
    assert (old_data.media / "pupil_recordings" / "r2.wav").exists()
    entries = [json.loads(x) for x in old_data.ledger.read_text().splitlines()]
    assert entries == [
        {"at": entries[0]["at"], "file": "media/pupil_recordings/r1.wav"}
    ]  # the call log is not in the ledger: it holds nothing personal


def test_rules_file_with_condition_and_ledger(old_data):
    old_data.home.mkdir(parents=True, exist_ok=True)
    old_data.retention_config.write_text(
        json.dumps(
            {
                "rules": [
                    {
                        "name": "failed calls",
                        "kind": "rows",
                        "table": "ai_calls",
                        "time_column": "at",
                        "days": 30,
                        "where": "ok = 0",
                        "ledger": True,
                    }
                ]
            }
        )
    )
    retention.run(old_data, apply=True, at=NOW)
    assert count(old_data, "ai_calls") == 2
    (entry,) = [json.loads(x) for x in old_data.ledger.read_text().splitlines()]
    assert (entry["table"], entry["id"]) == ("ai_calls", 2)
    assert retention.replay(old_data) == 0  # already gone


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
