"""Where things live on a hub. Every path can be changed with an environment variable, so the
tests (and a Linux hub) can point the tools somewhere else.

    MASHAL_HOME          install root: releases/, current -> releases/<version>, keys/
                         (default /usr/local/mashal on a Mac, /opt/mashal on Linux)
    MASHAL_DATA_DIR      the school's data: mashal.db, media/, state/, logs/, backups/
                         (the same variable the app reads; default ./data)
    MASHAL_DATABASE_URL  only if the database is not data/mashal.db (sqlite:///path)
"""

from __future__ import annotations

import json
import os
import platform
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def default_home() -> Path:
    return Path("/usr/local/mashal") if platform.system() == "Darwin" else Path("/opt/mashal")


@dataclass(frozen=True)
class Paths:
    home: Path
    data: Path
    db: Path

    @property
    def media(self) -> Path:
        return self.data / "media"

    @property
    def state(self) -> Path:
        return self.data / "state"

    @property
    def logs(self) -> Path:
        return self.data / "logs"

    @property
    def local_backups(self) -> Path:
        return self.data / "backups"

    @property
    def ledger(self) -> Path:
        """Ids (never names) of records the retention job deleted. A restore replays it."""
        return self.state / "deletions.jsonl"

    @property
    def releases(self) -> Path:
        return self.home / "releases"

    @property
    def current(self) -> Path:
        return self.home / "current"

    @property
    def keys(self) -> Path:
        """Trusted public keys of district hubs (*.pub, hex). Updates must be signed by one."""
        return self.home / "keys"

    @property
    def tls(self) -> Path:
        """The hub's own certificate authority and HTTPS certificate (ops/tls.py)."""
        return self.home / "tls"

    @property
    def retention_config(self) -> Path:
        return self.home / "retention.json"


def paths(env: dict[str, str] | None = None) -> Paths:
    env = dict(os.environ) if env is None else env
    home = Path(env.get("MASHAL_HOME") or default_home())
    data = Path(env.get("MASHAL_DATA_DIR") or "./data").resolve()
    url = env.get("MASHAL_DATABASE_URL", "")
    if url and not url.startswith("sqlite:///"):
        raise OpsError("The hub tools only work with the SQLite database (sqlite:///...).")
    db = Path(url.removeprefix("sqlite:///")) if url else data / "mashal.db"
    return Paths(home, data, db)


def paths_from_settings(settings: Any, env: dict[str, str] | None = None) -> Paths:
    """The same paths, for code running inside the app (mashal.config.Settings)."""
    env = dict(os.environ) if env is None else env
    env["MASHAL_DATA_DIR"] = str(settings.data_dir)
    env["MASHAL_DATABASE_URL"] = settings.database_url
    return paths(env)


def now() -> datetime:
    return datetime.now(UTC)


def stamp(t: datetime | None = None) -> str:
    return (t or now()).strftime("%Y%m%d-%H%M%S")


def write_state(p: Paths, name: str, record: dict[str, Any]) -> None:
    """Record the outcome of a job (backup, restore test, update...) for the health page."""
    p.state.mkdir(parents=True, exist_ok=True)
    record = {"at": now().isoformat(timespec="seconds"), **record}
    tmp = p.state / f".{name}.json.tmp"
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False))
    tmp.replace(p.state / f"{name}.json")


def read_state(p: Paths, name: str) -> dict[str, Any] | None:
    f = p.state / f"{name}.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


class OpsError(RuntimeError):
    """A failure the operator should see as one plain sentence."""
