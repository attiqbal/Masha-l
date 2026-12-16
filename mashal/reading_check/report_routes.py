"""Term reports, CSV exports, the evaluation view and term / round setup."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.auth import current_teacher
from mashal.core.models import School, Teacher
from mashal.db import get_db

from . import reports, roster
from .models import EVAL_KINDS, EvaluationRound, ReadingTerm
from .web import _or_404, _page

router = APIRouter()
SETUP_URL = "/reading-check/setup"


def _terms(db: Session, school_id: int) -> list[ReadingTerm]:
    stmt = (
        select(ReadingTerm)
        .where(ReadingTerm.school_id == school_id)
        .order_by(ReadingTerm.starts_on.desc())
    )
    return list(db.scalars(stmt))


def _term(db: Session, teacher: Teacher, term_id: int | None) -> ReadingTerm | None:
    """The chosen term, or the one covering today, or the most recent."""
    terms = _terms(db, teacher.school_id)
    if term_id is not None:
        term = next((t for t in terms if t.id == term_id), None)
        return _or_404(term, "Term")
    today = reports.today()
    return next(
        (t for t in terms if t.starts_on <= today <= t.ends_on), terms[0] if terms else None
    )


def _csv(body: str, filename: str) -> Response:
    # BOM so spreadsheet programs open the Pashto text as UTF-8.
    return Response(
        "﻿" + body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _slug(s: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in s).strip("-").lower() or "term"


def _require_head(teacher: Teacher) -> None:
    if teacher.role != "head":
        raise HTTPException(403, "Only the head teacher can change terms and rounds")


# --- term reports ---------------------------------------------------------------------


@router.get("/reports", response_class=HTMLResponse, name="rc_reports")
def reports_page(
    request: Request,
    term_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    term = _term(db, teacher, term_id)
    classes = reports.school_term(db, teacher, term) if term else []
    return _page(
        request,
        "reports.html",
        school=db.get(School, teacher.school_id),
        term=term,
        terms=_terms(db, teacher.school_id),
        classes=classes,
        min_cell=reports.MIN_CELL,
    )


@router.get("/reports/classes/{class_id}", response_class=HTMLResponse, name="rc_report_class")
def class_report_page(
    class_id: int,
    request: Request,
    term_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    cls = _or_404(roster.get_class(db, teacher, class_id), "Class")
    term = _or_404(_term(db, teacher, term_id), "Term")
    return _page(
        request,
        "report_class.html",
        school=db.get(School, teacher.school_id),
        term=term,
        ct=reports.class_term(db, cls, term),
    )


@router.get("/reports/school.csv", name="rc_report_school_csv")
def school_csv(
    term_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    term = _or_404(_term(db, teacher, term_id), "Term")
    school = db.get(School, teacher.school_id)
    body = reports.school_csv(school, term, reports.school_term(db, teacher, term))
    return _csv(body, f"reading-checks-school-{_slug(term.name)}.csv")


@router.get("/reports/district.csv", name="rc_report_district_csv")
def district_csv(
    term_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    term = _or_404(_term(db, teacher, term_id), "Term")
    school = db.get(School, teacher.school_id)
    body = reports.district_csv(school, term, reports.school_term(db, teacher, term))
    return _csv(body, f"reading-checks-district-{_slug(term.name)}.csv")


# --- evaluation -----------------------------------------------------------------------


def _eval_rounds(db: Session, teacher: Teacher) -> dict[str, EvaluationRound | None]:
    """The most recent round of each kind for this school."""
    return {k: (reports.rounds(db, teacher.school_id, k) or [None])[-1] for k in EVAL_KINDS}


def _eval_classes(db: Session, teacher: Teacher, picked: dict) -> list[reports.ClassEval]:
    return [
        reports.class_eval(db, c, picked["baseline"], picked["midline"], picked["endline"])
        for c in roster.list_classes(db, teacher)
    ]


@router.get("/evaluation", response_class=HTMLResponse, name="rc_evaluation")
def evaluation_page(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    picked = _eval_rounds(db, teacher)
    return _page(
        request,
        "evaluation.html",
        school=db.get(School, teacher.school_id),
        picked=picked,
        classes=_eval_classes(db, teacher, picked),
        plan_rounds=reports.PLAN_ROUNDS,
    )


@router.get("/evaluation.csv", name="rc_evaluation_csv")
def evaluation_csv(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    picked = _eval_rounds(db, teacher)
    school = db.get(School, teacher.school_id)
    body = reports.evaluation_csv(
        request.app.state.secret_key,
        school,
        _eval_classes(db, teacher, picked),
        [r for r in picked.values() if r is not None],
    )
    return _csv(body, "reading-checks-evaluation.csv")


# --- setup (head teacher) ---------------------------------------------------------------


@router.get("/setup", response_class=HTMLResponse, name="rc_setup")
def setup_page(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    return _page(
        request,
        "setup.html",
        terms=_terms(db, teacher.school_id),
        rounds=reports.rounds(db, teacher.school_id),
        is_head=teacher.role == "head",
        error=request.query_params.get("error"),
    )


def _dates(starts_on: date, ends_on: date) -> None:
    if ends_on < starts_on:
        raise HTTPException(422, "The end date is before the start date")


@router.post("/setup/terms", name="rc_setup_term")
def add_term(
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
    name: str = Form(..., min_length=1, max_length=100),
    starts_on: date = Form(...),
    ends_on: date = Form(...),
):
    _require_head(teacher)
    _dates(starts_on, ends_on)
    db.add(
        ReadingTerm(
            school_id=teacher.school_id, name=name.strip(), starts_on=starts_on, ends_on=ends_on
        )
    )
    db.commit()
    return RedirectResponse(SETUP_URL, status_code=303)


@router.post("/setup/rounds", name="rc_setup_round")
def add_round(
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
    kind: str = Form(...),
    name: str = Form(..., min_length=1, max_length=100),
    starts_on: date = Form(...),
    ends_on: date = Form(...),
):
    _require_head(teacher)
    if kind not in EVAL_KINDS:
        raise HTTPException(422, "Unknown round")
    _dates(starts_on, ends_on)
    db.add(
        EvaluationRound(
            school_id=teacher.school_id,
            kind=kind,
            name=name.strip(),
            starts_on=starts_on,
            ends_on=ends_on,
        )
    )
    db.commit()
    return RedirectResponse(SETUP_URL, status_code=303)


@router.post("/setup/plan-rounds", name="rc_setup_plan_rounds")
def add_plan_rounds(
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    _require_head(teacher)
    reports.add_plan_rounds(db, teacher.school_id)
    return RedirectResponse(SETUP_URL, status_code=303)
