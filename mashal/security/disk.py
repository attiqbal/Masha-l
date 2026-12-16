"""Is the hub's disk encrypted, and what did the school choose?

Each school decides at install whether to turn on full-disk encryption (FileVault on a Mac,
LUKS on Linux). With it on, a stolen hub gives away nothing, but after a power cut long enough to
empty the battery someone must type the hub's password before the school website comes back.
The installer records the choice in MASHAL_HOME/disk-encryption.json; the health page compares
it with what the disk really is.
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess  # noqa: S404 - fixed commands, no user input
from datetime import UTC, datetime
from pathlib import Path

CHOICE_FILE = "disk-encryption.json"
CHOICES = ("on", "off")


def choice_path(home: Path) -> Path:
    return Path(home) / CHOICE_FILE


def record_choice(home: Path, choice: str, note: str = "") -> None:
    if choice not in CHOICES:
        raise ValueError(f"choice must be one of {CHOICES}")
    path = choice_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"choice": choice, "at": datetime.now(UTC).isoformat(timespec="seconds"), "note": note}
        )
    )


def read_choice(home: Path) -> str | None:
    try:
        return json.loads(choice_path(home).read_text()).get("choice")
    except (OSError, ValueError):
        return None


def _run(args: list[str]) -> str | None:
    if not shutil.which(args[0]):
        return None
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=10, check=False)  # noqa: S603
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout


def status(data_dir: Path) -> str:
    """'on', 'off' or 'unknown' for the disk that holds the school's data."""
    system = platform.system()
    if system == "Darwin":
        out = _run(["fdesetup", "status"])
        if out is None:
            return "unknown"
        if "FileVault is On" in out:
            return "on"
        if "FileVault is Off" in out:
            return "off"
        return "unknown"
    if system == "Linux":
        target = data_dir if Path(data_dir).exists() else Path(data_dir).parent
        source = (_run(["findmnt", "-no", "SOURCE", "--target", str(target)]) or "").strip()
        if not source:
            return "unknown"
        types = _run(["lsblk", "-s", "-no", "TYPE", source])
        if types is None:
            return "unknown"
        return "on" if "crypt" in types.split() else "off"
    return "unknown"
