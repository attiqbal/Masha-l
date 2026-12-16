"""The English content packs: what is in them, and the checks every pack must pass.

Each file in ``content/`` is one content item in the subject framework's pack format
(``{"kind", "grade", "title", "body", "data", "language"}``). ``mashal subjects load``
imports them as system drafts; teachers approve and publish them like any other content.

``data["strand"]`` says which part of the English course an item belongs to:

    phonics       exercise        data.sounds = [{sound, words, ps_hint}]
    sight_words   exercise        data.words = [{en, ps}]
    vocabulary    knowledge_page  data.words = [{en, ps, picture, example}]
    grammar       lesson          data.examples, data.ps_note
    reader        story           read left to right; data.glossary = [{en, ps}]
    listening     lesson          data.transcript; data.audio = the teacher's recording or null
    quiz          quiz            unit review, marked by the framework's fixed rules

Every item carries ``data.curriculum`` (which KP curriculum document and outcome it serves,
see ``CURRICULUM``) and, except grammar notes, ``data.questions`` in the framework's format.
All Pashto here (glosses, hints, notes) was written by the developer and must be checked by a
native speaker and a teacher during review.
"""

import json
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from mashal import orthography
from mashal.library.content import ContentError, check_pashto

CONTENT_DIR = Path(__file__).parent / "content"

STRANDS = ("phonics", "sight_words", "vocabulary", "grammar", "reader", "listening", "quiz")
KIND_OF_STRAND = {
    "phonics": "exercise",
    "sight_words": "exercise",
    "vocabulary": "knowledge_page",
    "grammar": "lesson",
    "reader": "story",
    "listening": "lesson",
    "quiz": "quiz",
}
# Shown on the pupil's English page in this order.
STRAND_LABELS = {
    "phonics": ("Sounds", "غږونه", "🔤"),
    "sight_words": ("Sight words", "ژر لوستل کېدونکې کلمې", "👀"),
    "vocabulary": ("Words", "لغتونه", "📒"),
    "grammar": ("Grammar", "ګرامر", "🧩"),
    "reader": ("Read", "لوستل", "📖"),
    "listening": ("Listen", "اورېدل", "🎧"),
    "quiz": ("Quiz", "ازموینه", "✅"),
}

# The curriculum documents the packs are mapped to (KP Directorate of Curriculum and
# Teacher Education, which publishes the Single National Curriculum for the province).
CURRICULUM = {
    "dcte-english-1-5-2020": {
        "title": "English Curriculum, Grades I-V (Single National Curriculum), 2020",
        "publisher": "Directorate of Curriculum and Teacher Education, Khyber Pakhtunkhwa",
        "url": "https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/English-Final.pdf",
    },
    "dcte-english-6-8-2022": {
        "title": "English (VI-VIII), Single National Curriculum, 2022",
        "publisher": "Directorate of Curriculum and Teacher Education, Khyber Pakhtunkhwa",
        "url": "https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/SNC-English-6-8.pdf",
    },
}

QUESTION_TYPES = ("choice", "short", "number")


@dataclass(frozen=True)
class Pack:
    source_id: str  # the file name without .json
    kind: str
    grade: int
    title: str
    body: str
    data: dict
    language: str = "en"

    @property
    def strand(self) -> str:
        return self.data["strand"]


def _check_question(q: dict, where: str) -> None:
    kind = q.get("type")
    if kind not in QUESTION_TYPES:
        raise ContentError(f"{where}: unknown question type {kind!r}")
    if not str(q.get("prompt", "")).strip():
        raise ContentError(f"{where}: a question needs a prompt")
    if kind == "choice":
        options = q.get("options") or []
        if len(options) < 2 or len(set(options)) != len(options):
            raise ContentError(f"{where}: a choice needs two or more different options")
        if not isinstance(q.get("answer"), int) or not 0 <= q["answer"] < len(options):
            raise ContentError(f"{where}: the answer must be the index of an option")
    elif kind == "short":
        if not q.get("answers") or not all(str(a).strip() for a in q["answers"]):
            raise ContentError(f"{where}: a short question needs at least one answer")
    elif not isinstance(q.get("answer"), int | float):
        raise ContentError(f"{where}: a number question needs a number answer")


def _pashto(text: str, where: str) -> None:
    if not text.strip():
        raise ContentError(f"{where}: the Pashto is empty")
    check_pashto(text, where, orthography.BUNDLED)


def check(pack: Pack) -> None:
    """Raise ContentError if a pack is not fit to import."""
    where = pack.source_id
    data = pack.data
    strand = data.get("strand")
    if strand not in STRANDS:
        raise ContentError(f"{where}: unknown strand {strand!r}")
    if pack.kind != KIND_OF_STRAND[strand]:
        raise ContentError(f"{where}: a {strand} item is kind {KIND_OF_STRAND[strand]}")
    if pack.grade not in (5, 6) or pack.language != "en" or not pack.title.strip():
        raise ContentError(f"{where}: needs grade 5 or 6, language en and a title")
    for part in (pack.title, pack.body, json.dumps(data, ensure_ascii=False)):
        if unicodedata.normalize("NFC", part) != part:
            raise ContentError(f"{where}: text is not NFC-normalised")
    if data.get("curriculum", {}).get("source") not in CURRICULUM:
        raise ContentError(f"{where}: say which curriculum document it serves")
    if not data["curriculum"].get("outcome", "").strip():
        raise ContentError(f"{where}: name the curriculum outcome")
    questions = data.get("questions") or []
    if strand != "grammar" or questions:
        if not questions:
            raise ContentError(f"{where}: needs questions")
    for n, q in enumerate(questions, 1):
        _check_question(q, f"{where} question {n}")
    if strand == "phonics":
        for s in data.get("sounds") or [None]:
            if not s or not s.get("sound") or not s.get("words"):
                raise ContentError(f"{where}: each sound needs example words")
            _pashto(s.get("ps_hint", ""), f"{where} {s['sound']}")
    if strand in ("sight_words", "vocabulary"):
        words = data.get("words") or []
        if len(words) < 4:
            raise ContentError(f"{where}: a word set needs at least four words")
        seen = set()
        for w in words:
            if not w.get("en", "").strip() or w["en"] in seen:
                raise ContentError(f"{where}: each word needs a new English word")
            seen.add(w["en"])
            _pashto(w.get("ps", ""), f"{where} {w['en']}")
    if strand == "reader":
        for g in data.get("glossary") or []:
            if g["en"].lower() not in pack.body.lower():
                raise ContentError(f"{where}: glossary word {g['en']!r} is not in the story")
            _pashto(g["ps"], f"{where} {g['en']}")
        if not data.get("licence"):
            raise ContentError(f"{where}: a reader needs a licence")
    if strand == "listening" and not data.get("transcript", "").strip():
        raise ContentError(f"{where}: a listening slot needs the script for the teacher")
    if strand == "grammar":
        _pashto(data.get("ps_note", ""), f"{where} note")


def read_pack(path: Path) -> Pack:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Pack(
        source_id=path.stem,
        kind=raw["kind"],
        grade=raw["grade"],
        title=raw["title"],
        body=raw.get("body", ""),
        data=raw.get("data") or {},
        language=raw.get("language", "en"),
    )


@cache
def packs() -> tuple[Pack, ...]:
    """Every bundled pack, checked, in file-name order (grade, then strand, then unit)."""
    out = []
    for path in sorted(CONTENT_DIR.glob("*.json")):
        pack = read_pack(path)
        check(pack)
        out.append(pack)
    return tuple(out)
