"""Find the USB stick, so an operator can type `mashal-ops backup` and nothing else."""

from __future__ import annotations

import os
import platform
from pathlib import Path

from .config import OpsError


def mounted_sticks() -> list[Path]:
    if platform.system() == "Darwin":
        roots = [Path("/Volumes")]
        skip = {"Macintosh HD", "Macintosh HD - Data", "Recovery", "Preboot"}
    else:
        user = os.environ.get("SUDO_USER") or os.environ.get("USER") or ""
        roots = [Path("/media") / user, Path("/run/media") / user, Path("/media")]
        skip = set()
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for d in sorted(root.iterdir()):
            if (
                d.is_dir()
                and not d.is_symlink()
                and d.name not in skip
                and os.access(d, os.W_OK)
                and d not in found
                and d.resolve() != Path("/")
            ):
                found.append(d)
    return found


def pick(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    sticks = mounted_sticks()
    if not sticks:
        raise OpsError("No USB stick found. Plug one in, or give the folder with --to.")
    if len(sticks) > 1:
        names = ", ".join(str(s) for s in sticks)
        raise OpsError(f"More than one USB stick is plugged in ({names}). Say which with --to.")
    return sticks[0]
