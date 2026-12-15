"""Hook for recording a reading check, with immediate deletion. Off by default.

Nothing in the reading check needs audio: the teacher's taps are the record.
This hook exists so a later, separately tested feature (for example teacher
replay of a hard word, or the reading-assist speech model once it passes its
release test) can use the audio for the length of one check and no longer.

Rules this module enforces:

- Recording is off unless the hub operator switches it on (``enabled=True``).
- A pupil is recorded only while their guardian's "reading_recording" consent stands
  (``mashal.core.consent.has_consent``); the caller passes that answer in.
- Audio is only ever written to one private folder on the hub, never to the
  database, and the file path is never stored anywhere.
- The file is deleted as soon as the ``with`` block ends, whether it ended
  normally or with an error.
- ``purge_leftovers`` runs at start-up and deletes anything left behind by a
  power cut, so nothing survives a restart.
- Children's recordings are never published or used to train a model.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SUFFIX = ".rcaudio"


class RecordingDisabled(RuntimeError):
    pass


class NoConsent(RuntimeError):
    pass


CONSENT_KIND = "reading_recording"


class RecordingPolicy:
    def __init__(
        self, folder: str | os.PathLike, enabled: bool = False, max_bytes: int = 5_000_000
    ):
        self.folder = Path(folder)
        self.enabled = enabled
        self.max_bytes = max_bytes

    def _ensure_folder(self) -> None:
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)

    @contextmanager
    def ephemeral(self, audio: bytes, *, consent: bool) -> Iterator[Path]:
        """Hold one check's audio in a private file for the length of the block, then delete it.

        ``consent`` is ``has_consent(db, pupil_id, CONSENT_KIND)`` for the pupil recorded.
        """
        if not self.enabled:
            raise RecordingDisabled("recording is switched off on this hub")
        if consent is not True:
            raise NoConsent("no guardian consent to record this pupil")
        if len(audio) > self.max_bytes:
            raise ValueError("recording is too long")
        self._ensure_folder()
        path = self.folder / (secrets.token_hex(16) + SUFFIX)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(audio)
            yield path
        finally:
            _delete(path)

    def purge_leftovers(self) -> int:
        """Delete any audio left from an interrupted check. Returns how many files were removed."""
        if not self.folder.exists():
            return 0
        removed = 0
        for p in self.folder.glob("*" + SUFFIX):
            _delete(p)
            removed += 1
        return removed


def _delete(path: Path) -> None:
    try:
        # Overwrite before unlinking so the bytes are not left in the file's blocks.
        size = path.stat().st_size
        with open(path, "r+b") as f:
            f.write(b"\0" * size)
            f.flush()
            os.fsync(f.fileno())
    except FileNotFoundError:
        return
    except OSError:
        pass
    path.unlink(missing_ok=True)
