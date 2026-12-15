"""The operator's health page inside the app: /ops/health (page) and /ops/health.json.

It shows hub state only (disk, database, backups, updates, AI), never pupil data.
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from mashal.ops import health, tls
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


# --- setting up a tablet for HTTPS (docs/operations/HTTPS.md) --------------------------------
# These pages are reachable over plain HTTP on purpose: a tablet needs them before it trusts
# the hub. They hand out only the public certificate, never a key.


def _paths(request: Request):
    return paths_from_settings(request.app.state.settings)


@router.get("/enrol", response_class=HTMLResponse)
def enrol_page(request: Request) -> HTMLResponse:
    p = _paths(request)
    host = request.url.hostname or tls.SHARED_NAME
    return templates.TemplateResponse(
        request,
        "ops_enrol.html",
        {
            "on": tls.enabled(p),
            "fingerprint": tls.fingerprint(p) if tls.enabled(p) else "",
            "https_url": f"https://{host}:8443/",
            "lang": "en",
            "dir": "ltr",
        },
    )


@router.get("/ca.crt")
def ca_certificate(request: Request) -> Response:
    p = _paths(request)
    if not tls.enabled(p):
        raise HTTPException(404, "HTTPS is not set up on this hub")
    return Response(
        tls.ca_der(p),
        media_type="application/x-x509-ca-cert",
        headers={"Content-Disposition": 'attachment; filename="mashal-hub-ca.crt"'},
    )


@router.get("/hub.mobileconfig")
def apple_profile(request: Request) -> Response:
    p = _paths(request)
    if not tls.enabled(p):
        raise HTTPException(404, "HTTPS is not set up on this hub")
    return Response(
        tls.mobileconfig(p),
        media_type="application/x-apple-aspen-config",
        headers={"Content-Disposition": 'attachment; filename="mashal-hub.mobileconfig"'},
    )
