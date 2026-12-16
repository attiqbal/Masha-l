"""Sign-in pages: teacher PIN, opening a shared device for a class, pupil name pick."""

from fastapi import APIRouter, Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.db import get_db
from mashal.security import throttle as signin_throttle
from mashal.web import templates

router = APIRouter()

SEE_OTHER = 303


def _go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=SEE_OTHER)


def setup(app: FastAPI) -> None:
    @app.exception_handler(auth.AuthRequired)
    def _redirect_to_sign_in(request: Request, exc: auth.AuthRequired) -> RedirectResponse:
        return _go("/teacher/signin" if exc.who == "teacher" else "/")


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    cls: SchoolClass | None = Depends(auth.device_class),
    pupil: Pupil | None = Depends(auth.optional_pupil),
):
    if pupil is not None:
        return _go("/pupil")
    if cls is not None:
        return _go("/signin")
    return templates.TemplateResponse(request, "core/closed_device.html", {})


# --- pupils -----------------------------------------------------------------------------


@router.get("/signin", response_class=HTMLResponse)
def pupil_signin_page(
    request: Request,
    db: Session = Depends(get_db),
    cls: SchoolClass | None = Depends(auth.device_class),
):
    if cls is None:
        return _go("/")
    pupils = auth.class_list(db, cls)
    return templates.TemplateResponse(
        request, "core/pick_name.html", {"school_class": cls, "pupils": pupils}
    )


@router.post("/signin")
def pupil_signin(
    request: Request,
    pupil_id: int = Form(...),
    db: Session = Depends(get_db),
    cls: SchoolClass | None = Depends(auth.device_class),
):
    pupil = db.get(Pupil, pupil_id)
    if cls is None or pupil is None or not pupil.is_active or pupil.class_id != cls.id:
        return _go("/signin")
    response = _go("/pupil")
    auth.sign_in_pupil(request, response, pupil)
    return response


@router.post("/signout")
def pupil_signout():
    response = _go("/signin")
    auth.sign_out_pupil(response)
    return response


@router.get("/pupil", response_class=HTMLResponse)
def pupil_home(
    request: Request,
    db: Session = Depends(get_db),
    pupil: Pupil = Depends(auth.current_pupil),
):
    from mashal.subjects.routes import tiles

    return templates.TemplateResponse(
        request, "core/pupil_home.html", {"pupil": pupil, "subjects": tiles(db)}
    )


# --- teachers ---------------------------------------------------------------------------


@router.get("/teacher/signin", response_class=HTMLResponse)
def teacher_signin_page(request: Request, db: Session = Depends(get_db), error: str = ""):
    teachers = db.scalars(
        select(Teacher).where(Teacher.is_active.is_(True)).order_by(Teacher.name)
    ).all()
    return templates.TemplateResponse(
        request, "core/teacher_signin.html", {"teachers": teachers, "error": error}
    )


@router.post("/teacher/signin")
def teacher_signin(
    request: Request,
    teacher_id: int = Form(...),
    pin: str = Form(...),
    db: Session = Depends(get_db),
):
    # One device guessing PINs across all teachers is slowed down too (mashal.security).
    throttle, device = signin_throttle.for_app(request.app), signin_throttle.client_key(request)
    if throttle.blocked(device):
        return _go("/teacher/signin?error=locked")
    teacher = db.get(Teacher, teacher_id)
    if teacher is None or not teacher.is_active:
        throttle.failed(device)
        return _go("/teacher/signin?error=wrong")
    try:
        ok = auth.check_teacher_pin(db, teacher, pin)
    except auth.PinLocked:
        throttle.failed(device)
        return _go("/teacher/signin?error=locked")
    if not ok:
        throttle.failed(device)
        return _go("/teacher/signin?error=wrong")
    throttle.succeeded(device)
    response = _go("/teacher")
    auth.sign_in_teacher(request, response, teacher)
    return response


@router.post("/teacher/signout")
def teacher_signout():
    response = _go("/teacher/signin")
    auth.sign_out_teacher(response)
    return response


@router.get("/teacher", response_class=HTMLResponse)
def teacher_home(
    request: Request,
    teacher: Teacher = Depends(auth.current_teacher),
    cls: SchoolClass | None = Depends(auth.device_class),
):
    from mashal.subjects.registry import subjects

    return templates.TemplateResponse(
        request,
        "core/teacher_home.html",
        {"teacher": teacher, "device_class": cls, "subjects": subjects().values()},
    )


@router.post("/teacher/device/open")
def open_device(
    request: Request,
    class_id: int = Form(...),
    db: Session = Depends(get_db),
    teacher: Teacher = Depends(auth.current_teacher),
):
    cls = db.get(SchoolClass, class_id)
    if cls is None or cls.school_id != teacher.school_id or not cls.is_active:
        return _go("/teacher")
    if teacher.role != "head" and cls not in teacher.classes:
        return _go("/teacher")
    # The device is handed to pupils, so the teacher is signed out of it.
    response = _go("/signin")
    auth.open_device_for_class(request, response, cls, teacher)
    auth.sign_out_teacher(response)
    return response


@router.post("/teacher/device/close")
def close_device(teacher: Teacher = Depends(auth.current_teacher)):
    response = _go("/teacher")
    auth.close_device(response)
    return response


# Content workflow pages live in their own module; include them here so main.py finds them.
from mashal.core.content_routes import router as _content_router  # noqa: E402

router.include_router(_content_router)

from mashal.core.admin_routes import router as _admin_router  # noqa: E402

router.include_router(_admin_router)
