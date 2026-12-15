"""Who is using this device.

Three signed cookies, each with one job:

- ``mashal_teacher``: a teacher signed in with their PIN (8 hours).
- ``mashal_device``: a teacher opened this shared device for one class (until the day ends).
- ``mashal_pupil``: a pupil picked their name from that class list. No password.

A pupil can only pick a name from the class the device was opened for, so a child cannot
sign in as someone in another class.
"""

from datetime import UTC, datetime, timedelta

from fastapi import Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.core.security import LOCKOUT_MINUTES, MAX_FAILED_PINS, sign, unsign, verify_pin
from mashal.db import get_db

TEACHER_COOKIE = "mashal_teacher"
DEVICE_COOKIE = "mashal_device"
PUPIL_COOKIE = "mashal_pupil"
TEACHER_MAX_AGE = 8 * 3600
DEVICE_MAX_AGE = 10 * 3600
PUPIL_MAX_AGE = 3 * 3600


class AuthRequired(Exception):
    """Raised by the dependencies below; turned into a redirect to the right sign-in page."""

    def __init__(self, who: str) -> None:
        self.who = who


class PinLocked(Exception):
    pass


def _secret(request: Request) -> bytes:
    return request.app.state.secret_key


def _set(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(name, value, max_age=max_age, httponly=True, samesite="strict")


# --- teachers ---------------------------------------------------------------------------


def check_teacher_pin(db: Session, teacher: Teacher, pin: str) -> bool:
    """Verify a PIN, counting failures. After MAX_FAILED_PINS the teacher is locked out."""
    now = datetime.now(UTC)
    locked = teacher.locked_until
    if locked is not None and locked.tzinfo is None:
        locked = locked.replace(tzinfo=UTC)
    if locked is not None and locked > now:
        raise PinLocked()
    if verify_pin(pin, teacher.pin_hash):
        teacher.failed_pin_attempts = 0
        teacher.locked_until = None
        db.commit()
        return True
    teacher.failed_pin_attempts += 1
    if teacher.failed_pin_attempts >= MAX_FAILED_PINS:
        teacher.failed_pin_attempts = 0
        teacher.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
    db.commit()
    return False


def sign_in_teacher(request: Request, response: Response, teacher: Teacher) -> None:
    _set(
        response,
        TEACHER_COOKIE,
        sign(_secret(request), {"tid": teacher.id}, TEACHER_MAX_AGE),
        TEACHER_MAX_AGE,
    )


def sign_out_teacher(response: Response) -> None:
    response.delete_cookie(TEACHER_COOKIE)


def optional_teacher(request: Request, db: Session = Depends(get_db)) -> Teacher | None:
    data = unsign(_secret(request), request.cookies.get(TEACHER_COOKIE))
    if not data:
        return None
    teacher = db.get(Teacher, data.get("tid"))
    return teacher if teacher and teacher.is_active else None


def current_teacher(teacher: Teacher | None = Depends(optional_teacher)) -> Teacher:
    if teacher is None:
        raise AuthRequired("teacher")
    return teacher


# --- shared devices ---------------------------------------------------------------------


def open_device_for_class(
    request: Request, response: Response, school_class: SchoolClass, teacher: Teacher
) -> None:
    token = sign(_secret(request), {"cid": school_class.id, "by": teacher.id}, DEVICE_MAX_AGE)
    _set(response, DEVICE_COOKIE, token, DEVICE_MAX_AGE)
    response.delete_cookie(PUPIL_COOKIE)


def close_device(response: Response) -> None:
    response.delete_cookie(DEVICE_COOKIE)
    response.delete_cookie(PUPIL_COOKIE)


def device_class(request: Request, db: Session = Depends(get_db)) -> SchoolClass | None:
    data = unsign(_secret(request), request.cookies.get(DEVICE_COOKIE))
    if not data:
        return None
    cls = db.get(SchoolClass, data.get("cid"))
    return cls if cls and cls.is_active else None


# --- pupils -----------------------------------------------------------------------------


def class_list(db: Session, school_class: SchoolClass) -> list[Pupil]:
    return list(
        db.scalars(
            select(Pupil)
            .where(Pupil.class_id == school_class.id, Pupil.is_active.is_(True))
            .order_by(Pupil.display_name)
        )
    )


def sign_in_pupil(request: Request, response: Response, pupil: Pupil) -> None:
    token = sign(_secret(request), {"pid": pupil.id, "cid": pupil.class_id}, PUPIL_MAX_AGE)
    _set(response, PUPIL_COOKIE, token, PUPIL_MAX_AGE)


def sign_out_pupil(response: Response) -> None:
    response.delete_cookie(PUPIL_COOKIE)


def optional_pupil(
    request: Request,
    db: Session = Depends(get_db),
    cls: SchoolClass | None = Depends(device_class),
) -> Pupil | None:
    data = unsign(_secret(request), request.cookies.get(PUPIL_COOKIE))
    if not data or cls is None or data.get("cid") != cls.id:
        return None
    pupil = db.get(Pupil, data.get("pid"))
    if pupil is None or not pupil.is_active or pupil.class_id != cls.id:
        return None
    return pupil


def current_pupil(pupil: Pupil | None = Depends(optional_pupil)) -> Pupil:
    """Dependency for pupil pages (library, practice)."""
    if pupil is None:
        raise AuthRequired("pupil")
    return pupil
