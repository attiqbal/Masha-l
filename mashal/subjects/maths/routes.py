"""Maths pages: the pupil's maths home, practice rounds, check-ups, and teacher views.

Pupil pages need a pupil signed in on a class device; teacher pages need a teacher's PIN.
Pupils only reach published content of their own school or district-wide. The generic
subject pages (/subjects/maths, .../lesson/<id>, .../quiz/<id>) still work; lessons link
there.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.db import get_db
from mashal.subjects.maths import (
    SUBJECT,
    curriculum,
    diagnostic,
    generators,
    marking,
    practice,
    progress,
)
from mashal.subjects.maths.models import MathsAnswer, MathsDiagnostic, MathsPracticeRound
from mashal.web import templates

router = APIRouter(prefix="/subjects/maths")
KEY = SUBJECT.key
MAX_ANSWER = 64


def _published(db: Session, pupil: Pupil, version_id: int, kind: str) -> ContentVersion:
    v = wf.get_published(db, version_id)
    if (
        v is None
        or v.item.subject != KEY
        or v.item.kind != kind
        or v.item.school_id not in (None, pupil.school_class.school_id)
    ):
        raise HTTPException(404, "Not found")
    return v


def _ctx(pupil: Pupil, **kw: object) -> dict:
    return {"pupil": pupil, "subject": SUBJECT, "strands": curriculum.STRANDS, **kw}


# --- pupil pages ----------------------------------------------------------------------


@router.get("/home", response_class=HTMLResponse)
def home(
    request: Request, db: Session = Depends(get_db), pupil: Pupil = Depends(auth.current_pupil)
):
    cls = pupil.school_class
    items = [
        v
        for v in wf.published(db, school_id=cls.school_id, subject=KEY)
        if v.item.grade in (None, cls.grade)
    ]
    levels = {p.skill.key: p.level for p in progress.for_pupil(db, pupil.id, cls.grade)}
    by_strand: dict[str, dict[str, list]] = {
        s: {"lessons": [], "sets": []} for s in curriculum.STRANDS
    }
    checks = []
    for v in items:
        data = v.data or {}
        if v.item.kind == "quiz" and diagnostic.is_diagnostic(data):
            checks.append(v)
        elif v.item.kind == "exercise" and (s := practice.spec(data)):
            skill = curriculum.BY_KEY[s.skill]
            by_strand[skill.strand]["sets"].append((v, skill, levels.get(skill.key)))
        elif v.item.kind == "lesson":
            strand = data.get("strand") if data.get("strand") in by_strand else "number"
            by_strand[strand]["lessons"].append(v)
    by_strand = {k: g for k, g in by_strand.items() if g["lessons"] or g["sets"]}
    return templates.TemplateResponse(
        request,
        "subjects/maths/home.html",
        _ctx(pupil, by_strand=by_strand, checks=checks, empty=not items),
    )


def _next_round(db: Session, pupil_id: int, version_id: int) -> int:
    last = db.scalar(
        select(func.max(MathsPracticeRound.round)).where(
            MathsPracticeRound.pupil_id == pupil_id, MathsPracticeRound.version_id == version_id
        )
    )
    return (last or 0) + 1


def _set(db: Session, pupil: Pupil, version_id: int):
    v = _published(db, pupil, version_id, "exercise")
    s = practice.spec(v.data)
    if s is None:
        raise HTTPException(404, "Not a maths practice set")
    return v, s


@router.get("/practice/{version_id}", response_class=HTMLResponse)
def practice_page(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, s = _set(db, pupil, version_id)
    round_no = _next_round(db, pupil.id, v.id)
    qs = practice.questions(s, v.id, pupil.id, round_no)
    shown = [
        (i, practice.render(s, q), [(o, practice.option_label(s, o)) for o in q.options])
        for i, q in enumerate(qs, start=1)
    ]
    return templates.TemplateResponse(
        request,
        "subjects/maths/practice.html",
        _ctx(pupil, v=v, skill=practice.skill_of(s), round_no=round_no, questions=shown),
    )


@router.post("/practice/{version_id}")
async def practice_submit(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, s = _set(db, pupil, version_id)
    form = await request.form()
    try:
        round_no = int(str(form.get("round", "")))
    except ValueError:
        raise HTTPException(400, "Missing round") from None
    expected_round = _next_round(db, pupil.id, v.id)
    if round_no != expected_round:
        # Sent twice, or an old page: show the round as it was saved, if it was.
        done = db.scalar(
            select(MathsPracticeRound).filter_by(pupil_id=pupil.id, version_id=v.id, round=round_no)
        )
        if done is None:
            return RedirectResponse(f"/subjects/maths/practice/{v.id}", status_code=303)
        return RedirectResponse(f"/subjects/maths/practice/{v.id}/round/{done.id}", status_code=303)
    qs = practice.questions(s, v.id, pupil.id, round_no)
    marks = [
        marking.mark(q.kind, q.answer, str(form.get(f"q{i}", ""))[:MAX_ANSWER], simplest=q.simplest)
        for i, q in enumerate(qs, start=1)
    ]
    row = MathsPracticeRound(
        pupil_id=pupil.id,
        version_id=v.id,
        round=round_no,
        skill=s.skill,
        score=sum(m.correct for m in marks),
        total=len(marks),
        rules=marking.RULES,
        generators=generators.GENERATORS_VERSION,
    )
    db.add(row)
    db.flush()
    for i, (q, m) in enumerate(zip(qs, marks, strict=True), start=1):
        db.add(
            MathsAnswer(
                pupil_id=pupil.id,
                skill=s.skill,
                round_id=row.id,
                number=i,
                expected=q.answer,
                given=m.given[:MAX_ANSWER],
                correct=m.correct,
                readable=m.readable,
            )
        )
    db.commit()
    return RedirectResponse(f"/subjects/maths/practice/{v.id}/round/{row.id}", status_code=303)


@router.get("/practice/{version_id}/round/{round_id}", response_class=HTMLResponse)
def practice_result(
    request: Request,
    version_id: int,
    round_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, s = _set(db, pupil, version_id)
    row = db.get(MathsPracticeRound, round_id)
    if row is None or row.pupil_id != pupil.id or row.version_id != v.id:
        raise HTTPException(404, "Not found")
    answers = {
        a.number: a for a in db.scalars(select(MathsAnswer).where(MathsAnswer.round_id == row.id))
    }
    qs = practice.questions(s, v.id, pupil.id, row.round)
    shown = [
        (
            i,
            practice.render(s, q),
            answers.get(i),
            practice.option_label(s, q.answer) if q.options else q.answer,
            q.steps,
        )
        for i, q in enumerate(qs, start=1)
    ]
    levels = {p.skill.key: p for p in progress.for_pupil(db, pupil.id, practice.skill_of(s).grade)}
    return templates.TemplateResponse(
        request,
        "subjects/maths/practice_result.html",
        _ctx(
            pupil,
            v=v,
            row=row,
            results=shown,
            skill_progress=levels.get(s.skill),
            option_label=lambda k: practice.option_label(s, k),
        ),
    )


def _check(db: Session, pupil: Pupil, version_id: int):
    v = _published(db, pupil, version_id, "quiz")
    if not diagnostic.is_diagnostic(v.data):
        raise HTTPException(404, "Not a maths check-up")
    items, _ = diagnostic.items(v.data)
    return v, items


@router.get("/check/{version_id}", response_class=HTMLResponse)
def check_page(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, items = _check(db, pupil, version_id)
    return templates.TemplateResponse(
        request, "subjects/maths/check.html", _ctx(pupil, v=v, items=items)
    )


@router.post("/check/{version_id}")
async def check_submit(
    request: Request,
    version_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, items = _check(db, pupil, version_id)
    form = await request.form()
    marks = [diagnostic.mark(it, str(form.get(f"q{it.number}", ""))[:MAX_ANSWER]) for it in items]
    row = MathsDiagnostic(
        pupil_id=pupil.id,
        version_id=v.id,
        score=sum(m.correct for m in marks),
        total=len(marks),
        rules=marking.RULES,
    )
    db.add(row)
    db.flush()
    for it, m in zip(items, marks, strict=True):
        db.add(
            MathsAnswer(
                pupil_id=pupil.id,
                skill=it.skill,
                diagnostic_id=row.id,
                number=it.number,
                expected=it.expected,
                given=m.given[:MAX_ANSWER],
                correct=m.correct,
                readable=m.readable,
            )
        )
    db.commit()
    return RedirectResponse(f"/subjects/maths/check/{v.id}/result/{row.id}", status_code=303)


def _check_results(db: Session, row: MathsDiagnostic, items: list[diagnostic.Item]):
    answers = {
        a.number: a
        for a in db.scalars(select(MathsAnswer).where(MathsAnswer.diagnostic_id == row.id))
    }
    results = [(it, answers.get(it.number)) for it in items]
    nexts = diagnostic.next_steps([(it, bool(a and a.correct)) for it, a in results])
    return results, nexts


@router.get("/check/{version_id}/result/{result_id}", response_class=HTMLResponse)
def check_result(
    request: Request,
    version_id: int,
    result_id: int,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    v, items = _check(db, pupil, version_id)
    row = db.get(MathsDiagnostic, result_id)
    if row is None or row.pupil_id != pupil.id or row.version_id != v.id:
        raise HTTPException(404, "Not found")
    results, nexts = _check_results(db, row, items)
    return templates.TemplateResponse(
        request,
        "subjects/maths/check_result.html",
        _ctx(pupil, v=v, row=row, results=results, nexts=nexts),
    )


@router.get("/progress", response_class=HTMLResponse)
def my_progress(
    request: Request, db: Session = Depends(get_db), pupil: Pupil = Depends(auth.current_pupil)
):
    rows = progress.for_pupil(db, pupil.id, pupil.school_class.grade)
    return templates.TemplateResponse(
        request, "subjects/maths/progress.html", _ctx(pupil, rows=rows)
    )


# --- teacher pages --------------------------------------------------------------------


def _teacher_ctx(teacher: Teacher, **kw: object) -> dict:
    return {
        "teacher": teacher,
        "strands": curriculum.STRANDS,
        "levels": progress.LEVELS,
        **kw,
    }


def _school_pupil(db: Session, teacher: Teacher, pupil_id: int) -> Pupil:
    pupil = db.get(Pupil, pupil_id)
    if pupil is None or pupil.school_class.school_id != teacher.school_id:
        raise HTTPException(404, "Not found")
    return pupil


@router.get("/teacher", response_class=HTMLResponse)
def teacher_home(
    request: Request,
    class_id: int | None = None,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    classes = list(
        db.scalars(
            select(SchoolClass)
            .where(SchoolClass.school_id == teacher.school_id)
            .order_by(SchoolClass.grade, SchoolClass.name)
        )
    )
    chosen = next((c for c in classes if c.id == class_id), None)
    grid = None
    if chosen is not None:
        pupils = list(chosen.pupils)
        levels = progress.for_class(db, [p.id for p in pupils], chosen.grade)
        skills = curriculum.skills_for(chosen.grade)
        diags = {p.id: progress.latest_diagnostic(db, p.id) for p in pupils}
        # How many pupils need help with each skill: where to teach the whole class.
        need = {s.key: sum(levels[p.id][s.key] == "needs_help" for p in pupils) for s in skills}
        grid = {"pupils": pupils, "levels": levels, "skills": skills, "diags": diags, "need": need}
    return templates.TemplateResponse(
        request,
        "subjects/maths/teacher.html",
        _teacher_ctx(teacher, classes=classes, chosen=chosen, grid=grid),
    )


@router.get("/teacher/pupil/{pupil_id}", response_class=HTMLResponse)
def teacher_pupil(
    request: Request,
    pupil_id: int,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    pupil = _school_pupil(db, teacher, pupil_id)
    rows = progress.for_pupil(db, pupil.id, pupil.school_class.grade)
    check = None
    row = progress.latest_diagnostic(db, pupil.id)
    if row is not None:
        v = db.get(ContentVersion, row.version_id)
        items, _ = diagnostic.items(v.data if v else None)
        results, nexts = _check_results(db, row, items)
        check = {"row": row, "v": v, "results": results, "nexts": nexts}
    return templates.TemplateResponse(
        request,
        "subjects/maths/teacher_pupil.html",
        _teacher_ctx(teacher, pupil=pupil, rows=rows, check=check),
    )


@router.get("/teacher/sets", response_class=HTMLResponse)
def teacher_sets(
    request: Request,
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    """Every maths item at its latest version, with problems and sample questions to check."""
    versions = list(
        db.scalars(
            select(ContentVersion)
            .join(ContentItem)
            .where(
                ContentItem.subject == KEY,
                or_(ContentItem.school_id.is_(None), ContentItem.school_id == teacher.school_id),
                ContentVersion.status != "retired",
            )
            .order_by(ContentItem.grade, ContentItem.kind, ContentVersion.id)
        )
    )
    rows = []
    for v in versions:
        data = v.data or {}
        review = data.get("review") or {}
        entry = {"v": v, "checked": bool(review.get("native_speaker_checked")), "samples": []}
        if (s := practice.spec(data)) is not None:
            entry["skill"] = curriculum.BY_KEY[s.skill]
            entry["problems"] = practice.problems(s)
            entry["samples"] = [
                (
                    practice.render(s, q, "ps"),
                    practice.render(s, q, "en"),
                    practice.option_label(s, q.answer, "en") if q.options else q.answer,
                )
                for q in (generators.make(s.skill, n) for n in (1, 2, 3))
            ]
        elif diagnostic.is_diagnostic(data):
            items, entry["problems"] = diagnostic.items(data)
            entry["skills"] = sorted({it.skill for it in items})
        else:
            entry["problems"] = []
        rows.append(entry)
    return templates.TemplateResponse(
        request, "subjects/maths/teacher_sets.html", _teacher_ctx(teacher, rows=rows)
    )
