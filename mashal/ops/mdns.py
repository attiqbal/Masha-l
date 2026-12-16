"""Tell tablets on the school Wi-Fi where the hub is (mDNS / DNS-SD, "Bonjour").

The tablet app (tablet/android) looks for the service type ``_mashal._tcp`` and gets the
hub's address and ports from it, so nobody has to type an address on a tablet. The advert
carries no pupil data: only the hub's name, ports, software version and the first 16 hex
digits of its certificate authority's fingerprint (public; the operator still checks the full
fingerprint on the hub's label when setting up a tablet).

    python -m mashal.ops.mdns            advertise until stopped (run by the start-at-boot job)
    python -m mashal.ops.mdns --print    show the command it would run, and stop

macOS has Bonjour built in (``/usr/bin/dns-sd``). Linux hubs use Avahi
(``avahi-publish-service``, in the ``avahi-utils`` package).
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys

from mashal import __version__

from . import tls
from .config import OpsError, Paths, paths

SERVICE_TYPE = "_mashal._tcp"
TXT_VERSION = "1"


def txt_records(p: Paths, http_port: int, https_port: int, https: bool = True) -> dict[str, str]:
    """The advert's TXT records. Keys are short because cheap tablets cap the record size."""
    on = https and tls.enabled(p)
    txt = {
        "v": TXT_VERSION,
        "app": "mashal",
        "ver": __version__,
        "http": str(http_port),
        "path": "/",
    }
    if on:
        txt["https"] = str(https_port)
        txt["ca"] = tls.fingerprint(p).replace(":", "")[:16].lower()
    return txt


def instance_name(hostname: str | None = None) -> str:
    return f"Masha'l {tls.hub_names(hostname)[0]}"


def command(
    p: Paths,
    http_port: int = 8000,
    https_port: int = 8443,
    https: bool = True,
    system: str | None = None,
    hostname: str | None = None,
) -> list[str]:
    """The advertising command for this platform. It runs in the foreground until stopped."""
    system = system or platform.system()
    txt = [f"{k}={v}" for k, v in txt_records(p, http_port, https_port, https).items()]
    name = instance_name(hostname)
    # The service's own port is the one a tablet should open: HTTPS when the hub has it.
    port = https_port if any(t.startswith("https=") for t in txt) else http_port
    if system == "Darwin":
        return ["/usr/bin/dns-sd", "-R", name, SERVICE_TYPE, "local", str(port), *txt]
    exe = shutil.which("avahi-publish-service") or "avahi-publish-service"
    return [exe, name, SERVICE_TYPE, str(port), *txt]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mashal.ops.mdns", description=__doc__)
    ap.add_argument("--port", type=int, default=int(os.environ.get("MASHAL_PORT", "8000")))
    ap.add_argument(
        "--https-port", type=int, default=int(os.environ.get("MASHAL_HTTPS_PORT", "8443"))
    )
    ap.add_argument("--print", action="store_true", help="show the command and stop")
    a = ap.parse_args(argv)
    try:
        p = paths()
        cmd = command(p, a.port, a.https_port, https=os.environ.get("MASHAL_HTTPS", "1") != "0")
    except OpsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if a.print:
        print(" ".join(cmd))
        return 0
    if not shutil.which(cmd[0]):
        print(
            f"Error: {cmd[0]} is missing. On Linux install avahi-utils; macOS has dns-sd.",
            file=sys.stderr,
        )
        return 1
    os.execv(cmd[0] if os.path.isabs(cmd[0]) else shutil.which(cmd[0]), cmd)  # noqa: S606
    return 0  # not reached


if __name__ == "__main__":
    raise SystemExit(main())
