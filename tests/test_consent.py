import pytest
from sqlalchemy import select

from mashal.core.consent import has_consent, record_consent
from mashal.core.models import GuardianConsent, Pupil, Teacher


def test_consent_latest_record_wins(db, demo):
    teacher = db.scalars(select(Teacher)).first()
    pupil = db.scalars(select(Pupil)).first()
    assert not has_consent(db, pupil.id, "reading_recording")  # no record means no
    record_consent(
        db,
        pupil_id=pupil.id,
        kind="reading_recording",
        granted=True,
        method="paper_form",
        teacher=teacher,
        guardian_name="Father",
    )
    assert has_consent(db, pupil.id, "reading_recording")
    record_consent(
        db,
        pupil_id=pupil.id,
        kind="reading_recording",
        granted=False,
        method="verbal_witnessed",
        teacher=teacher,
    )
    assert not has_consent(db, pupil.id, "reading_recording")
    # History is kept, never overwritten.
    assert len(db.scalars(select(GuardianConsent)).all()) == 2


def test_consent_rejects_unknown_kind(db, demo):
    teacher = db.scalars(select(Teacher)).first()
    with pytest.raises(ValueError):
        record_consent(
            db, pupil_id=1, kind="marketing", granted=True, method="paper_form", teacher=teacher
        )
