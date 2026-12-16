"""Audio slots: a teacher records each card, so a child who cannot yet read hears it.

Tablets have no Pashto text-to-speech voice, so every sound a pupil hears is a teacher's
recording, made in the browser (over the hub's HTTPS address) or uploaded from a phone. These
are adults' recordings of letters and words, never children's. A card with no recording simply
has no speaker button, and its "listen" practice items are left out.

Files live under data/media/starter_audio with random names; the file type is checked against
its contents (mashal.security.uploads) before it is kept.
"""

import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import Teacher
from mashal.library.elders import AUDIO_TYPES
from mashal.library.language import text_hash
from mashal.security.uploads import audio_matches
from mashal.subjects.starter.decks import DECK_TYPES, Card, Deck
from mashal.subjects.starter.models import StarterClip

MAX_CLIP_BYTES = 2 * 1024 * 1024  # a card is a few seconds
MEDIA_DIR = "starter_audio"


class AudioError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def media_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "media" / MEDIA_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def clips(db: Session, deck: str) -> dict[str, StarterClip]:
    """All of a deck type's recordings, current or not, by card key."""
    rows = db.scalars(select(StarterClip).where(StarterClip.deck == deck))
    return {c.card_key: c for c in rows}


def is_current(clip: StarterClip | None, card: Card) -> bool:
    return clip is not None and clip.text_hash == text_hash(card.say)


def current(db: Session, deck: Deck) -> dict[str, StarterClip]:
    """Recordings that still say what the card says, by card key."""
    have = clips(db, deck.type.key)
    return {c.key: have[c.key] for c in deck.cards if is_current(have.get(c.key), c)}


def urls(db: Session, deck: Deck) -> dict[str, str]:
    """Card key -> URL of its recording. A new recording gets a new file name, so a URL can
    be cached for good."""
    return {k: f"/subjects/starter/audio/{c.file}" for k, c in current(db, deck).items()}


def save(
    db: Session, data_dir: Path, teacher: Teacher, deck: Deck, key: str, filename: str, data: bytes
) -> StarterClip:
    card = deck.card(key)
    if deck.type.key not in DECK_TYPES or card is None:
        raise AudioError("no such card")
    ext = Path(filename or "").suffix.lower()
    if ext not in AUDIO_TYPES:
        raise AudioError(f"use a sound file ({', '.join(sorted(AUDIO_TYPES))})")
    if not data:
        raise AudioError("the recording is empty")
    if len(data) > MAX_CLIP_BYTES:
        raise AudioError("the recording is too long for one card")
    if not audio_matches(ext, data):
        raise AudioError(f"this file is not a {ext} sound file")
    folder = os.path.normpath(media_dir(data_dir))
    name = f"{deck.type.key}-{secrets.token_hex(6)}{ext}"
    target = os.path.normpath(os.path.join(folder, name))
    if not target.startswith(folder + os.sep):
        raise AudioError("no such card")
    Path(target).write_bytes(data)
    old = db.get(StarterClip, (deck.type.key, key))
    if old is not None:
        (media_dir(data_dir) / old.file).unlink(missing_ok=True)
        db.delete(old)
        db.flush()
    clip = StarterClip(
        deck=deck.type.key,
        card_key=key,
        file=name,
        mime=AUDIO_TYPES[ext],
        text_hash=text_hash(card.say),
        teacher_id=teacher.id,
        recorded_at=_now(),
    )
    db.add(clip)
    db.flush()
    return clip


def delete(db: Session, data_dir: Path, deck: str, key: str) -> None:
    clip = db.get(StarterClip, (deck, key))
    if clip is not None:
        (media_dir(data_dir) / clip.file).unlink(missing_ok=True)
        db.delete(clip)
        db.flush()


def path_of(db: Session, data_dir: Path, file: str) -> tuple[Path, str] | None:
    clip = db.scalars(select(StarterClip).where(StarterClip.file == file)).first()
    if clip is None:
        return None
    path = media_dir(data_dir) / clip.file
    return (path, clip.mime) if path.is_file() else None
