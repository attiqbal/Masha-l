"""Shared web assets: base templates and static files (right-to-left first)."""

import os
import re
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

WEB_DIR = Path(__file__).parent
STATIC_DIR = WEB_DIR / "static"
TEMPLATES_DIR = WEB_DIR / "templates"

# Times are stored in UTC. Teachers see them in the hub's own time zone: Pakistan by default,
# set MASHAL_TIMEZONE (an IANA name such as "Asia/Kabul") for a hub elsewhere.
DEFAULT_TIMEZONE = "Asia/Karachi"
_PAKISTAN = timezone(timedelta(hours=5), "PKT")  # no daylight saving since 2009


def hub_timezone() -> tzinfo:
    name = os.environ.get("MASHAL_TIMEZONE", "").strip() or DEFAULT_TIMEZONE
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        # A machine without time zone data: Pakistan's fixed offset, or UTC for anything else.
        return _PAKISTAN if name == DEFAULT_TIMEZONE else UTC


def local(value: datetime | date | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Jinja filter: a stored time, shown in the hub's time zone. Naive times are UTC."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(hub_timezone())
    return value.strftime(fmt)


_MAP_PICTURE = re.compile(r"/static/subjects/[a-z_]+/maps/[a-z0-9_-]+\.svg")


@cache
def inline_map(url: str) -> Markup | None:
    """A bundled map picture as inline SVG, or None.

    The maps are coloured by the page's stylesheet (geo.css), which an <img> never sees, so a
    map shown with <img> draws all black. Only files under static/subjects/<key>/maps/ count.
    """
    if not _MAP_PICTURE.fullmatch(url or ""):
        return None
    path = (STATIC_DIR / url.removeprefix("/static/")).resolve()
    if not path.is_relative_to(STATIC_DIR.resolve()) or not path.is_file():
        return None
    return Markup(path.read_text(encoding="utf-8"))  # noqa: S704 - our own bundled file


templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.filters["local"] = local
templates.env.globals["inline_map"] = inline_map
