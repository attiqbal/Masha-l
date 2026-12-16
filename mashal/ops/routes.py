"""Operator pages inside the app.

/ops/health and /ops/health.json show hub state only (disk, database, backups, updates, AI),
never pupil data. The details need a signed-in teacher or a request from the hub itself.
/ops/enrol helps set up tablets for HTTPS. /ops/district is the district hub's dashboard of
the signed class totals that schools bring in on USB sticks.
"""

import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from mashal.core.admin_routes import current_head
from mashal.core.auth import optional_teacher
from mashal.core.demo import is_demo_hub
from mashal.core.models import Teacher
from mashal.ops import district, health, sync, tls, usb
from mashal.ops.config import OpsError, paths_from_settings
from mashal.web import templates

router = APIRouter(prefix="/ops", tags=["ops"])

_WORDS = {"ok": "OK", "warn": "Check soon", "fail": "Act now", "unknown": "Not known"}


LOCAL_ADDRESSES = {"127.0.0.1", "::1"}


def _may_see_details(request: Request, teacher: Teacher | None) -> bool:
    """The full health report says whether the disk is encrypted and when the last backup was
    made, which helps someone planning to take the hub. Teachers and the hub itself (scripts on
    127.0.0.1) see it all; anyone else on the Wi-Fi sees only the overall state. The demo hub
    holds only sample data, so everyone sees its checks."""
    host = request.client.host if request.client else ""
    if teacher is not None or host in LOCAL_ADDRESSES:
        return True
    with request.app.state.sessionmaker() as db:
        return is_demo_hub(db)


def _report(request: Request, teacher: Teacher | None = None) -> dict:
    rep = health.report(paths_from_settings(request.app.state.settings), in_app=True)
    if not _may_see_details(request, teacher):
        rep = {"status": rep["status"], "at": rep["at"], "checks": [], "details": "sign in"}
    return rep


@router.get("/health", response_class=HTMLResponse)
def health_page(
    request: Request, teacher: Teacher | None = Depends(optional_teacher)
) -> HTMLResponse:
    rep = _report(request, teacher)
    with request.app.state.sessionmaker() as db:
        demo = is_demo_hub(db)
    return templates.TemplateResponse(
        request,
        "ops_health.html",
        {
            "rep": rep,
            "at": datetime.fromisoformat(rep["at"]),
            "words": _WORDS,
            "demo": demo,
            "lang": "en",
            "dir": "ltr",
        },
    )


@router.get("/health.json")
def health_json(request: Request, teacher: Teacher | None = Depends(optional_teacher)) -> dict:
    return _report(request, teacher)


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


# --- the district dashboard (docs/operations/DISTRICT_SYNC.md) --------------------------------
# Only on the district hub, and only for a head teacher account there. Everything it shows is
# class-level totals that the schools already protected; it never shows a pupil.


@router.get("/district", response_class=HTMLResponse)
def district_page(
    request: Request, msg: str = "", head: Teacher = Depends(current_head)
) -> HTMLResponse:
    p = _paths(request)
    return templates.TemplateResponse(
        request,
        "ops_district.html",
        {
            "s": district.summary(p),
            "stick": district.scan_sticks(p, usb.mounted_sticks()),
            "msg": msg,
            "min_cell": sync.MIN_CELL,
            "stale_days": district.STALE_DAYS,
            "access_ratio": district.EQUAL_ACCESS_RATIO,
            "lang": "en",
            "dir": "ltr",
        },
    )


@router.post("/district/import")
def district_import(request: Request, head: Teacher = Depends(current_head)) -> Response:
    p = _paths(request)
    try:
        done = district.import_from_sticks(p, usb.mounted_sticks())
        msg = f"Imported {len(done)} school file(s)." if done else "Nothing new to import."
    except OpsError as exc:
        msg = str(exc)
    return RedirectResponse(f"/ops/district?msg={quote(msg)}", status_code=303)


@router.get("/district.csv")
def district_csv(request: Request, head: Teacher = Depends(current_head)) -> Response:
    p = _paths(request)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "district.csv"
        sync.report(p, out)
        body = out.read_bytes()
    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="mashal-district.csv"'},
    )
