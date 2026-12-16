"""Check that an uploaded file is what its name says.

An elder's recording is stored under a random name and served back with the audio type its
extension gives. A file that is really a web page or a program, renamed to .mp3, is refused here,
and the nosniff header (mashal.security.middleware) stops a browser guessing its type.
"""

from __future__ import annotations


def _webm(b: bytes) -> bool:
    return b.startswith(b"\x1a\x45\xdf\xa3")


def _ogg(b: bytes) -> bool:
    return b.startswith(b"OggS")


def _mp3(b: bytes) -> bool:
    return b.startswith(b"ID3") or (len(b) > 1 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0)


def _mp4(b: bytes) -> bool:
    return len(b) >= 12 and b[4:8] == b"ftyp"


def _aac(b: bytes) -> bool:
    return b.startswith(b"ID3") or (len(b) > 1 and b[0] == 0xFF and (b[1] & 0xF6) == 0xF0)


def _wav(b: bytes) -> bool:
    return len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WAVE"


AUDIO_SIGNATURES = {
    ".webm": _webm,
    ".ogg": _ogg,
    ".oga": _ogg,
    ".mp3": _mp3,
    ".m4a": _mp4,
    ".aac": _aac,
    ".wav": _wav,
}


def audio_matches(ext: str, data: bytes) -> bool:
    """True if `data` starts the way a file with extension `ext` must start."""
    check = AUDIO_SIGNATURES.get(ext.lower())
    return bool(check and check(data[:16]))
