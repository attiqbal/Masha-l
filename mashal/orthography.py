"""Pashto house spelling (orthography) and spelling-neutral folding for matching.

Pashto has two written standards (docs/context/LANGUAGE_GUIDE.md §2):

- ``peshawar``: the Pakistani standard of the Pashto Academy, Peshawar, used in Khyber
  Pakhtunkhwa. Word-final *-ay* is ے (سړے "man"), word-final *-i* is ی (سړی "of the man"),
  word-final *-ə* is ۀ (زړۀ "heart").
- ``afghan``: the Academy of Sciences of Afghanistan standard. Word-final *-ay* is ی (سړی),
  *-i* is ي (سړي), *-ə* is ه (زړه).

A hub picks one with ``MASHAL_ORTHOGRAPHY`` (default ``peshawar``, the spelling of KP schools).
The setting decides which letters teachers may type: an ``afghan`` hub refuses ے and ۀ, a
``peshawar`` hub accepts them. The bundled content is written in Peshawar spelling.

Whatever the setting, ``fold`` maps both standards onto one form, so search and the marking
rules never call a pupil's answer wrong because of a spelling convention.
"""

import os
import unicodedata

PESHAWAR = "peshawar"
AFGHAN = "afghan"
ORTHOGRAPHIES = (PESHAWAR, AFGHAN)
DEFAULT = PESHAWAR
# The spelling the content shipped with Masha'l is written in.
BUNDLED = PESHAWAR

YE_BARREE = "ے"  # ے
HEH_YEH = "ۀ"  # ۀ (Pashto: final -ə in Peshawar spelling)
HAMZA_ABOVE = "ٔ"
ZWNJ = "‌"

# Letters only one standard uses: an "afghan" hub refuses these.
PESHAWAR_ONLY = {
    YE_BARREE: "Peshawar ye (ے); in Afghan spelling write ی",
    HEH_YEH: "Peshawar final -ə (ۀ); in Afghan spelling write ه",
}

# ۂ (Urdu heh goal with hamza) is what Urdu keyboards type for ۀ.
_FOLD = str.maketrans(
    {YE_BARREE: "\u06cc", "\u064a": "\u06cc", HEH_YEH: "\u0647", "\u06c2": "\u0647", ZWNJ: None}
)


def current() -> str:
    """The hub's house spelling, from MASHAL_ORTHOGRAPHY (default peshawar)."""
    raw = (os.environ.get("MASHAL_ORTHOGRAPHY") or DEFAULT).strip().lower()
    if raw not in ORTHOGRAPHIES:
        allowed = ", ".join(ORTHOGRAPHIES)
        raise ValueError(f"MASHAL_ORTHOGRAPHY must be one of {allowed}, not {raw!r}")
    return raw


def refused_letters(orthography: str | None = None) -> dict[str, str]:
    """Letters this house spelling refuses, with the reason shown to the teacher."""
    return dict(PESHAWAR_ONLY) if (orthography or current()) == AFGHAN else {}


def fold(text: str) -> str:
    """One spelling for both standards, for matching only (never for display).

    ے and ي become ی; ۀ (also هٔ and the Urdu ۂ) becomes ه; zero-width non-joiners
    are dropped. Text is NFC-normalised first.
    """
    text = unicodedata.normalize("NFC", text or "")
    text = text.replace("ه" + HAMZA_ABOVE, "ه")
    return text.translate(_FOLD)
