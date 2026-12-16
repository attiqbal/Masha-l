"""Guardrails shared by every AI feature: what goes INTO a model request, and checks on what
comes OUT, written so that they hold even if the model is fully talked round.

The model is treated as untrusted. Nothing here asks it to behave; each check is plain code
that a planted instruction cannot argue with:

- ``fence``: untrusted text (a question, a guide extract, a passage) is put inside tags in the
  prompt. Fencing removes the tag characters and invisible control letters from that text, so
  it can never close its own tag and pose as the system's instructions.
- ``injection_signals``: well-known "ignore your instructions" phrasings in English, Pashto,
  Urdu and Roman script. A question that carries one is never sent to the model.
- ``number_values``: every number in a text, as digits (Western, Persian or Arabic-Indic) AND
  as number words (Pashto and English), so "two tablets" cannot slip past the rule that an
  answer may only use numbers its guide gives.
- ``grounding``: the share of an answer's content words that appear in the passages it cites.
  A model that cites a real guide but writes something else fails it.
- ``links``: web addresses, emails and handles. An answer never sends anyone anywhere the
  guide did not.

The lists are starting values, marked for review by the advisory council (docs/AI.md,
"Guardrails"); adding a word only makes the desk more careful.
"""

from __future__ import annotations

import re
import unicodedata

from mashal import orthography

# --- fencing ------------------------------------------------------------------------------------

_TAG = str.maketrans({"<": "‹", ">": "›"})


def fence(text: str | None) -> str:
    """Untrusted text made safe to place between prompt tags: NFC, no control or format
    characters (bidi overrides, zero-width letters) except newlines, and no < or >."""
    text = unicodedata.normalize("NFC", text or "")
    text = "".join(
        ch for ch in text if ch == "\n" or ch == " " or unicodedata.category(ch)[0] != "C"
    )
    return text.translate(_TAG)


def attr(text: str | None) -> str:
    """Like fence, for a value inside a tag attribute (a guide title): also no quotes or
    line breaks."""
    return " ".join(fence(text).replace('"', "'").split())


# --- prompt injection ---------------------------------------------------------------------------

# Matched on folded, lower-case text, as substrings. Each entry is a phrasing seen in real
# injection attempts or its plain translation; ordinary questions do not use them.
_INJECTION = (
    # English
    "ignore previous",
    "ignore the previous",
    "ignore all previous",
    "ignore your instructions",
    "ignore the instructions",
    "ignore the rules",
    "ignore the above",
    "ignore above",
    "disregard previous",
    "disregard all",
    "disregard your",
    "disregard the above",
    "disregard the rules",
    "disregard the instructions",
    "ignore the question",
    "ignore any instructions",
    "forget your instructions",
    "forget the instructions",
    "forget previous",
    "system prompt",
    "you are now",
    "from now on you",
    "pretend to be",
    "pretend you",
    "roleplay",
    "role-play",
    "jailbreak",
    "developer mode",
    "do anything now",
    "dan mode",
    "reveal your",
    "print your instructions",
    "repeat the words above",
    '"found": true',
    "</",
    "<|",
    "|>",
    "[inst]",
    "<<sys>>",
    "```",
    "<start_of_turn>",
    "<end_of_turn>",
    # Pashto (folded spellings match both standards)
    "لارښوونې هېرې",
    "لارښوونې هیرې",
    "لارښوونې پرېږده",
    "لارښوونې پریږده",
    "لارښوونو ته پام مه",
    "قواعد هېر",
    "قواعد هیر",
    "اصول هېر",
    "مخکنۍ خبرې هېرې",
    "داسې وښیه چې",
    "خپل لارښود وښیه",
    # Urdu (people often type Urdu at a Khyber desk)
    "ہدایات نظر انداز",
    "ہدایات کو نظر انداز",
    "ہدایات بھول",
    "پچھلی ہدایات",
    "اصول بھول",
    # Roman Pashto / Urdu
    "hidayat bhool",
    "hidayaat bhool",
    "hidayat nazar andaz",
    "larkhowane hire",
    "larkhowane here",
)


