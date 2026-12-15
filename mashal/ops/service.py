"""Stop and start the hub's app around a restore or an update.

macOS hubs run the app under launchd (org.mashal.hub); Linux hubs under systemd (mashal.service).
ops/install.sh sets both up. MASHAL_SERVICE_CONTROL=none turns this off (tests, or a hub where
the operator stops the app by hand).
"""

from __future__ import annotations

import os
import platform
import subprocess

LAUNCHD_LABEL = "org.mashal.hub"
LAUNCHD_PLIST = f"/Library/LaunchDaemons/{LAUNCHD_LABEL}.plist"
SYSTEMD_UNIT = "mashal.service"


def _enabled() -> bool:
    return os.environ.get("MASHAL_SERVICE_CONTROL", "auto") != "none"


def _run(cmd: list[str]) -> bool:
    try:
        return subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0  # noqa: S603
    except (OSError, subprocess.TimeoutExpired):
        return False


def stop() -> bool:
    if not _enabled():
        return True
    if platform.system() == "Darwin":
        return _run(["/bin/launchctl", "bootout", f"system/{LAUNCHD_LABEL}"])
    return _run(["systemctl", "stop", SYSTEMD_UNIT])  # noqa: S607


def start() -> bool:
    if not _enabled():
        return True
    if platform.system() == "Darwin":
        return _run(["/bin/launchctl", "bootstrap", "system", LAUNCHD_PLIST])
    return _run(["systemctl", "start", SYSTEMD_UNIT])  # noqa: S607
