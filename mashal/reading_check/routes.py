"""Pages and JSON endpoints for the one-minute oral reading check.

Every page needs a signed-in teacher (``mashal.core.auth.current_teacher``), who sees only
their own school's classes and pupils.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from mashal.core.auth import current_teacher
from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher
from mashal.db import get_db

from . import comp_routes, comprehension, guidance, i18n, levelling, reports, results, roster
from .models import ReadingCheckResult
from .progress import chart_points
from .scoring import (
    CHECK_SECONDS,
    NEXT_STEPS,
    ScoringError,
    score_check,
    split_words,
)
from .web import _or_404, _page

router = APIRouter(prefix="/reading-check", tags=["reading-check"])


def _parse_positions(raw: str) -> list[int]:
    out = []
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if not part.isdigit():
            raise HTTPException(422, "error positions must be whole numbers")
        out.append(int(part))
    return out


def _own_result(db: Session, teacher: Teacher, result_id: int) -> ReadingCheckResult:
    r = db.get(ReadingCheckResult, result_id)
    if r is None or roster.get_class(db, teacher, r.class_id) is None:
        raise HTTPException(404, "Result not found")
    return r


# --- pages ---------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse, name="rc_home")
def home(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    return _page(request, "home.html", classes=roster.list_classes(db, teacher))


@router.get("/classes/{class_id}", response_class=HTMLResponse, name="rc_class")
def class_page(
    class_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    cls = _or_404(roster.get_class(db, teacher, class_id), "Class")
    return _page(request, "class.html", klass=cls, cs=results.class_summary(db, cls))


@router.get("/pupils/{pupil_id}", response_class=HTMLResponse, name="rc_pupil")
def pupil_page(
    pupil_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    pupil = _or_404(roster.get_pupil(db, teacher, pupil_id), "Pupil")
    rs = results.for_pupil(db, pupil_id)
    return _page(
        request,
        "pupil.html",
        pupil=pupil,
        klass=pupil.school_class,
        results=list(reversed(rs)),
        chart=chart_points([r.wcpm for r in rs]),
        passages=[
            (v, levelling.measure(v.body))
            for v in roster.list_passages(db, teacher, pupil.school_class.grade)
        ],
        comp_by_result={r.id: comp_routes.summary(comp_routes.answers_for(db, r.id)) for r in rs},
    )


@router.get("/run", response_class=HTMLResponse, name="rc_run")
def run_check(
    pupil_id: int,
    passage_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    pupil = _or_404(roster.get_pupil(db, teacher, pupil_id), "Pupil")
    passage = _or_404(roster.get_passage(db, teacher, passage_id), "Passage")
    words = split_words(passage.body)
    if not words:
        raise HTTPException(422, "This passage has no words")
    open_now = reports.open_rounds(db, teacher.school_id, reports.today())
    return _page(
        request, "run.html", pupil=pupil, passage=passage, words=words, open_rounds=open_now
    )


@router.post("/results", name="rc_save")
def save_result(
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
    pupil_id: int = Form(...),
    passage_id: int = Form(...),
    last_word: int = Form(...),
    seconds: int = Form(...),
    errors: str = Form(""),
    note: str = Form("", max_length=300),
    round_id: int | None = Form(None),
):
    pupil = _or_404(roster.get_pupil(db, teacher, pupil_id), "Pupil")
    passage = _or_404(roster.get_passage(db, teacher, passage_id), "Passage")
    if round_id is not None:
        open_ids = {r.id for r in reports.open_rounds(db, teacher.school_id, reports.today())}
        if round_id not in open_ids:
            raise HTTPException(422, "that evaluation round is not open today")
    try:
        score = score_check(
            len(split_words(passage.body)), last_word, _parse_positions(errors), seconds
        )
    except ScoringError as e:
        raise HTTPException(422, str(e)) from e
    row = results.save(
        db,
        pupil=pupil,
        passage=passage,
        teacher=teacher,
        score=score,
        note=note.strip(),
        round_id=round_id,
    )
    return RedirectResponse(router.url_path_for("rc_result", result_id=row.id), status_code=303)


@router.get("/results/{result_id}", response_class=HTMLResponse, name="rc_result")
def result_page(
    result_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    r = _own_result(db, teacher, result_id)
    # The exact version that was read, even if it has since been replaced or retired.
    passage = db.get(ContentVersion, r.passage_version_id)
    words = split_words(passage.body) if passage else []
    pupil = roster.get_pupil(db, teacher, r.pupil_id)
    answers = comp_routes.answers_for(db, r.id)
    try:
        n_questions = len(comprehension.parse_questions(passage.data if passage else None))
    except comprehension.QuestionError:
        n_questions = 0
    return _page(
        request,
        "result.html",
        r=r,
        pupil=pupil,
        passage=passage,
        checker=db.get(Teacher, r.teacher_id),
        words=words,
        missed=[words[p - 1] for p in r.error_positions if 0 < p <= len(words)],
        next_step=NEXT_STEPS.get(r.band, ""),
        guide=guidance.GUIDANCE.get(r.band),
        answers=answers,
        comp=comp_routes.summary(answers),
        n_questions=n_questions,
        suggested=_suggested(db, teacher, pupil, passage, r.band),
    )


def _suggested(db, teacher, pupil, passage, band) -> list[dict]:
    """Published passages for the pupil's grade at the level the band points to."""
    if pupil is None or passage is None:
        return []
    here = levelling.measure(passage.body)
    if here is None:
        return []
    step = {"independent": 1, "instructional": 0}.get(band, -1)
    want = min(5, max(1, here.level + step))
    out = []
    for v in roster.list_passages(db, teacher, pupil.school_class.grade):
        lv = levelling.measure(v.body)
        if lv and lv.level == want and v.id != passage.id:
            out.append({"v": v, "level": lv.level})
    return out[:5]


