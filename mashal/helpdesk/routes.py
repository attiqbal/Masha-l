"""Help-desk pages. The desk is staffed: a teacher or trained helper signs in on a staff
computer, and adults come to ask. It is closed to pupils: any request from a pupil tablet or a
pupil session is refused, whoever is signed in.

    GET  /helpdesk                the question form (and whether AI answers are on)
    POST /helpdesk                answer a question
    POST /helpdesk/q/<id>/rate    the helper's rating, a better Pashto wording, forget the text
    GET  /helpdesk/guide/<id>     a published adult guide, as cited
    GET  /helpdesk/needs          what people asked about, and questions no guide answers
    GET  /helpdesk/status         AI state for the desk (no question text)
"""

from __future__ import annotations

from dataclasses import replace

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from mashal.ai.config import AIConfig
from mashal.ai.routes import on_pupil_device
from mashal.core import content as wf
from mashal.core.auth import current_teacher
from mashal.core.models import Teacher
from mashal.db import get_db
from mashal.helpdesk import desk, guides, safety
from mashal.helpdesk.config import HelpdeskConfig
from mashal.web import templates

router = APIRouter(prefix="/helpdesk", tags=["helpdesk"])


def ai_config(request: Request) -> AIConfig:
    override = getattr(request.app.state, "ai_config", None)
    if override is not None:
        return override
    return replace(AIConfig.from_env(), enabled=request.app.state.settings.ai_enabled)


def helpdesk_config(request: Request) -> HelpdeskConfig:
    override = getattr(request.app.state, "helpdesk_config", None)
    return override if override is not None else HelpdeskConfig.from_env()


def adults_only(request: Request) -> None:
    """Pupils keep the rule that AI never answers them: no help desk on pupil devices (a pupil
    cookie, or the kiosk app's marks even after its cookies were cleared)."""
    if on_pupil_device(request):
        raise HTTPException(403, "The help desk is for adults. It is not open on pupil tablets.")


def desk_helper(
    request: Request,
    _: None = Depends(adults_only),
    teacher: Teacher = Depends(current_teacher),
) -> Teacher:
    if not helpdesk_config(request).enabled:
        raise HTTPException(404, "The help desk is switched off on this hub.")
    return teacher


def _data_dir(request: Request):
    return request.app.state.settings.data_dir


@router.get("", response_class=HTMLResponse)
def form(request: Request, teacher: Teacher = Depends(desk_helper)):
    on, reason = desk.ai_state(ai_config(request), helpdesk_config(request), _data_dir(request))
    return templates.TemplateResponse(
        request,
        "helpdesk/ask.html",
        {**_page(teacher, on, reason), "keep_text": True, "reply": None},
    )


@router.post("", response_class=HTMLResponse)
def ask(
    request: Request,
    question: str = Form(...),
    keep_text: bool = Form(False),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(desk_helper),
):
    hcfg = helpdesk_config(request)
    reply = desk.ask(
        db,
        question,
        school_id=teacher.school_id,
        cfg=ai_config(request),
        hcfg=hcfg,
        data_dir=_data_dir(request),
        keep_text=keep_text,
        provider=getattr(request.app.state, "ai_provider", None),
        translator=getattr(request.app.state, "ai_translator", None),
    )
    db.commit()  # the log row is kept whatever the outcome
    on, reason = desk.ai_state(ai_config(request), hcfg, _data_dir(request))
    return templates.TemplateResponse(
        request,
        "helpdesk/ask.html",
        {**_page(teacher, on, reason), "keep_text": keep_text, "reply": reply},
    )


def _page(teacher: Teacher, on: bool, reason: str) -> dict:
    return {
        "teacher": teacher,
        "ai_on": on,
        "reason": reason,
        "decline_lines": [safety.REFERRALS[k] for k in safety.DECLINE_KINDS],
    }


def _yes_no(value: str) -> bool | None:
    return {"yes": True, "no": False}.get(value)


@router.post("/q/{record_id}/rate")
def rate(
    record_id: int,
    answer_ok: str = Form(""),
    translation_ok: str = Form(""),
    corrected_ps: str = Form(""),
    forget_text: bool = Form(False),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(desk_helper),
):
    row = desk.rate(
        db,
        record_id,
        teacher.school_id,
        answer_ok=_yes_no(answer_ok),
        translation_ok=_yes_no(translation_ok),
        corrected_ps=corrected_ps,
        forget_text=forget_text,
        unsafe=answer_ok == "unsafe",
    )
    if row is None:
        raise HTTPException(404)
    db.commit()
    return RedirectResponse("/helpdesk?rated=1", status_code=303)


@router.get("/guide/{version_id}", response_class=HTMLResponse)
def guide(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(desk_helper),
):
    v = wf.get_published(db, version_id)
    if v is None or not guides.is_guide(v) or v.item.school_id not in (None, teacher.school_id):
        raise HTTPException(404)
    return templates.TemplateResponse(
        request, "helpdesk/guide.html", {"teacher": teacher, "v": v, "meta": v.data["helpdesk"]}
    )


@router.get("/needs", response_class=HTMLResponse)
def needs(request: Request, db: Session = Depends(get_db), teacher=Depends(desk_helper)):
    return templates.TemplateResponse(
        request,
        "helpdesk/needs.html",
        {
            "teacher": teacher,
            "n": desk.needs(db, teacher.school_id),
            "topics": guides.TOPICS,
            "quarantined": guides.quarantined_guides(db, teacher.school_id),
        },
    )


@router.get("/status")
def status(request: Request, teacher: Teacher = Depends(desk_helper)) -> dict:
    on, reason = desk.ai_state(ai_config(request), helpdesk_config(request), _data_dir(request))
    return {"open": True, "ai_answers": on, "reason": reason}
