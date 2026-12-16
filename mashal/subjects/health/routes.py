"""Teacher page for the health subject: every fact with its WHO or UNICEF source.

Teachers check health facts before they approve a lesson, so this page sets each lesson's
facts beside the source they come from, and links to the lesson in the approval workflow
once the pack has been loaded. Pupils use the generic subject pages
(``/subjects/health``, ``/lesson/...``, ``/quiz/...``); this router adds nothing for them.
"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from mashal.core.auth import current_teacher
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Teacher
from mashal.db import get_db
from mashal.subjects.health import pack
from mashal.web import templates

router = APIRouter(prefix="/subjects/health/teacher")


def workflow_versions(db: Session, teacher: Teacher) -> dict[str, ContentVersion]:
    """Pack id -> the newest version of that lesson or quiz on this hub, if it was loaded."""
    stmt = (
        select(ContentVersion)
        .join(ContentItem)
        .where(ContentItem.kind.in_(("lesson", "quiz")))
        .where(or_(ContentItem.school_id.is_(None), ContentItem.school_id == teacher.school_id))
        .order_by(ContentVersion.id)
    )
    out: dict[str, ContentVersion] = {}
    for v in db.scalars(stmt):
        pack_id = (v.data or {}).get("id", "")
        if pack_id.startswith("health-"):
            out[pack_id] = v  # ordered by id, so the newest version wins
    return out


@router.get("/sources", response_class=HTMLResponse)
def sources_page(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    return templates.TemplateResponse(
        request,
        "subjects/health/sources.html",
        {
            "teacher": teacher,
            "lessons": pack.lessons(),
            "quiz_for": pack.quiz_for,
            "sources": pack.sources(),
            "cited_by": pack.cited_by(),
            "accessed": pack.sources_accessed(),
            "versions": workflow_versions(db, teacher),
        },
    )
