"""Comprehension questions, passage levels and band guidance pages."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.auth import current_teacher
from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher
from mashal.db import get_db

from . import comprehension as comp
from . import guidance, levelling, roster
from .models import ComprehensionAnswer, ReadingCheckResult
from .web import _or_404, _page

router = APIRouter()
MAX_QUESTIONS = 8
NEW_ROWS = 3


def _result(db: Session, teacher: Teacher, result_id: int) -> ReadingCheckResult:
    r = db.get(ReadingCheckResult, result_id)
    if r is None or roster.get_class(db, teacher, r.class_id) is None:
        raise HTTPException(404, "Result not found")
    return r


def answers_for(db: Session, result_id: int) -> list[ComprehensionAnswer]:
    stmt = (
        select(ComprehensionAnswer)
        .where(ComprehensionAnswer.result_id == result_id)
        .order_by(ComprehensionAnswer.question_index)
    )
    return list(db.scalars(stmt))


def summary(answers: list[ComprehensionAnswer]) -> dict:
    right = sum(1 for a in answers if a.correct)
    pct, level = comp.score(right, len(answers))
    return {"asked": len(answers), "right": right, "pct": pct, "level": level}


# --- comprehension after a reading --------------------------------------------------------


@router.get("/results/{result_id}/comprehension", response_class=HTMLResponse, name="rc_comp")
def comprehension_page(
    result_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    r = _result(db, teacher, result_id)
    passage = db.get(ContentVersion, r.passage_version_id)
    try:
        questions = comp.parse_questions(passage.data if passage else None)
        error = ""
    except comp.QuestionError as e:
        questions, error = [], str(e)
    return _page(
        request,
        "comprehension.html",
        r=r,
        pupil=roster.get_pupil(db, teacher, r.pupil_id),
        passage=passage,
        questions=questions,
        previous={a.question_index: a for a in answers_for(db, r.id)},
        error=error,
    )


@router.post("/results/{result_id}/comprehension", name="rc_comp_save")
async def comprehension_save(
    result_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    r = _result(db, teacher, result_id)
    passage = db.get(ContentVersion, r.passage_version_id)
    try:
        questions = comp.parse_questions(passage.data if passage else None)
    except comp.QuestionError as e:
        raise HTTPException(422, str(e)) from e
    form = await request.form()
    rows = []
    for q in questions:
        status = str(form.get(f"q{q.index}_status", "skip"))
        response = str(form.get(f"q{q.index}", ""))[:500].strip()
        if status == "skip":
            continue
        if q.type == "open":
            if status not in ("right", "wrong"):
                raise HTTPException(422, f"question {q.index + 1}: mark it right or wrong")
            correct, by = status == "right", "teacher"
        elif status == "no_answer":
            correct, by, response = False, "rule", ""
        elif status == "answered":
            marked = comp.mark(q, response)
            if q.type == "choice" and not (
                response.isdigit() and 0 <= int(response) < len(q.choices)
            ):
                raise HTTPException(422, f"question {q.index + 1}: pick the pupil's choice")
            if q.type == "short" and not response:
                raise HTTPException(422, f"question {q.index + 1}: type the pupil's answer")
            correct, by = bool(marked), "rule"
        else:
            raise HTTPException(422, f"question {q.index + 1}: unknown status")
        rows.append(
            ComprehensionAnswer(
                result_id=r.id,
                question_index=q.index,
                question=q.ps,
                qtype=q.type,
                response=response,
                correct=correct,
                marked_by=by,
                rules_version=comp.COMP_RULES_VERSION,
                teacher_id=teacher.id,
            )
        )
    db.execute(delete(ComprehensionAnswer).where(ComprehensionAnswer.result_id == r.id))
    db.add_all(rows)
    db.commit()
    return RedirectResponse(f"/reading-check/results/{r.id}", status_code=303)


# --- passages: levels and questions ---------------------------------------------------------


def _passage_rows(db: Session, teacher: Teacher) -> list[dict]:
    rows = []
    for cls_grade in sorted({c.grade for c in roster.list_classes(db, teacher)}):
        for v in roster.list_passages(db, teacher, cls_grade):
            try:
                n_q = len(comp.parse_questions(v.data))
            except comp.QuestionError:
                n_q = -1
            rows.append({"v": v, "level": levelling.measure(v.body), "questions": n_q})
    return rows


@router.get("/passages", response_class=HTMLResponse, name="rc_passages")
def passages_page(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    return _page(
        request,
        "passages.html",
        rows=_passage_rows(db, teacher),
        thresholds=levelling.THRESHOLDS,
        rare=" ".join(sorted(levelling.RARE_LETTERS)),
        measured=None,
        text="",
    )


@router.post("/passages/measure", response_class=HTMLResponse, name="rc_measure")
def measure_text(
    request: Request,
    text: str = Form("", max_length=20000),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    """Level a draft text before it is added as content. Nothing is stored."""
    return _page(
        request,
        "passages.html",
        rows=_passage_rows(db, teacher),
        thresholds=levelling.THRESHOLDS,
        rare=" ".join(sorted(levelling.RARE_LETTERS)),
        measured=levelling.measure(text),
        text=text,
    )


def _editable(db: Session, teacher: Teacher, version_id: int) -> ContentVersion:
    v = roster.get_passage(db, teacher, version_id)
    return _or_404(v, "Passage")


@router.get("/passages/{version_id}/questions", response_class=HTMLResponse, name="rc_questions")
def questions_page(
    version_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    v = _editable(db, teacher, version_id)
    try:
        existing = comp.parse_questions(v.data)
    except comp.QuestionError:
        existing = []
    blanks = max(0, min(NEW_ROWS, MAX_QUESTIONS - len(existing)))
    return _page(
        request,
        "questions.html",
        v=v,
        existing=existing,
        blanks=range(len(existing), len(existing) + blanks),
        error=request.query_params.get("error", ""),
    )


def _questions_from_form(form) -> list[dict]:
    out = []
    for i in range(MAX_QUESTIONS):
        ps = str(form.get(f"ps{i}", "")).strip()
        if not ps:
            continue
        kind = str(form.get(f"type{i}", "open"))
        q: dict = {"ps": ps, "type": kind}
        en = str(form.get(f"en{i}", "")).strip()
        if en:
            q["en"] = en
        lines = [x.strip() for x in str(form.get(f"opts{i}", "")).splitlines() if x.strip()]
        if kind == "choice":
            q["choices"] = lines
            num = str(form.get(f"answer{i}", "")).strip()
            q["answer"] = int(num) - 1 if num.isdigit() else -1
        elif kind == "short":
            q["answers"] = lines
        out.append(q)
    return out


@router.post("/passages/{version_id}/questions", name="rc_questions_save")
async def questions_save(
    version_id: int,
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    """Save questions as a new draft version of the passage, for teachers to approve."""
    v = _editable(db, teacher, version_id)
    form = await request.form()
    try:
        data = comp.to_data(_questions_from_form(form), v.data)
    except comp.QuestionError as e:
        raise HTTPException(422, str(e)) from e
    actor = wf.Actor.of(teacher)
    working = [x for x in v.item.versions if x.status in ("draft", "in_review", "approved")]
    try:
        if working and working[-1].status == "draft":
            draft = working[-1]
            wf.edit_draft(db, draft, actor, data=data)
        elif working:
            raise HTTPException(409, "This passage already has a version in review")
        else:
            draft = wf.new_version(db, v.item, actor, data=data)
    except wf.WorkflowError as e:
        raise HTTPException(403, str(e)) from e
    db.commit()
    return RedirectResponse(f"/teacher/content/{draft.id}", status_code=303)


# --- guidance ------------------------------------------------------------------------------


@router.get("/guidance", response_class=HTMLResponse, name="rc_guidance")
def guidance_page(request: Request, teacher: Teacher = Depends(current_teacher)):
    return _page(request, "guidance.html", guidance=guidance.GUIDANCE, general=guidance.GENERAL)
