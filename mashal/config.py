"""Hub settings, read once from environment variables prefixed MASHAL_.

Every AI feature is off by default (docs/DESIGN.md: "Every AI feature is optional and stays off
until it passes its own test on the hub's hardware").
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from mashal import orthography


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("MASHAL_DATA_DIR", "./data")).resolve()
    )
    database_url: str = ""
    # Secret used to sign session cookies. A hub generates one on first start (see db.init).
    secret_key: str = field(default_factory=lambda: os.environ.get("MASHAL_SECRET_KEY", ""))
    ai_enabled: bool = field(default_factory=lambda: _flag("MASHAL_AI_ENABLED"))
    # House spelling, "peshawar" (default) or "afghan" (mashal/orthography.py).
    orthography: str = field(default_factory=orthography.current)

    def __post_init__(self) -> None:
        if not self.database_url:
            url = (
                os.environ.get("MASHAL_DATABASE_URL") or f"sqlite:///{self.data_dir / 'mashal.db'}"
            )
            object.__setattr__(self, "database_url", url)


def load_settings() -> Settings:
    return Settings()
