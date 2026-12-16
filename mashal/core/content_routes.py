"""Teacher pages for writing, reviewing, approving and publishing content."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.auth import current_teacher
from mashal.core.content_models import CONTENT_KINDS, DEFAULT_SUBJECT, STATUSES, ContentVersion
from mashal.core.models import Teacher
from mashal.db import get_db
from mashal.subjects import registry
from mashal.web import templates

router = APIRouter(prefix="/teacher/content")


def _go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _version(db: Session, version_id: int, teacher: Teacher) -> ContentVersion | None:
    version = db.get(ContentVersion, version_id)
    if version is None:
        return None
    school_id = version.item.school_id
    if school_id is not None and school_id != teacher.school_id:
        return None
    return version


@router.get("", response_class=HTMLResponse)
def content_list(
    request: Request,
    status: str = "in_review",
    subject: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    status = status if status in STATUSES else "in_review"
    subject = subject if subject in registry.subjects() else ""
    return templates.TemplateResponse(
        request,
        "core/content_list.html",
        {
            "teacher": teacher,
            "status": status,
            "statuses": STATUSES,
            "subject": subject,
            "subjects": registry.subjects(),
            "versions": wf.versions_for_teacher(db, teacher, status, subject or None),
        },
    )


@router.get("/new", response_class=HTMLResponse)
def new_form(request: Request, teacher: Teacher = Depends(current_teacher)):
    return templates.TemplateResponse(
        request,
        "core/content_new.html",
        {"teacher": teacher, "kinds": CONTENT_KINDS, "subjects": registry.subjects()},
    )


@router.post("/new")
def create(
    kind: str = Form(...),
    title: str = Form(...),
    body: str = Form(""),
    grade: int | None = Form(None),
    subject: str = Form(DEFAULT_SUBJECT),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    spec = registry.subjects().get(subject)
    if spec is None or kind not in CONTENT_KINDS or (grade is not None and not 1 <= grade <= 12):
        return _go("/teacher/content/new")
    try:
        version = wf.create_item(
            db,
            wf.Actor.of(teacher),
            kind=kind,
            title=title.strip(),
            body=body,
            grade=grade,
            subject=subject,
            language=spec.lang,
        )
    except wf.WorkflowError:
        db.rollback()
        return _go("/teacher/content/new")
    db.commit()
    return _go(f"/teacher/content/{version.id}")


@router.get("/{version_id}", response_class=HTMLResponse)
def show(
    request: Request,
    version_id: int,
    error: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    version = _version(db, version_id, teacher)
    if version is None:
        return _go("/teacher/content")
    return templates.TemplateResponse(
        request,
        "core/content_show.html",
        {
            "teacher": teacher,
            "v": version,
            "error": error,
            "approvals": wf.current_approvals(version),
            "needed": wf.approvals_needed(version),
        },
    )


@router.post("/{version_id}/{action}")
def act(
    version_id: int,
    action: str,
    note: str = Form(""),
    title: str | None = Form(None),
    body: str | None = Form(None),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    version = _version(db, version_id, teacher)
    if version is None:
        return _go("/teacher/content")
    actor = wf.Actor.of(teacher)
    target = version
    try:
        if action == "edit":
            wf.edit_draft(db, version, actor, title=title, body=body)
        elif action == "submit":
            wf.submit_for_review(db, version, actor)
        elif action == "approve":
            wf.review(db, version, actor, approve=True, note=note)
        elif action == "request-changes":
            wf.review(db, version, actor, approve=False, note=note)
        elif action == "publish":
            wf.publish(db, version, actor)
        elif action == "retire":
            wf.retire(db, version, actor, note)
        elif action == "back-to-draft":
            wf.send_back_to_draft(db, version, actor, note or "withdrawn")
        elif action == "new-version":
            target = wf.new_version(db, version.item, actor)
        else:
            return _go(f"/teacher/content/{version_id}")
    except wf.WorkflowError as exc:
        db.rollback()
        return _go(f"/teacher/content/{version_id}?error={quote(str(exc))}")
    db.commit()
    return _go(f"/teacher/content/{target.id}")
