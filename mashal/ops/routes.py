"""The operator's health page inside the app: /ops/health (page) and /ops/health.json.

It shows hub state only (disk, database, backups, updates, AI), never pupil data.
"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from mashal.ops import health
from mashal.ops.config import paths_from_settings
from mashal.web import templates

router = APIRouter(prefix="/ops", tags=["ops"])

_WORDS = {"ok": "OK", "warn": "Check soon", "fail": "Act now", "unknown": "Not known"}


def _report(request: Request) -> dict:
    return health.report(paths_from_settings(request.app.state.settings), in_app=True)


@router.get("/health", response_class=HTMLResponse)
def health_page(request: Request) -> HTMLResponse:
    rep = _report(request)
    return templates.TemplateResponse(
        request, "ops_health.html", {"rep": rep, "words": _WORDS, "lang": "en", "dir": "ltr"}
    )


@router.get("/health.json")
def health_json(request: Request) -> dict:
    return _report(request)
