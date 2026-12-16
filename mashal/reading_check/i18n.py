"""Translations for the reading-check teacher pages.

Templates call ``t("English text", name=value)``. The English text is the key, and
``{name}`` placeholders are filled in after translation. Each locale lives in
``locales/<lang>.json`` as::

    {"English text": {"text": "translation", "status": "draft" | "reviewed"}}

Pashto strings are drafts until a Pashto-speaking teacher reviews them: change the entry's
status to "reviewed" once a teacher has checked it. Draft strings are still shown, so pages
work in Pashto now, and /reading-check/translations lists what is still to review.
A key missing from a locale falls back to English, so a page never breaks.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"
DEFAULT_LANG = "en"
LANGS = {"en": ("English", "ltr"), "ps": ("پښتو", "rtl")}
COOKIE = "mashal_rc_lang"
# Locale files by language code: a fixed table, so a code from a request never becomes a path.
LOCALE_FILES = {"ps": "ps.json"}


@lru_cache
def catalogue(lang: str) -> dict[str, dict[str, str]]:
    filename = LOCALE_FILES.get(lang)
    if filename is None:
        return {}
    path = LOCALES_DIR / filename
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def translate(lang: str, msgid: str, **kw: object) -> str:
    entry = catalogue(lang).get(msgid)
    text = entry["text"] if entry and entry.get("text") else msgid
    return text.format(**kw) if kw else text


def pick_lang(query: str | None, cookie: str | None) -> str:
    for candidate in (query, cookie):
        if candidate in LANGS:
            return candidate
    return DEFAULT_LANG


def direction(lang: str) -> str:
    return LANGS[lang][1]


def source_strings() -> list[str]:
    """Every English string the pages use: the English catalogue is the list of keys."""
    return list(json.loads((LOCALES_DIR / "en.json").read_text(encoding="utf-8")))


def review_rows(lang: str) -> list[dict[str, str]]:
    cat = catalogue(lang)
    rows = []
    for msgid in source_strings():
        entry = cat.get(msgid) or {}
        rows.append({"en": msgid, lang: entry.get("text", ""), "status": entry.get("status", "")})
    return rows
