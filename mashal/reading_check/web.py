"""Shared helpers for the reading-check pages: language, page context, 404s."""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse

from mashal.web import templates

from . import i18n
from .comprehension import LEVEL_LABELS as COMP_LEVEL_LABELS
from .levelling import LEVEL_RULES_VERSION
from .scoring import BAND_LABELS, BANDS, CHECK_SECONDS, RULES_VERSION

PAGE = {
    "BAND_LABELS": BAND_LABELS,
    "BANDS": BANDS,
    "RULES_VERSION": RULES_VERSION,
    "CHECK_SECONDS": CHECK_SECONDS,
    "ROUND_LABELS": {"baseline": "Baseline", "midline": "Mid-point", "endline": "Endline"},
    "COMP_LABELS": COMP_LEVEL_LABELS,
    "RULES_LEVEL": LEVEL_RULES_VERSION,
    "LANGS": {code: name for code, (name, _) in i18n.LANGS.items()},
}


def page_lang(request: Request) -> str:
    return i18n.pick_lang(request.query_params.get("lang"), request.cookies.get(i18n.COOKIE))


def _page(request: Request, name: str, **ctx) -> HTMLResponse:
    lang = page_lang(request)
    direction = i18n.direction(lang)

    def t(msgid: str, **kw: object) -> str:
        return i18n.translate(lang, msgid, **kw)

    return templates.TemplateResponse(
        request,
        f"reading_check/{name}",
        {
            **PAGE,
            "lang": lang,
            "dir": direction,
            "t": t,
            "back": "→" if direction == "rtl" else "←",
            "band_labels_t": {b: t(label) for b, label in BAND_LABELS.items()},
            **ctx,
        },
    )


def _or_404(row, what: str):
    if row is None:
        raise HTTPException(404, f"{what} not found")
    return row