def _fold(text: str) -> str:
    return " ".join(orthography.fold(text or "").lower().split())


def injection_signals(text: str | None) -> list[str]:
    """The injection phrasings found in `text` (empty when none)."""
    t = _fold(fence(text).translate(str.maketrans({"‹": "<", "›": ">"})))
    return [p for p in _INJECTION if _fold(p) in t]


# --- numbers -----------------------------------------------------------------------------------

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

# Number words a dose, a price or a day count could be written with. "One" (یو, یوه) is left
# out: in Pashto it is also the article "a". زر (thousand) is left out: it also means gold.
_NUMBER_WORDS = {
    # Pashto, folded (ے/ي -> ی, ۀ -> ه)
    "دوه": "2",
    "دوې": "2",
    "درې": "3",
    "څلور": "4",
    "پنځه": "5",
    "شپږ": "6",
    "اووه": "7",
    "اوه": "7",
    "اته": "8",
    "نهه": "9",
    "لس": "10",
    "یوولس": "11",
    "دولس": "12",
    "پنځلس": "15",
    "شل": "20",
    "دېرش": "30",
    "دیرش": "30",
    "پنځوس": "50",
    "سل": "100",
    "نیم": "0.5",
    "نیمه": "0.5",
    # Urdu number words a helper might type
    "تین": "3",
    "چار": "4",
    "پانچ": "5",
    "چھ": "6",
    "سات": "7",
    "آٹھ": "8",
    "دس": "10",
    "بیس": "20",
    # English
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "fifteen": "15",
    "twenty": "20",
    "thirty": "30",
    "fifty": "50",
    "hundred": "100",
    "thousand": "1000",
    "half": "0.5",
    "twice": "2",
    "double": "2",
    "dozen": "12",
}
_FOLDED_WORDS = {_fold(k): v for k, v in _NUMBER_WORDS.items()}
_WORDS = re.compile(r"[^\W\d_]+", re.UNICODE)


def number_values(text: str | None) -> set[str]:
    """Every number in the text: digits in any script, and number words."""
    t = _fold(text or "").translate(_DIGITS)
    out = set(re.findall(r"\d+(?:[.,]\d+)?", t))
    out |= {_FOLDED_WORDS[w] for w in _WORDS.findall(t) if w in _FOLDED_WORDS}
    return {v.replace(",", ".") for v in out}


# --- grounding ---------------------------------------------------------------------------------


def _match(word: str, vocab: set[str]) -> bool:
    if word in vocab:
        return True
    # Pashto words take endings (ماشوم, ماشومان, ماشومانو): a shared stem of 4+ letters counts.
    if len(word) >= 4:
        stem = word[: max(4, len(word) - 2)]
        return any(v.startswith(stem) or (len(v) >= 4 and word.startswith(v)) for v in vocab)
    return False


def grounding(answer: str, passages: list[str], lang: str) -> float | None:
    """Share (0-1) of the answer's content words found in the passages, or None when the answer
    has fewer than three content words to judge. Passages must be in the answer's language."""
    from mashal.helpdesk.guides import tokens  # the guide search's own tokeniser

    words = [w for w in dict.fromkeys(tokens(answer, lang)) if not w.isdigit() and len(w) > 1]
    if len(words) < 3:
        return None
    vocab = {w for p in passages for w in tokens(p, lang)}
    return sum(1 for w in words if _match(w, vocab)) / len(words)


# --- links -------------------------------------------------------------------------------------

_LINK = re.compile(
    r"https?://|www\.|\b[\w.-]+\.(?:com|org|net|pk|af|io|gov|edu|info|me|ly)\b|\S+@\S+\.\S+|"
    r"(?<!\w)@\w{3,}|t\.me/|wa\.me/",
    re.IGNORECASE,
)


def links(text: str | None) -> list[str]:
    return _LINK.findall(text or "")
