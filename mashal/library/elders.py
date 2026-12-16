"""Elders' stories: spoken stories recorded with consent, kept on the hub, owned by the village.

docs/DESIGN.md: "Pupils record elders with consent. Recordings stay on the hub and belong to
the village; publishing needs the speaker's and the advisory council's agreement."

Rules this module keeps:
- Nothing is saved without the speaker's consent, given on a paper form or spoken in front
  of a named witness.
- If a pupil made the recording, their guardian's "elder_story_recording" consent must be on
  record (mashal.core.consent).
- Recordings live in MASHAL_DATA_DIR/media/elder_stories, are served only to this school's
  teachers (and its pupils once a teacher shares it with the school), and have no download
  or export route. They are never used to train a model.
- "Publish agreed" needs both the speaker's agreement and the date the village advisory
  council agreed. It only records that; publishing is a separate, deliberate step.
- Withdrawal deletes the recording and the speaker's details at once. The row stays, with
  its history, as proof the request was carried out. The deletion also goes into the hub's
  deletion ledger (mashal.ops), so restoring an older backup cannot bring the recording or
  the speaker's details back: the restore deletes them again.
"""

import json
import secrets
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.consent import has_consent
from mashal.core.models import Pupil, Teacher
from mashal.library.models import ElderStory, ElderStoryEvent
from mashal.ops.config import Paths
from mashal.security.uploads import audio_matches

MEDIA_DIR = "elder_stories"
MAX_BYTES = 60 * 1024 * 1024  # about an hour of compressed speech
AUDIO_TYPES = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".wav": "audio/wav",
}
STATUSES = ("kept", "school", "publish_agreed", "withdrawn")
CONSENT_METHODS = ("paper_form", "verbal_witnessed")


class ElderError(ValueError):
    pass


def media_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "media" / MEDIA_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _log(db: Session, story: ElderStory, teacher: Teacher, action: str, note: str = "") -> None:
    db.add(
        ElderStoryEvent(
            story_id=story.id, action=action, teacher_id=teacher.id, note=note, at=_now()
        )
    )


def _check_date(value: str, what: str) -> str:
    if not value:
        return ""
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ElderError(f"{what} must be a date") from exc


def pupils_with_consent(db: Session, teacher: Teacher) -> list[Pupil]:
    """Pupils of this school whose guardian agreed to elder-story recording."""
    pupils = [p for c in teacher.school.classes if c.is_active for p in c.pupils if p.is_active]
    return sorted(
        (p for p in pupils if has_consent(db, p.id, "elder_story_recording")),
        key=lambda p: p.display_name,
    )


def add(
    db: Session,
    data_dir: Path,
    teacher: Teacher,
    *,
    title: str,
    audio: bytes,
    filename: str,
    consent_method: str,
    consent_witness: str = "",
    speaker_name: str = "",
    show_speaker_name: bool = False,
    village: str = "",
    title_en: str = "",
    recorded_on: str = "",
    recorded_by_pupil_id: int | None = None,
) -> ElderStory:
    if not title.strip():
        raise ElderError("give the story a title")
    if consent_method not in CONSENT_METHODS:
        raise ElderError("record how the speaker gave consent")
    if consent_method == "verbal_witnessed" and not consent_witness.strip():
        raise ElderError("name the witness to the speaker's spoken consent")
    ext = Path(filename).suffix.lower()
    if ext not in AUDIO_TYPES:
        raise ElderError(f"use a sound file ({', '.join(sorted(AUDIO_TYPES))})")
    if not audio:
        raise ElderError("the recording is empty")
    if len(audio) > MAX_BYTES:
        raise ElderError("the recording is too large (60 MB at most)")
    if not audio_matches(ext, audio):
        raise ElderError(f"this file is not a {ext} sound recording")
    if recorded_by_pupil_id is not None:
        pupil = db.get(Pupil, recorded_by_pupil_id)
        if pupil is None or pupil.school_class.school_id != teacher.school_id:
            raise ElderError("no such pupil")
        if not has_consent(db, pupil.id, "elder_story_recording"):
            raise ElderError("this pupil's guardian has not agreed to elder-story recording")
    name = secrets.token_hex(16) + ext
    (media_dir(data_dir) / name).write_bytes(audio)
    story = ElderStory(
        school_id=teacher.school_id,
        title=title.strip(),
        title_en=title_en.strip(),
        village=village.strip(),
        speaker_name=speaker_name.strip(),
        show_speaker_name=show_speaker_name and bool(speaker_name.strip()),
        recorded_by_pupil_id=recorded_by_pupil_id,
        added_by_teacher_id=teacher.id,
        recorded_on=_check_date(recorded_on, "recorded on"),
        audio_file=name,
        audio_type=AUDIO_TYPES[ext],
        consent_method=consent_method,
        consent_witness=consent_witness.strip(),
        status="kept",
        created_at=_now(),
    )
    db.add(story)
    db.flush()
    _log(db, story, teacher, "added", f"consent: {consent_method}")
    return story


