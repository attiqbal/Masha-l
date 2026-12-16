"""Who is using this device.

Three signed cookies, each with one job:

- ``mashal_teacher``: a teacher signed in with their PIN. It ends after 8 hours, after
  ``TEACHER_IDLE_MINUTES`` without a page load, and as soon as the teacher's PIN is changed.
- ``mashal_device``: a teacher opened this shared device for one class (until the day ends).
- ``mashal_pupil``: a pupil picked their name from that class list. No password.

A pupil can only pick a name from the class the device was opened for, so a child cannot
sign in as someone in another class.
"""

import hashlib
import hmac
import os
import time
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
# A teacher who walks away from a shared tablet is signed out after this long without a page.
TEACHER_IDLE_MINUTES = int(os.environ.get("MASHAL_TEACHER_IDLE_MINUTES", "30"))
# Repeated lock-outs double in length, up to a day.
MAX_LOCKOUT_MINUTES = 24 * 60


class AuthRequired(Exception):
    """Raised by the dependencies below; turned into a redirect to the right sign-in page."""

    def __init__(self, who: str) -> None:
        self.who = who


class PinLocked(Exception):
    pass


def _secret(request: Request) -> bytes:
    return request.app.state.secret_key


def _set(response: Response, name: str, value: str, max_age: int, secure: bool = False) -> None:
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, samesite="strict", secure=secure
    )


def _https(request: Request) -> bool:
    return request.url.scheme == "https"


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
    # The count is kept across lock-outs (only a right PIN or a PIN reset clears it), so each
    # further lock-out is twice as long: 15 min, 30 min, 1 h ... up to a day. A 4-digit PIN
    # then takes years, not days, to guess.
    teacher.failed_pin_attempts += 1
    if teacher.failed_pin_attempts % MAX_FAILED_PINS == 0:
        teacher.locked_until = now + lockout_length(teacher.failed_pin_attempts)
    db.commit()
    return False


def lockout_length(failed_attempts: int) -> timedelta:
    rounds = max(1, failed_attempts // MAX_FAILED_PINS)
    minutes = min(LOCKOUT_MINUTES * 2 ** min(rounds - 1, 16), MAX_LOCKOUT_MINUTES)
    return timedelta(minutes=minutes)


def pin_version(secret: bytes, teacher: Teacher) -> str:
    """Changes whenever the teacher's PIN changes, so a new PIN ends every old session."""
    return hmac.new(secret, teacher.pin_hash.encode(), hashlib.sha256).hexdigest()[:16]


def teacher_token(secret: bytes, payload: dict) -> tuple[str, int]:
    """Sign a teacher session payload; the absolute end (``st`` + 8 h) never moves."""
    left = int(payload["st"]) + TEACHER_MAX_AGE - int(time.time())
    return sign(secret, payload, max(left, 0)), max(left, 0)


def teacher_session_live(data: dict | None, now: float | None = None) -> bool:
    if not data or "st" not in data or "seen" not in data:
        return False
    now = time.time() if now is None else now
    return now - data["seen"] <= TEACHER_IDLE_MINUTES * 60 and now - data["st"] <= TEACHER_MAX_AGE


def sign_in_teacher(request: Request, response: Response, teacher: Teacher) -> None:
    now = int(time.time())
    payload = {
        "tid": teacher.id,
        "pv": pin_version(_secret(request), teacher),
        "st": now,
        "seen": now,
    }
    token, max_age = teacher_token(_secret(request), payload)
    _set(response, TEACHER_COOKIE, token, max_age, secure=_https(request))


def sign_out_teacher(response: Response) -> None:
    response.delete_cookie(TEACHER_COOKIE)


def optional_teacher(request: Request, db: Session = Depends(get_db)) -> Teacher | None:
    data = unsign(_secret(request), request.cookies.get(TEACHER_COOKIE))
    if not teacher_session_live(data):
        return None
    teacher = db.get(Teacher, data.get("tid"))
    if teacher is None or not teacher.is_active:
        return None
    if not hmac.compare_digest(str(data.get("pv", "")), pin_version(_secret(request), teacher)):
        return None
    return teacher


def current_teacher(teacher: Teacher | None = Depends(optional_teacher)) -> Teacher:
    if teacher is None:
        raise AuthRequired("teacher")
    return teacher


# --- shared devices ---------------------------------------------------------------------


def open_device_for_class(
    request: Request, response: Response, school_class: SchoolClass, teacher: Teacher
) -> None:
    token = sign(_secret(request), {"cid": school_class.id, "by": teacher.id}, DEVICE_MAX_AGE)
    _set(response, DEVICE_COOKIE, token, DEVICE_MAX_AGE, secure=_https(request))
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
    _set(response, PUPIL_COOKIE, token, PUPIL_MAX_AGE, secure=_https(request))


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