@router.get("/lang", name="rc_lang")
def set_lang(to: str, next: str = "/reading-check/"):
    """Switch the teacher pages between English and Pashto. Remembered in a cookie."""
    if to not in i18n.LANGS:
        raise HTTPException(422, "unknown language")
    target = next if next.startswith("/reading-check") and "//" not in next else "/reading-check/"
    resp = RedirectResponse(target, status_code=303)
    resp.set_cookie(i18n.COOKIE, to, max_age=365 * 24 * 3600, samesite="strict")
    return resp


@router.get("/translations", response_class=HTMLResponse, name="rc_translations")
def translations_page(request: Request, teacher: Teacher = Depends(current_teacher)):
    rows = i18n.review_rows("ps")
    drafts = sum(1 for r in rows if r["status"] != "reviewed")
    return _page(request, "translations.html", rows=rows, drafts=drafts)


# --- JSON ----------------------------------------------------------------------


class ScoreIn(BaseModel):
    words_in_passage: int = Field(ge=1)
    last_word_reached: int = Field(ge=0)
    error_positions: list[int] = []
    seconds: int = CHECK_SECONDS


@router.post("/api/score", name="rc_api_score")
def api_score(body: ScoreIn, teacher: Teacher = Depends(current_teacher)) -> dict:
    """Live preview for the teacher screen. Same rules as saving; nothing is stored."""
    try:
        return score_check(
            body.words_in_passage, body.last_word_reached, body.error_positions, body.seconds
        ).as_dict()
    except ScoringError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/api/pupils/{pupil_id}/results", name="rc_api_pupil")
def api_pupil_results(
    pupil_id: int,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
) -> list[dict]:
    _or_404(roster.get_pupil(db, teacher, pupil_id), "Pupil")
    return [results.as_dict(r) for r in results.for_pupil(db, pupil_id)]


@router.get("/api/classes/{class_id}/summary", name="rc_api_class")
def api_class_summary(
    class_id: int,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
) -> dict:
    cls = _or_404(roster.get_class(db, teacher, class_id), "Class")
    return results.class_summary(db, cls).as_dict()


from .report_routes import router as _reports_router  # noqa: E402

router.include_router(_reports_router)
router.include_router(comp_routes.router)
