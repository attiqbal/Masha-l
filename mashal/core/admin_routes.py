"""School admin pages: classes, class lists, teachers and guardian consent.

The head teacher manages the school. Class teachers can see their own class lists and
record what parents agreed to, because they are the ones who collect the forms.
"""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mashal.core import admin
from mashal.core.auth import AuthRequired, current_teacher
from mashal.core.consent import record_consent
from mashal.core.models import (
    CONSENT_KINDS,
    CONSENT_METHODS,
    GuardianConsent,
    Pupil,
    SchoolClass,
    Teacher,
)
from mashal.core.security import PinError
from mashal.db import get_db
from mashal.web import templates

router = APIRouter(prefix="/admin")

CONSENT_LABELS = {
    "participation": "Takes part in Masha'l reading sessions",
    "reading_recording": "Reading checks may be recorded on the hub (never published)",
    "elder_story_recording": "May record elders' stories for the village archive",
    "research": "Anonymous results may be used in the pilot evaluation",
}
METHOD_LABELS = {
    "paper_form": "Signed or thumb-printed paper form",
    "verbal_witnessed": "Spoken agreement, with a witness",
}
PAGE = {
    "dir": "ltr",
    "lang": "en",
    "consent_labels": CONSENT_LABELS,
    "method_labels": METHOD_LABELS,
}


def _go(url: str, error: str = "") -> RedirectResponse:
    if error:
        url += ("&" if "?" in url else "?") + "error=" + quote(error)
    return RedirectResponse(url, status_code=303)


def _page(request: Request, name: str, **ctx):
    return templates.TemplateResponse(request, f"core/admin/{name}", {**PAGE, **ctx})


def current_head(teacher: Teacher = Depends(current_teacher)) -> Teacher:
    if teacher.role != "head":
        raise AuthRequired("teacher")
    return teacher


def _class_for(db: Session, class_id: int, teacher: Teacher) -> SchoolClass | None:
    """A class this teacher may see: any in their school for a head, else their own."""
    cls = db.get(SchoolClass, class_id)
    if cls is None or cls.school_id != teacher.school_id:
        return None
    if teacher.role != "head" and cls not in teacher.classes:
        return None
    return cls


def _pupil_for(db: Session, pupil_id: int, teacher: Teacher) -> Pupil | None:
    pupil = db.get(Pupil, pupil_id)
    if pupil is None or _class_for(db, pupil.class_id, teacher) is None:
        return None
    return pupil


def _latest_consents(db: Session, pupil_ids: list[int]) -> dict[int, dict[str, bool]]:
    out: dict[int, dict[str, bool]] = {pid: {} for pid in pupil_ids}
    if not pupil_ids:
        return out
    rows = db.scalars(
        select(GuardianConsent)
        .where(GuardianConsent.pupil_id.in_(pupil_ids))
        .order_by(GuardianConsent.id)
    )
    for row in rows:  # later rows overwrite earlier ones: latest wins
        out[row.pupil_id][row.kind] = row.granted
    return out


# --- overview ---------------------------------------------------------------------------


