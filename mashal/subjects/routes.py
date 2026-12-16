"""Generic pupil pages for every subject: the subject's shelf, a lesson, a quiz or exercise.

Each subject package's own router is included first, so a subject can add pages of its own
under /subjects/<key>/... (but not the paths below).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.models import Pupil
from mashal.db import get_db
from mashal.subjects import quiz, registry
from mashal.subjects.models import QuizAttempt, Subject
from mashal.web import templates

router = APIRouter()
for _module in registry.import_subject_modules("routes"):
    router.include_router(_module.router)

PUPIL_KINDS = ("lesson", "knowledge_page", "story", "quiz", "exercise")


def sync_subjects(db: Session) -> None:
    """Keep the subjects table in step with the registry; leave ``enabled`` as the school set it."""
    rows = {s.key: s for s in db.scalars(select(Subject))}
    for spec in registry.subjects().values():
        row = rows.get(spec.key) or Subject(key=spec.key, enabled=True)
        row.name_ps, row.name_en, row.icon, row.sort_order = (
            spec.name_ps,
            spec.name_en,
            spec.icon,
            spec.order,
        )
        db.add(row)
    db.commit()


def tiles(db: Session) -> list[registry.SubjectSpec]:
    """Subjects a pupil sees on their home page, in order."""
    off = {s.key for s in db.scalars(select(Subject).where(Subject.enabled.is_(False)))}
    return [s for s in registry.subjects().values() if s.key not in off]


def _subject(db: Session, key: str) -> registry.SubjectSpec:
    spec = registry.get(key)
    row = db.get(Subject, key)
    if spec is None or key == "pashto" or (row is not None and not row.enabled):
        raise HTTPException(404, "No such subject")
    return spec


def _version(db: Session, pupil: Pupil, key: str, version_id: int, kinds: set[str]):
    v = wf.get_published(db, version_id)
    school_id = pupil.school_class.school_id
    if (
        v is None
        or v.item.subject != key
        or v.item.kind not in kinds
        or v.item.school_id not in (None, school_id)
    ):
        raise HTTPException(404, "Not found")
    return v


@router.get("/subjects/{key}", response_class=HTMLResponse)
def subject_home(
    request: Request,
    key: str,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    spec = _subject(db, key)
    cls = pupil.school_class
    items = [
        v
        for v in wf.published(db, school_id=cls.school_id, subject=key)
        if v.item.kind in PUPIL_KINDS and v.item.grade in (None, cls.grade)
    ]
    groups = {k: [v for v in items if v.item.kind == k] for k in PUPIL_KINDS}
    return templates.TemplateResponse(
        request,
        "subjects/home.html",
        {"pupil": pupil, "subject": spec, "groups": groups, "empty": not items},
    )


@router.get("/subjects/{key}/lesson/{version_id}", response_class=HTMLResponse)
def lesson(
    request: Request,
    key: str,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    spec = _subject(db, key)
    v = _version(db, pupil, key, version_id, {"lesson", "knowledge_page", "story"})
    paragraphs = [p.strip() for p in v.body.split("\n\n") if p.strip()]
    return templates.TemplateResponse(
        request,
        "subjects/lesson.html",
        {"pupil": pupil, "subject": spec, "v": v, "paragraphs": paragraphs},
    )


@router.get("/subjects/{key}/quiz/{version_id}", response_class=HTMLResponse)
def quiz_page(
    request: Request,
    key: str,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    spec = _subject(db, key)
    v = _version(db, pupil, key, version_id, {"quiz", "exercise"})
    return templates.TemplateResponse(
        request,
        "subjects/quiz.html",
        {"pupil": pupil, "subject": spec, "v": v, "questions": quiz.questions_of(v.data)},
    )


@router.post("/subjects/{key}/quiz/{version_id}", response_class=HTMLResponse)
async def quiz_submit(
    request: Request,
    key: str,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    spec = _subject(db, key)
    v = _version(db, pupil, key, version_id, {"quiz", "exercise"})
    questions = quiz.questions_of(v.data)
    form = await request.form()
    answers = [str(form.get(f"q{i}", ""))[:200] for i in range(len(questions))]
    marked = quiz.mark(questions, answers)
    saved = v.item.kind == "quiz"  # an exercise is practice: nothing is kept
    if saved:
        db.add(
            QuizAttempt(
                pupil_id=pupil.id,
                version_id=v.id,
                method=marked.method,
                score=marked.score,
                total=marked.total,
                answers=answers,
            )
        )
        db.commit()
    return templates.TemplateResponse(
        request,
        "subjects/quiz.html",
        {
            "pupil": pupil,
            "subject": spec,
            "v": v,
            "questions": questions,
            "answers": answers,
            "marked": marked,
            "saved": saved,
        },
    )


def setup(app: FastAPI) -> None:
    with app.state.sessionmaker() as db:
        sync_subjects(db)
