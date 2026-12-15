"""Teacher pages for the library: Pashto checks and (later) class progress.

Teacher pages are English for now, like the reading check pages; Pashto text is shown
right-to-left. Pashto labels come with the teacher co-design workshops.
"""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core.models import Teacher
from mashal.db import get_db
from mashal.library import language
from mashal.web import templates

router = APIRouter(prefix="/teacher")
Db = Annotated[Session, Depends(get_db)]
CurrentTeacher = Annotated[Teacher, Depends(auth.current_teacher)]

GROUPS = {
    "story": "Stories",
    "word": "Practice words",
    "letter": "Letter chart",
    "ui": "Screen labels",
}
STATE_LABELS = {
    "unchecked": "Not yet checked",
    "changed": "Changed since checked",
    "ok": "Reads correctly",
    "needs_fix": "Needs a fix",
}


def _page(request: Request, name: str, teacher: Teacher, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        f"library/teacher/{name}",
        {"teacher": teacher, "STATE_LABELS": STATE_LABELS, "GROUPS": GROUPS, **ctx},
    )


@router.get("/", response_class=HTMLResponse)
def home(request: Request, teacher: CurrentTeacher, db: Db):
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    todo = sum(1 for s in sts if s.state in ("unchecked", "changed"))
    fixes = sum(1 for s in sts if s.state == "needs_fix")
    return _page(request, "home.html", teacher, todo=todo, fixes=fixes)


@router.get("/language", response_class=HTMLResponse)
def language_list(request: Request, teacher: CurrentTeacher, db: Db, state: str = "todo"):
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    counts = {k: sum(1 for s in sts if s.state == k) for k in STATE_LABELS}
    if state == "todo":
        shown = [s for s in sts if s.state in ("unchecked", "changed")]
    elif state in STATE_LABELS:
        shown = [s for s in sts if s.state == state]
    else:
        shown = sts
    grouped = {g: [s for s in shown if s.target.group == g] for g in GROUPS}
    return _page(
        request,
        "language.html",
        teacher,
        grouped=grouped,
        counts=counts,
        state=state,
        total=len(sts),
    )


@router.get("/language/item", response_class=HTMLResponse)
def language_item(request: Request, teacher: CurrentTeacher, db: Db, key: str, error: str = ""):
    t = language.find_target(db, teacher.school_id, key)
    if t is None:
        raise HTTPException(404, "Nothing to check with that name")
    st = language.statuses(db, [t])[0]
    nxt = _next_todo(db, teacher, after=key)
    return _page(
        request,
        "language_item.html",
        teacher,
        s=st,
        hash=language.text_hash(t.text),
        own=t.author_teacher_id == teacher.id,
        error=error,
        next_key=nxt,
        checker=db.get(Teacher, st.last.teacher_id) if st.last else None,
    )


def _next_todo(db: Session, teacher: Teacher, after: str) -> str | None:
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    todo = [
        s.target.key
        for s in sts
        if s.state in ("unchecked", "changed") and s.target.author_teacher_id != teacher.id
    ]
    if after in todo:
        i = todo.index(after)
        todo = todo[i + 1 :] + todo[:i]
    return todo[0] if todo else None


@router.post("/language/item")
def language_check(
    teacher: CurrentTeacher,
    db: Db,
    key: Annotated[str, Form()],
    verdict: Annotated[str, Form()],
    seen: Annotated[str, Form()],
    suggestion: Annotated[str, Form()] = "",
    note: Annotated[str, Form()] = "",
):
    t = language.find_target(db, teacher.school_id, key)
    if t is None:
        raise HTTPException(404, "Nothing to check with that name")
    back = f"/library/teacher/language/item?key={quote(key)}"
    try:
        language.record(db, teacher, t, verdict, seen, suggestion, note)
    except PermissionError:
        return RedirectResponse(back + "&error=own", status_code=303)
    except ValueError as exc:
        code = "changed" if "changed" in str(exc) else "why"
        return RedirectResponse(back + f"&error={code}", status_code=303)
    db.commit()
    nxt = _next_todo(db, teacher, after=key)
    url = f"/library/teacher/language/item?key={quote(nxt)}" if nxt else "/library/teacher/language"
    return RedirectResponse(url, status_code=303)


@router.get("/language/fixes.json")
def language_fixes(teacher: CurrentTeacher, db: Db):
    """Suggested fixes to the bundled words, letters and labels, for the developers."""
    return Response(language.export_fixes(db), media_type="application/json")
