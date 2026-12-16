"""Fixed, versioned rules for English practice. No AI marks anything here.

``english-check-1`` marks the questions on a reader, a listening slot or a word set when a
pupil practises them. It follows the framework's quiz rules: a choice is right when the chosen
index is the answer; a short answer is right when, after trimming, folding case and joining
spaces, it equals one of the accepted answers; a number is right when it equals the answer
(Pashto and Arabic-Indic digits are read as digits). Practice is shown to the pupil and not
saved. Unit quizzes use the framework's quiz page, which saves the attempt.

``english-words-1`` builds a word practice round from the published word sets of the pupil's
grade. The same seed always gives the same round, so the hub can mark a round it did not
store: the seed is the pupil, the day and the round number. Words and wrong options are picked
by SHA-256 of the seed and the word, never at random and never by a model.
"""

import hashlib
import re
from dataclasses import dataclass

CHECK_RULES = "english-check-1"
WORD_RULES = "english-words-1"
WORDS_PER_ROUND = 8
OPTIONS = 3

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_SPACES = re.compile(r"\s+")


def normalise(text: str) -> str:
    text = _SPACES.sub(" ", str(text).translate(_DIGITS)).strip().casefold()
    return text.rstrip(".?!")


def is_right(q: dict, given: str | None) -> bool:
    if given is None or not str(given).strip():
        return False
    kind = q["type"]
    if kind == "choice":
        return str(given).strip() == str(q["answer"])
    if kind == "short":
        return normalise(given) in {normalise(a) for a in q["answers"]}
    if kind == "number":
        try:
            return float(normalise(given).replace(",", "")) == float(q["answer"])
        except ValueError:
            return False
    return False


def right_answer(q: dict) -> str:
    if q["type"] == "choice":
        return q["options"][q["answer"]]
    if q["type"] == "short":
        return q["answers"][0]
    answer = q["answer"]
    return str(int(answer)) if float(answer).is_integer() else str(answer)


@dataclass(frozen=True)
class Marked:
    question: dict
    given: str
    right: bool
    answer: str


@dataclass(frozen=True)
class Result:
    rules: str
    marked: tuple[Marked, ...]

    @property
    def score(self) -> int:
        return sum(m.right for m in self.marked)

    @property
    def total(self) -> int:
        return len(self.marked)


def given_text(q: dict, given: str | None) -> str:
    if given is None:
        return ""
    if q["type"] == "choice":
        try:
            return q["options"][int(given)]
        except (ValueError, IndexError):
            return ""
    return str(given).strip()


def mark(questions: list[dict], answers: dict[int, str], rules: str = CHECK_RULES) -> Result:
    return Result(
        rules,
        tuple(
            Marked(q, given_text(q, answers.get(i)), is_right(q, answers.get(i)), right_answer(q))
            for i, q in enumerate(questions)
        ),
    )


# --- word practice ------------------------------------------------------------------------


def _h(*parts: object) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def _base(ps: str) -> str:
    return ps.split("(")[0].strip()


def word_round(words: list[dict], seed: str, n: int = WORDS_PER_ROUND) -> list[dict]:
    """A round of choice questions from ``words`` ({en, ps}), the same for the same seed.

    Questions alternate: Pashto shown, pick the English; then English shown, pick the Pashto.
    Words with the same English (from two sets) count once.
    """
    pool = list({w["en"]: w for w in words if w.get("en") and w.get("ps")}.values())
    if len(pool) < OPTIONS:
        return []
    chosen = sorted(pool, key=lambda w: _h(seed, w["en"]))[:n]
    questions = []
    for i, w in enumerate(chosen):
        # Never two options that mean the same in Pashto ("he" and "that" are both هغه).
        others = [o for o in pool if o["en"] != w["en"] and _base(o["ps"]) != _base(w["ps"])]
        wrong = sorted(others, key=lambda o: _h(seed, w["en"], o["en"]))[: OPTIONS - 1]
        options = sorted([w, *wrong], key=lambda o: _h(seed, "order", w["en"], o["en"]))
        to_english = i % 2 == 0
        questions.append(
            {
                "type": "choice",
                "prompt": f"«{w['ps']}» in English is:"
                if to_english
                else f"{w['en']} in Pashto is:",
                "options": [o["en"] if to_english else o["ps"] for o in options],
                "answer": options.index(w),
                "picture": w.get("picture", ""),
                "word": w["en"],
            }
        )
    return questions
