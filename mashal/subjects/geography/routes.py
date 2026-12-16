"""Geography pages: the subject's landing page, lessons with tap-to-learn maps, map practice,
and a teacher page for checking maps and borders before approving.

The generic pages (/subjects/geography, /lesson/<id>, /quiz/<id>) still work; the pupil tile
points here instead, so lessons open with their map.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, Teacher
from mashal.db import get_db
from mashal.subjects import registry
from mashal.subjects.geography import maps
from mashal.subjects.models import Subject
from mashal.web import templates

KEY = "geography"
router = APIRouter(prefix=f"/subjects/{KEY}")


def _spec(db: Session) -> registry.SubjectSpec:
    spec = registry.get(KEY)
    row = db.get(Subject, KEY)
    if spec is None or (row is not None and not row.enabled):
        raise HTTPException(404, "No such subject")
    return spec


def _paragraphs(body: str) -> list[str]:
    return [p.strip() for p in (body or "").split("\n\n") if p.strip()]


def _map_view(v: ContentVersion) -> dict | None:
    """What the template needs to draw a lesson's map, or None if it has no usable map."""
    m = maps.map_of(v.data)
    spec = maps.maps().get(m.get("id")) if m else None
    if spec is None:
        return None
    keys = spec.keys()
    hotspots = {k: h for k, h in (m.get("hotspots") or {}).items() if k in keys}
    return {
        "spec": spec,
        "svg": spec.svg(),
        "hotspots": hotspots,
        "notes": [n for n in m.get("notes") or [] if str(n).strip()],
        "questions": [
            q for q in (v.data or {}).get("map_questions") or [] if q.get("answer") in hotspots
        ],
    }


def _pupil_version(db: Session, pupil: Pupil, version_id: int) -> ContentVersion:
    v = wf.get_published(db, version_id)
    school_id = pupil.school_class.school_id
    if (
        v is None
        or v.item.subject != KEY
        or v.item.kind not in ("lesson", "knowledge_page")
        or v.item.school_id not in (None, school_id)
    ):
        raise HTTPException(404, "Not found")
    return v


@router.get("/maps", response_class=HTMLResponse)
def landing(
    request: Request, db: Session = Depends(get_db), pupil: Pupil = Depends(auth.current_pupil)
):
    spec = _spec(db)
    cls = pupil.school_class
    items = [
        v
        for v in wf.published(db, school_id=cls.school_id, subject=KEY)
        if v.item.grade in (None, cls.grade)
    ]
    lessons = [v for v in items if v.item.kind in ("lesson", "knowledge_page")]
    quizzes = [v for v in items if v.item.kind in ("quiz", "exercise")]
    return templates.TemplateResponse(
        request,
        "subjects/geography/landing.html",
        {
            "pupil": pupil,
            "subject": spec,
            "lessons": lessons,
            "quizzes": quizzes,
            "has_map": {v.id: _map_view(v) is not None for v in lessons},
        },
    )


@router.get("/map/{version_id}", response_class=HTMLResponse)
def map_lesson(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    spec = _spec(db)
    v = _pupil_version(db, pupil, version_id)
    return templates.TemplateResponse(
        request,
        "subjects/geography/map_lesson.html",
        {
            "pupil": pupil,
            "subject": spec,
            "v": v,
            "paragraphs": _paragraphs(v.body),
            "map": _map_view(v),
            "action": f"/subjects/{KEY}/map/{v.id}",
        },
    )


@router.post("/map/{version_id}", response_class=HTMLResponse)
async def map_practice(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    """Mark map taps by geo-map-1. Practice: nothing is saved."""
    spec = _spec(db)
    v = _pupil_version(db, pupil, version_id)
    view = _map_view(v)
    if view is None:
        raise HTTPException(404, "Not found")
    form = await request.form()
    taps = [str(form.get(f"m{i}", ""))[:40] for i in range(len(view["questions"]))]
    marked = maps.mark_taps(view["questions"], taps)
    return templates.TemplateResponse(
        request,
        "subjects/geography/map_lesson.html",
        {
            "pupil": pupil,
            "subject": spec,
            "v": v,
            "paragraphs": _paragraphs(v.body),
            "map": view,
            "action": f"/subjects/{KEY}/map/{v.id}",
            "taps": taps,
            "marked": marked,
        },
    )


# --- teachers -----------------------------------------------------------------------------


def _teacher_version(db: Session, teacher: Teacher, version_id: int) -> ContentVersion:
    v = db.get(ContentVersion, version_id)
    if v is None or v.item.subject != KEY or v.item.school_id not in (None, teacher.school_id):
        raise HTTPException(404, "Not found")
    return v


@router.get("/teacher", response_class=HTMLResponse)
def teacher_list(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    spec = _spec(db)
    versions = [
        v for v in wf.versions_for_teacher(db, teacher, subject=KEY) if v.status != "retired"
    ]
    rows = [
        {
            "v": v,
            "border": maps.needs_border_review(v.data),
            "problems": maps.check_lesson(v.data) if v.item.kind == "lesson" else [],
        }
        for v in versions
    ]
    return templates.TemplateResponse(
        request,
        "subjects/geography/teacher_list.html",
        {"teacher": teacher, "subject": spec, "rows": rows, "maps": maps.maps()},
    )


@router.get("/teacher/preview/{version_id}", response_class=HTMLResponse)
def teacher_preview(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    """A lesson as pupils will see it, at any status, with the map and border checks."""
    spec = _spec(db)
    v = _teacher_version(db, teacher, version_id)
    return templates.TemplateResponse(
        request,
        "subjects/geography/teacher_preview.html",
        {
            "teacher": teacher,
            "subject": spec,
            "v": v,
            "paragraphs": _paragraphs(v.body),
            "map": _map_view(v),
            "border": maps.needs_border_review(v.data),
            "problems": maps.check_lesson(v.data) if v.item.kind == "lesson" else [],
            "action": None,
        },
    )
