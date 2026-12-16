"""Science pages of our own, beside the framework's generic subject pages.

Pupils:   /subjects/science/home          lessons for their grade, each with its quiz
          /subjects/science/topic/{id}    one illustrated lesson with its experiment and words
          /subjects/science/words         the science glossary, searchable
Teachers: /subjects/science/teacher       curriculum map, approval state, experiment materials

Quizzes use the framework's /subjects/science/quiz/{id} page, which marks answers by fixed
rules and keeps the attempt. Pupils only ever see published versions.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Pupil, Teacher
from mashal.db import get_db
from mashal.subjects.science import content
from mashal.web import templates

KEY = "science"
router = APIRouter(prefix=f"/subjects/{KEY}", tags=["science"])
Db = Annotated[Session, Depends(get_db)]
CurrentPupil = Annotated[Pupil, Depends(auth.current_pupil)]
CurrentTeacher = Annotated[Teacher, Depends(auth.current_teacher)]


def _published(db: Session, school_id: int, kind: str) -> list[ContentVersion]:
    return list(wf.published(db, school_id=school_id, kind=kind, subject=KEY))


def _glossary(db: Session, school_id: int) -> dict[str, content.Term]:
    for v in _published(db, school_id, "knowledge_page"):
        if (v.data or {}).get("key") == content.GLOSSARY_KEY:
            return content.terms_from_version(v)
    return {}


def _lessons(db: Session, school_id: int, grade: int | None) -> list[content.Lesson]:
    """Published lessons for this grade, in teaching order, each with its published quiz."""
    quizzes = {
        (v.data or {}).get("lesson"): v.id
        for v in _published(db, school_id, "quiz")
        if (v.data or {}).get("lesson")
    }
    glossary = _glossary(db, school_id)
    lessons = [
        content.lesson_from_version(v, quizzes.get((v.data or {}).get("key")), glossary)
        for v in _published(db, school_id, "lesson")
        if grade is None or v.item.grade in (grade, None)
    ]
    return sorted(lessons, key=lambda L: (L.order, L.version_id))


def _page(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, f"subjects/{KEY}/{name}", ctx)


@router.get("/home", response_class=HTMLResponse)
def home(request: Request, db: Db, pupil: CurrentPupil):
    cls = pupil.school_class
    return _page(request, "home.html", pupil=pupil, lessons=_lessons(db, cls.school_id, cls.grade))


@router.get("/topic/{version_id}", response_class=HTMLResponse)
def topic(version_id: int, request: Request, db: Db, pupil: CurrentPupil):
    school_id = pupil.school_class.school_id
    v = wf.get_published(db, version_id)
    if (
        v is None
        or v.item.kind != "lesson"
        or getattr(v.item, "subject", None) != KEY
        or v.item.school_id not in (None, school_id)
    ):
        raise HTTPException(404)
    match = [L for L in _lessons(db, school_id, None) if L.version_id == v.id]
    return _page(request, "topic.html", pupil=pupil, lesson=match[0])


@router.get("/words", response_class=HTMLResponse)
def words(request: Request, db: Db, pupil: CurrentPupil, q: str = ""):
    terms = list(_glossary(db, pupil.school_class.school_id).values())
    return _page(request, "words.html", pupil=pupil, q=q, terms=content.search(terms, q[:40]))


@router.get("/teacher", response_class=HTMLResponse)
def teacher_map(request: Request, db: Db, teacher: CurrentTeacher):
    """Each bundled lesson and quiz: the newest version this school can see and its state."""
    rows = db.scalars(
        select(ContentVersion)
        .join(ContentItem)
        .where(
            ContentItem.subject == KEY,
            ContentItem.school_id.in_([teacher.school_id]) | ContentItem.school_id.is_(None),
        )
        .order_by(ContentVersion.id)
    )
    latest: dict[str, ContentVersion] = {}
    for v in rows:
        key = (v.data or {}).get("key")
        if key and v.status != "retired":
            latest[key] = v  # later versions win
    plan = []
    for item in content.pack_lessons():
        d = item["data"]
        plan.append(
            {
                "grade": item["grade"],
                "title": item["title"],
                "title_en": d["title_en"],
                "unit": d["curriculum"]["unit"],
                "lesson": latest.get(d["key"]),
                "quiz": latest.get(d["quiz"]),
            }
        )
    return _page(
        request,
        "teacher.html",
        teacher=teacher,
        plan=plan,
        glossary=latest.get(content.GLOSSARY_KEY),
        materials=content.materials_list(),
        framework=content.pack_lessons()[0]["data"]["curriculum"]["framework"],
    )
