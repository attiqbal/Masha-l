"""Pages and JSON endpoints for the one-minute oral reading check."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from mashal.main import get_db
from mashal.web import templates

from . import results, roster
from .models import ReadingCheckResult
from .progress import chart_points
from .scoring import (
    BAND_LABELS,
    BANDS,
    CHECK_SECONDS,
    NEXT_STEPS,
    RULES_VERSION,
    ScoringError,
    score_check,
    split_words,
)

router = APIRouter(prefix="/reading-check", tags=["reading-check"])

# Pages are English for now, with passages right-to-left. Pashto labels come with the
# teacher co-design workshops.
PAGE = {
    "lang": "en",
    "dir": "ltr",
    "BAND_LABELS": BAND_LABELS,
    "BANDS": BANDS,
    "RULES_VERSION": RULES_VERSION,
    "CHECK_SECONDS": CHECK_SECONDS,
}


def _page(request: Request, name: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, f"reading_check/{name}", {**PAGE, **ctx})


def _or_404(row, what: str):
    if row is None:
        raise HTTPException(404, f"{what} not found")
    return row


def _parse_positions(raw: str) -> list[int]:
    out = []
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if not part.isdigit():
            raise HTTPException(422, "error positions must be whole numbers")
        out.append(int(part))
    return out


# --- pages ---------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse, name="rc_home")
def home(request: Request, db: Session = Depends(get_db)):
    return _page(request, "home.html", classes=roster.list_classes(db))


@router.get("/classes/{class_id}", response_class=HTMLResponse, name="rc_class")
def class_page(class_id: int, request: Request, db: Session = Depends(get_db)):
    klass = _or_404(roster.get_class(db, class_id), "Class")
    return _page(request, "class.html", klass=klass, cs=results.class_summary(db, class_id))


@router.get("/pupils/{pupil_id}", response_class=HTMLResponse, name="rc_pupil")
def pupil_page(pupil_id: int, request: Request, db: Session = Depends(get_db)):
    pupil = _or_404(roster.get_pupil(db, pupil_id), "Pupil")
    klass = roster.get_class(db, pupil.class_id)
    rs = results.for_pupil(db, pupil_id)
    return _page(
        request,
        "pupil.html",
        pupil=pupil,
        klass=klass,
        results=list(reversed(rs)),
        chart=chart_points([r.wcpm for r in rs]),
        passages=roster.list_passages(db, klass.grade if klass else None),
    )


@router.get("/run", response_class=HTMLResponse, name="rc_run")
def run_check(pupil_id: int, passage_id: int, request: Request, db: Session = Depends(get_db)):
    pupil = _or_404(roster.get_pupil(db, pupil_id), "Pupil")
    passage = _or_404(roster.get_passage(db, passage_id), "Passage")
    words = split_words(passage.body)
    if not words:
        raise HTTPException(422, "This passage has no words")
    return _page(request, "run.html", pupil=pupil, passage=passage, words=words)


@router.post("/results", name="rc_save")
def save_result(
    db: Session = Depends(get_db),
    pupil_id: int = Form(...),
    passage_id: int = Form(...),
    last_word: int = Form(...),
    seconds: int = Form(...),
    errors: str = Form(""),
    teacher: str = Form("", max_length=80),
    note: str = Form("", max_length=300),
):
    pupil = _or_404(roster.get_pupil(db, pupil_id), "Pupil")
    passage = _or_404(roster.get_passage(db, passage_id), "Passage")
    try:
        score = score_check(
            len(split_words(passage.body)), last_word, _parse_positions(errors), seconds
        )
    except ScoringError as e:
        raise HTTPException(422, str(e)) from e
    row = results.save(
        db, pupil=pupil, passage=passage, score=score, teacher=teacher.strip(), note=note.strip()
    )
    return RedirectResponse(router.url_path_for("rc_result", result_id=row.id), status_code=303)


@router.get("/results/{result_id}", response_class=HTMLResponse, name="rc_result")
def result_page(result_id: int, request: Request, db: Session = Depends(get_db)):
    r = _or_404(db.get(ReadingCheckResult, result_id), "Result")
    pupil = roster.get_pupil(db, r.pupil_id)
    passage = roster.get_passage(db, r.passage_id)
    words = split_words(passage.body) if passage and passage.version == r.passage_version else []
    return _page(
        request,
        "result.html",
        r=r,
        pupil=pupil,
        words=words,
        next_step=NEXT_STEPS.get(r.band, ""),
    )


# --- JSON ----------------------------------------------------------------------


class ScoreIn(BaseModel):
    words_in_passage: int = Field(ge=1)
    last_word_reached: int = Field(ge=0)
    error_positions: list[int] = []
    seconds: int = CHECK_SECONDS


@router.post("/api/score", name="rc_api_score")
def api_score(body: ScoreIn) -> dict:
    """Live preview for the teacher screen. Same rules as saving; nothing is stored."""
    try:
        return score_check(
            body.words_in_passage, body.last_word_reached, body.error_positions, body.seconds
        ).as_dict()
    except ScoringError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/api/pupils/{pupil_id}/results", name="rc_api_pupil")
def api_pupil_results(pupil_id: int, db: Session = Depends(get_db)) -> list[dict]:
    _or_404(roster.get_pupil(db, pupil_id), "Pupil")
    return [results.as_dict(r) for r in results.for_pupil(db, pupil_id)]


@router.get("/api/classes/{class_id}/summary", name="rc_api_class")
def api_class_summary(class_id: int, db: Session = Depends(get_db)) -> dict:
    _or_404(roster.get_class(db, class_id), "Class")
    return results.class_summary(db, class_id).as_dict()