@router.get("", response_class=HTMLResponse)
def overview(
    request: Request,
    error: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    school = teacher.school
    classes = school.classes if teacher.role == "head" else teacher.classes
    return _page(
        request,
        "overview.html",
        teacher=teacher,
        school=school,
        error=error,
        classes=sorted(classes, key=lambda c: (not c.is_active, c.grade, c.name)),
        teachers=sorted(school.teachers, key=lambda t: (not t.is_active, t.name)),
    )


# --- classes ----------------------------------------------------------------------------


@router.post("/classes")
def add_class(
    name: str = Form(...),
    grade: int = Form(...),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    name = " ".join(name.split())
    if not name or not 1 <= grade <= 12:
        return _go("/admin", "Give the class a name and a grade from 1 to 12.")
    try:
        cls = admin.add_class(db, head.school, name, grade)
        db.commit()
    except IntegrityError:
        db.rollback()
        return _go("/admin", f"There is already a class called {name}.")
    return _go(f"/admin/classes/{cls.id}")


@router.get("/classes/{class_id}", response_class=HTMLResponse)
def show_class(
    request: Request,
    class_id: int,
    error: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    cls = _class_for(db, class_id, teacher)
    if cls is None:
        return _go("/admin")
    pupils = sorted(cls.pupils, key=lambda p: (not p.is_active, p.display_name))
    return _page(
        request,
        "class.html",
        teacher=teacher,
        cls=cls,
        pupils=pupils,
        error=error,
        consents=_latest_consents(db, [p.id for p in pupils]),
        school_teachers=[t for t in teacher.school.teachers if t.is_active],
    )


@router.post("/classes/{class_id}/pupils")
def add_pupils(
    class_id: int,
    names: str = Form(""),
    sex: str = Form("unrecorded"),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    cls = _class_for(db, class_id, head)
    if cls is None:
        return _go("/admin")
    existing = {p.display_name for p in cls.pupils if p.is_active}
    for name in admin.parse_name_list(names):
        if name not in existing:
            admin.add_pupil(db, cls, name, sex if sex in ("girl", "boy") else "unrecorded")
    db.commit()
    return _go(f"/admin/classes/{class_id}")


@router.post("/classes/{class_id}/settings")
def class_settings(
    class_id: int,
    name: str = Form(...),
    grade: int = Form(...),
    active: bool = Form(False),
    teacher_ids: list[int] = Form(default=[]),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    cls = _class_for(db, class_id, head)
    if cls is None:
        return _go("/admin")
    teachers = [t for t in head.school.teachers if t.id in set(teacher_ids)]
    cls.name, cls.grade, cls.is_active, cls.teachers = (
        " ".join(name.split()),
        grade,
        active,
        teachers,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return _go(f"/admin/classes/{class_id}", "Another class already has that name.")
    return _go(f"/admin/classes/{class_id}")


# --- pupils -----------------------------------------------------------------------------


@router.post("/pupils/{pupil_id}")
def edit_pupil(
    pupil_id: int,
    name: str = Form(...),
    sex: str = Form("unrecorded"),
    active: bool = Form(False),
    class_id: int | None = Form(None),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    pupil = _pupil_for(db, pupil_id, head)
    if pupil is None:
        return _go("/admin")
    name = " ".join(name.split())
    if not name:
        return _go(f"/admin/classes/{pupil.class_id}", "A pupil needs a name.")
    pupil.display_name = name
    pupil.sex = sex if sex in ("girl", "boy") else "unrecorded"
    pupil.is_active = active
    if class_id is not None and _class_for(db, class_id, head) is not None:
        pupil.class_id = class_id
    db.commit()
    return _go(f"/admin/classes/{pupil.class_id}")


@router.get("/pupils/{pupil_id}/consent", response_class=HTMLResponse)
def consent_page(
    request: Request,
    pupil_id: int,
    error: str = "",
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    pupil = _pupil_for(db, pupil_id, teacher)
    if pupil is None:
        return _go("/admin")
    history = db.scalars(
        select(GuardianConsent)
        .where(GuardianConsent.pupil_id == pupil.id)
        .order_by(GuardianConsent.id.desc())
    ).all()
    recorders = {t.id: t.name for t in teacher.school.teachers}
    return _page(
        request,
        "consent.html",
        teacher=teacher,
        pupil=pupil,
        history=history,
        current=_latest_consents(db, [pupil.id])[pupil.id],
        recorders=recorders,
        kinds=CONSENT_KINDS,
        methods=CONSENT_METHODS,
        error=error,
    )


@router.post("/pupils/{pupil_id}/consent")
def consent_record(
    pupil_id: int,
    kind: str = Form(...),
    granted: str = Form(...),
    method: str = Form(...),
    guardian_name: str = Form(""),
    form_version: str = Form(""),
    note: str = Form(""),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(current_teacher),
):
    pupil = _pupil_for(db, pupil_id, teacher)
    if pupil is None:
        return _go("/admin")
    url = f"/admin/pupils/{pupil_id}/consent"
    if granted not in ("yes", "no"):
        return _go(url, "Choose whether the guardian agreed.")
    if granted == "yes" and not guardian_name.strip():
        return _go(url, "Write the name of the parent or guardian who agreed.")
    try:
        record_consent(
            db,
            pupil_id=pupil.id,
            kind=kind,
            granted=granted == "yes",
            method=method,
            teacher=teacher,
            guardian_name=guardian_name.strip(),
            form_version=form_version.strip(),
            note=note.strip(),
        )
    except ValueError as exc:
        return _go(url, str(exc))
    db.commit()
    return _go(url)


# --- teachers ---------------------------------------------------------------------------


@router.post("/teachers")
def add_teacher(
    name: str = Form(...),
    pin: str = Form(...),
    role: str = Form("teacher"),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    name = " ".join(name.split())
    if not name:
        return _go("/admin", "A teacher needs a name.")
    try:
        admin.add_teacher(db, head.school, name, pin, "head" if role == "head" else "teacher")
    except PinError as exc:
        db.rollback()
        return _go("/admin", str(exc))
    db.commit()
    return _go("/admin")


@router.post("/teachers/{teacher_id}")
def edit_teacher(
    teacher_id: int,
    action: str = Form(...),
    pin: str = Form(""),
    db: Session = Depends(get_db),
    head: Teacher = Depends(current_head),
):
    target = db.get(Teacher, teacher_id)
    if target is None or target.school_id != head.school_id:
        return _go("/admin")
    try:
        if action == "reset-pin":
            admin.set_teacher_pin(db, target, pin)
        elif action in ("deactivate", "activate"):
            admin.set_teacher_active(db, target, action == "activate", head)
        elif action in ("make-head", "make-teacher"):
            admin.set_teacher_role(db, target, action.removeprefix("make-"), head)
    except (PinError, admin.AdminError) as exc:
        db.rollback()
        return _go("/admin", str(exc))
    db.commit()
    return _go("/admin")
