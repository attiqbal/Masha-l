"""Teacher pages for AI practice drafting, and the AI status.

    GET  /ai/practice   choose a passage and how many questions
    POST /ai/practice   ask the local model; the draft opens in the normal review page
    GET  /ai/status     what is on and why (no pupil data, no content)

When the AI is off the page says so and links to writing by hand. Nothing here can submit,
approve or publish: the draft goes through the same review as any other content.
"""

from dataclasses import replace
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from mashal.ai import gates
from mashal.ai.config import AIConfig
from mashal.ai.drafting import FEATURE, REASONS, SOURCE_KINDS, draft_practice
from mashal.core import content as wf
from mashal.core.auth import DEVICE_COOKIE, PUPIL_COOKIE, current_teacher
from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher
from mashal.db import get_db
from mashal.web import templates

# The kiosk app on pupil tablets adds this to its browser's User-Agent, and Android's WebView
# names the app in X-Requested-With. Either one marks a pupil device, even when its cookies were
# cleared and a teacher has signed in on it (tablet/android, MainActivity.newWebView).
TABLET_UA = "MashalTablet/"
TABLET_APP = "org.mashal.tablet"


def on_pupil_device(request: Request) -> bool:
    return bool(
        request.cookies.get(DEVICE_COOKIE)
        or request.cookies.get(PUPIL_COOKIE)
        or TABLET_UA in request.headers.get("user-agent", "")
        or request.headers.get("x-requested-with", "") == TABLET_APP
    )


def not_on_pupil_device(request: Request) -> None:
    """Pupils never reach the AI: no AI page opens on a pupil tablet, whoever is signed in."""
    if on_pupil_device(request):
        raise HTTPException(403, "AI tools are for teachers' computers, not pupil tablets.")


router = APIRouter(prefix="/ai", tags=["ai"])


def ai_config(request: Request) -> AIConfig:
    """The hub's AI settings. MASHAL_AI_ENABLED comes from the app settings, so the app and
    the AI layer can never disagree about whether AI is on."""
    override = getattr(request.app.state, "ai_config", None)
    if override is not None:
        return override
    return replace(AIConfig.from_env(), enabled=request.app.state.settings.ai_enabled)


def _data_dir(request: Request):
    return request.app.state.settings.data_dir


def _sources(db: Session, teacher: Teacher) -> list[ContentVersion]:
    return [
        v
        for v in wf.versions_for_teacher(db, teacher)
        if v.item.kind in SOURCE_KINDS and v.status in ("published", "approved", "draft")
    ]


@router.get("/practice", response_class=HTMLResponse)
def practice_form(
    request: Request,
    error: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
    _: None = Depends(not_on_pupil_device),
):
    cfg = ai_config(request)
    on, reason = gates.feature_state(FEATURE, cfg, _data_dir(request))
    return templates.TemplateResponse(
        request,
        "ai/practice.html",
        {
            "teacher": teacher,
            "on": on,
            "trial": reason == "trial",
            "off_message": REASONS.get(reason, ""),
            "sources": _sources(db, teacher) if on else [],
            "error": error,
        },
    )


@router.post("/practice")
def practice_draft(
    request: Request,
    source_id: int = Form(...),
    count: int = Form(5),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
    _: None = Depends(not_on_pupil_device),
):
    outcome = draft_practice(
        db,
        teacher,
        db.get(ContentVersion, source_id),
        count=count,
        cfg=ai_config(request),
        data_dir=_data_dir(request),
        provider=getattr(request.app.state, "ai_provider", None),
    )
    db.commit()  # the call log is kept even when nothing was drafted
    if outcome.version is not None:
        return RedirectResponse(f"/teacher/content/{outcome.version.id}", status_code=303)
    return RedirectResponse(f"/ai/practice?error={quote(outcome.message)}", status_code=303)


@router.get("/status")
def ai_status(request: Request) -> dict:
    # Open everywhere, tablets included: it holds no content, no pupil data and no AI output.
    return gates.publish_status(ai_config(request), _data_dir(request))
