"""Passage difficulty by fixed rules ("level-1"). No AI.

Measures, from the words the pupil reads (``split_words``):

- mean letters per word (short vowel marks are not counted as letters)
- share of long words, 7 letters or more
- mean words per sentence (sentences end at . ۔ ? ؟ ! ؛)
- share of rare letters: letters that are uncommon in everyday Pashto and harder for
  beginners, mostly from Arabic loanwords (RARE_LETTERS below)

Difficulty score = 10 x mean word length + 1.5 x mean sentence length
                   + 100 x rare-letter share + 30 x long-word share,
computed exactly with fractions and rounded half up to one decimal.

Level, from the score:  1 under 42 · 2 under 50 · 3 under 58 · 4 under 66 · 5 from 66.

These weights, the letter list and the thresholds are starting values. They need to be
checked against teachers' own ordering of real passages (planned for the Q1 co-design
workshops) and the version bumped when they change. The level is a guide for choosing
passages; it never scores a child.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from fractions import Fraction

from .scoring import split_words

LEVEL_RULES_VERSION = "level-1"
RARE_LETTERS = frozenset("ثحذصضطظعغقژ")
LONG_WORD_LETTERS = 7
THRESHOLDS = (42, 50, 58, 66)  # level n+1 starts at THRESHOLDS[n]
SENTENCE_END = re.compile(r"[.۔?؟!؛]")

W_WORD_LEN = Fraction(10)
W_SENTENCE = Fraction(3, 2)
W_RARE = Fraction(100)
W_LONG = Fraction(30)


@dataclass(frozen=True)
class Level:
    rules_version: str
    words: int
    sentences: int
    mean_word_letters: float
    mean_sentence_words: float
    long_word_pct: float
    rare_letter_pct: float
    score: float
    level: int

    def as_dict(self) -> dict:
        return asdict(self)


def letters_of(word: str) -> list[str]:
    return [ch for ch in word if unicodedata.category(ch).startswith("L")]


def _round1(x: Fraction) -> float:
    """Half up to one decimal, for non-negative values."""
    tenths = (x * 10 * 2 + 1) // 2
    return float(Fraction(tenths, 10))


def level_for(score: float) -> int:
    return 1 + sum(1 for t in THRESHOLDS if score >= t)


def measure(text: str) -> Level | None:
    """The level of a passage, or None if it has no words."""
    words = split_words(text)
    if not words:
        return None
    letter_counts = [len(letters_of(w)) for w in words]
    total_letters = sum(letter_counts)
    rare = sum(1 for w in words for ch in letters_of(w) if ch in RARE_LETTERS)
    long_words = sum(1 for n in letter_counts if n >= LONG_WORD_LETTERS)
    sentences = [s for s in SENTENCE_END.split(text) if split_words(s)]
    n_sentences = max(1, len(sentences))

    mean_len = Fraction(total_letters, len(words))
    mean_sent = Fraction(len(words), n_sentences)
    rare_share = Fraction(rare, total_letters) if total_letters else Fraction(0)
    long_share = Fraction(long_words, len(words))
    score = W_WORD_LEN * mean_len + W_SENTENCE * mean_sent + W_RARE * rare_share
    score += W_LONG * long_share
    rounded = _round1(score)
    return Level(
        rules_version=LEVEL_RULES_VERSION,
        words=len(words),
        sentences=n_sentences,
        mean_word_letters=_round1(mean_len),
        mean_sentence_words=_round1(mean_sent),
        long_word_pct=_round1(long_share * 100),
        rare_letter_pct=_round1(rare_share * 100),
        score=rounded,
        level=level_for(rounded),
    )