def for_school(
    db: Session, school_id: int, statuses: tuple[str, ...] = STATUSES
) -> list[ElderStory]:
    return list(
        db.scalars(
            select(ElderStory)
            .where(ElderStory.school_id == school_id, ElderStory.status.in_(statuses))
            .order_by(ElderStory.id.desc())
        )
    )


def get(db: Session, school_id: int, story_id: int) -> ElderStory | None:
    s = db.get(ElderStory, story_id)
    return s if s is not None and s.school_id == school_id else None


def history(db: Session, story: ElderStory) -> list[ElderStoryEvent]:
    return list(
        db.scalars(
            select(ElderStoryEvent)
            .where(ElderStoryEvent.story_id == story.id)
            .order_by(ElderStoryEvent.id)
        )
    )


def share_with_school(db: Session, story: ElderStory, teacher: Teacher, share: bool) -> None:
    if story.status == "withdrawn":
        raise ElderError("this story was withdrawn")
    if share and story.status == "kept":
        story.status = "school"
        _log(db, story, teacher, "shared_with_school")
    elif not share and story.status in ("school", "publish_agreed"):
        story.status = "kept"
        story.council_agreed_on = ""
        _log(db, story, teacher, "teachers_only")


def agree_publication(
    db: Session,
    story: ElderStory,
    teacher: Teacher,
    *,
    speaker_agreed: bool,
    council_agreed_on: str,
    note: str = "",
) -> None:
    """Record that the speaker and the advisory council agreed to publication."""
    if story.status == "withdrawn":
        raise ElderError("this story was withdrawn")
    if not speaker_agreed:
        raise ElderError("the speaker must agree to publication")
    when = _check_date(council_agreed_on, "the council's date")
    if not when:
        raise ElderError("give the date the village advisory council agreed")
    story.status = "publish_agreed"
    story.council_agreed_on = when
    story.council_note = note.strip()
    _log(db, story, teacher, "publication_agreed", f"council {when}")


def _ledger(data_dir: Path, story: ElderStory) -> None:
    """Note the deletion in the ops deletion ledger (ids and paths only), so a restore from an
    older backup deletes the recording and the story's row again."""
    ledger = Paths(Path(), Path(data_dir), Path(data_dir) / "mashal.db").ledger
    ledger.parent.mkdir(parents=True, exist_ok=True)
    at = _now().isoformat(timespec="seconds")
    entries: list[dict] = []
    if story.audio_file:
        entries.append({"at": at, "file": f"media/{MEDIA_DIR}/{story.audio_file}"})
    entries.append({"at": at, "table": ElderStory.__tablename__, "id_column": "id", "id": story.id})
    with ledger.open("a") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")


def withdraw(
    db: Session, data_dir: Path, story: ElderStory, teacher: Teacher, note: str = ""
) -> None:
    """The speaker (or their family) asked for the story to be removed."""
    _ledger(data_dir, story)
    if story.audio_file:
        (media_dir(data_dir) / story.audio_file).unlink(missing_ok=True)
    story.audio_file = ""
    story.speaker_name = ""
    story.show_speaker_name = False
    story.consent_witness = ""
    story.village = ""
    story.status = "withdrawn"
    _log(db, story, teacher, "withdrawn", note.strip())


def audio_path(data_dir: Path, story: ElderStory) -> Path | None:
    if story.status == "withdrawn" or not story.audio_file:
        return None
    path = media_dir(data_dir) / story.audio_file
    return path if path.is_file() else None


def speaker_label(story: ElderStory) -> str:
    return story.speaker_name if story.show_speaker_name else ""
