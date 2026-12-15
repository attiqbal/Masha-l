"""Guardian consent: record, withdraw and check. History is append-only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import CONSENT_KINDS, CONSENT_METHODS, GuardianConsent, Teacher


def record_consent(
    db: Session,
    *,
    pupil_id: int,
    kind: str,
    granted: bool,
    method: str,
    teacher: Teacher,
    guardian_name: str = "",
    form_version: str = "",
    note: str = "",
) -> GuardianConsent:
    if kind not in CONSENT_KINDS:
        raise ValueError(f"unknown consent kind {kind!r}")
    if method not in CONSENT_METHODS:
        raise ValueError(f"unknown consent method {method!r}")
    row = GuardianConsent(
        pupil_id=pupil_id,
        kind=kind,
        granted=granted,
        method=method,
        guardian_name=guardian_name,
        form_version=form_version,
        recorded_by_teacher_id=teacher.id,
        note=note,
    )
    db.add(row)
    db.flush()
    return row


def has_consent(db: Session, pupil_id: int, kind: str) -> bool:
    """True only if the latest record for this pupil and kind grants consent. No record = no."""
    latest = db.scalars(
        select(GuardianConsent)
        .where(GuardianConsent.pupil_id == pupil_id, GuardianConsent.kind == kind)
        .order_by(GuardianConsent.id.desc())
        .limit(1)
    ).first()
    return bool(latest and latest.granted)
