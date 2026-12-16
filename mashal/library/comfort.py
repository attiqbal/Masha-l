"""Reading comfort for weak readers: larger text, high contrast and talking buttons.

- **Text size** scales every pupil page (not just the story text): normal, large, larger.
- **High contrast**: black on white, strong borders, no pale greys.
- **Talking buttons**: a speaker button next to each screen label plays a teacher's recording
  of it, and practice reads each question aloud, so a child who cannot yet read the screen
  can still find their way. Labels are recorded by teachers at /library/teacher/voices,
  because cheap tablets have no Pashto text-to-speech voice. A label with no recording simply
  has no speaker button.

Preferences are kept per pupil on the hub, so they follow the child to any tablet. A pupil
changes them from the "Aa" panel; a teacher can set them on the pupil's page.
"""

import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import Pupil, Teacher
from mashal.library import strings
from mashal.library.elders import AUDIO_TYPES
from mashal.library.language import text_hash
from mashal.library.models import PupilPrefs, VoiceClip
from mashal.security.uploads import audio_matches

SIZES = (0, 1, 2)
MAX_CLIP_BYTES = 2 * 1024 * 1024  # a label is a few seconds
MEDIA_DIR = "ui_voice"


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def prefs_of(db: Session, pupil: Pupil) -> PupilPrefs:
    """The pupil's preferences, or the defaults (not saved) if none were ever set."""
    return db.get(PupilPrefs, pupil.id) or PupilPrefs(
        pupil_id=pupil.id, text_size=0, high_contrast=False, talking=False, set_by="pupil"
    )


def set_prefs(
    db: Session,
    pupil: Pupil,
    *,
    text_size: int | None = None,
    high_contrast: bool | None = None,
    talking: bool | None = None,
    by: str = "pupil",
) -> PupilPrefs:
    if text_size is not None and text_size not in SIZES:
        raise ValueError("text size must be 0, 1 or 2")
    row = db.get(PupilPrefs, pupil.id)
    if row is None:
        row = PupilPrefs(pupil_id=pupil.id, text_size=0, high_contrast=False, talking=False)
        db.add(row)
    if text_size is not None:
        row.text_size = text_size
    if high_contrast is not None:
        row.high_contrast = high_contrast
    if talking is not None:
        row.talking = talking
    row.set_by = by
    row.updated_at = _now()
    db.flush()
    return row


# ---- voice clips for screen labels ------------------------------------------------------------


def media_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "media" / MEDIA_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def clips(db: Session) -> dict[str, VoiceClip]:
    """Clips whose label text has not changed since they were recorded."""
    out = {}
    for c in db.scalars(select(VoiceClip)):
        if c.key in strings.UI and c.text_hash == text_hash(strings.ps(c.key)):
            out[c.key] = c
    return out


def all_clips(db: Session) -> dict[str, VoiceClip]:
    return {c.key: c for c in db.scalars(select(VoiceClip))}


def voice_urls(db: Session) -> dict[str, str]:
    """Label key -> URL of its clip, for the pages. The clip's file name changes with each
    recording, so the URL can be cached for good."""
    return {k: f"/library/voice/{c.file}" for k, c in clips(db).items()}


def save_clip(
    db: Session, data_dir: Path, teacher: Teacher, key: str, filename: str, audio: bytes
) -> VoiceClip:
    if key not in strings.UI:
        raise ValueError("no such label")
    ext = Path(filename or "").suffix.lower()
    if ext not in AUDIO_TYPES:
        raise ValueError(f"use a sound file ({', '.join(sorted(AUDIO_TYPES))})")
    if not audio:
        raise ValueError("the recording is empty")
    if len(audio) > MAX_CLIP_BYTES:
        raise ValueError("the recording is too long for a label")
    if not audio_matches(ext, audio):
        raise ValueError(f"this file is not a {ext} sound file")
    name = f"{key}-{secrets.token_hex(4)}{ext}"
    folder = os.path.normpath(media_dir(data_dir))
    target = os.path.normpath(os.path.join(folder, name))
    if not target.startswith(folder + os.sep):
        raise ValueError("no such label")
    Path(target).write_bytes(audio)
    old = db.get(VoiceClip, key)
    if old is not None:
        (media_dir(data_dir) / old.file).unlink(missing_ok=True)
        db.delete(old)
        db.flush()
    clip = VoiceClip(
        key=key,
        file=name,
        mime=AUDIO_TYPES[ext],
        text_hash=text_hash(strings.ps(key)),
        teacher_id=teacher.id,
        recorded_at=_now(),
    )
    db.add(clip)
    db.flush()
    return clip


def delete_clip(db: Session, data_dir: Path, key: str) -> None:
    clip = db.get(VoiceClip, key)
    if clip is not None:
        (media_dir(data_dir) / clip.file).unlink(missing_ok=True)
        db.delete(clip)
        db.flush()


def clip_path(db: Session, data_dir: Path, file: str) -> tuple[Path, str] | None:
    clip = db.scalars(select(VoiceClip).where(VoiceClip.file == file)).first()
    if clip is None:
        return None
    path = media_dir(data_dir) / clip.file
    return (path, clip.mime) if path.is_file() else None
