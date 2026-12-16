"""The bundled science pack: reading it, checking it and turning published versions into
pages.

The pack lives in ``content/*.json`` (one content item per file, the shape the subject
loader imports). Lessons are kind ``lesson``, each with a ``quiz`` item that names it, and
the glossary is one ``knowledge_page``. ``check_pack`` lists every problem it finds so a
broken file fails the tests, not a classroom.
"""

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from mashal import orthography
from mashal.web import STATIC_DIR

CONTENT_DIR = Path(__file__).parent / "content"
KINDS = ("lesson", "quiz", "knowledge_page")
QUESTION_TYPES = ("choice", "short", "number")
GLOSSARY_KEY = "science-glossary"


@cache
def pack() -> tuple[dict[str, Any], ...]:
    """Every bundled item, in file-name order (Grade 5 lessons first)."""
    return tuple(
        json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT_DIR.glob("*.json"))
    )


def pack_lessons() -> list[dict[str, Any]]:
    return sorted((i for i in pack() if i["kind"] == "lesson"), key=lambda i: i["data"]["order"])


def pack_glossary() -> dict[str, Any]:
    return next(i for i in pack() if i["data"].get("key") == GLOSSARY_KEY)


def _static_exists(url: str) -> bool:
    prefix = "/static/"
    return url.startswith(prefix) and (STATIC_DIR / url[len(prefix) :]).is_file()


def check_question(q: dict[str, Any]) -> list[str]:
    where = q.get("prompt_en") or q.get("prompt", "?")
    t = q.get("type")
    if t not in QUESTION_TYPES:
        return [f"{where}: unknown question type {t!r}"]
    if not q.get("prompt"):
        return [f"{where}: no Pashto prompt"]
    if t == "choice":
        opts = q.get("options") or []
        if len(opts) < 2:
            return [f"{where}: a choice question needs two or more options"]
        if not isinstance(q.get("answer"), int) or not 0 <= q["answer"] < len(opts):
            return [f"{where}: answer is not one of the options"]
        if len(set(opts)) != len(opts):
            return [f"{where}: two options are the same"]
        if "options_en" in q and len(q["options_en"]) != len(opts):
            return [f"{where}: English options do not match the Pashto ones"]
    if t == "short" and not q.get("answers"):
        return [f"{where}: a short question needs accepted answers"]
    if t == "number" and not isinstance(q.get("answer"), int):
        return [f"{where}: a number question needs a whole-number answer"]
    return []


def check_pack() -> list[str]:
    """Problems in the bundled pack; an empty list means it is fit to import."""
    problems: list[str] = []
    keys: set[str] = set()
    glossary_keys = {t["key"] for t in pack_glossary()["data"]["glossary"]}
    lesson_keys = {i["data"]["key"] for i in pack_lessons()}
    for item in pack():
        data = item.get("data") or {}
        key = data.get("key", "?")
        if item.get("kind") not in KINDS:
            problems.append(f"{key}: kind {item.get('kind')!r} is not lesson, quiz or glossary")
        if key in keys:
            problems.append(f"{key}: two items share this key")
        keys.add(key)
        if item.get("grade") not in (5, 6, None):
            problems.append(f"{key}: grade must be 5 or 6")
        if not item.get("title") or not data.get("title_en"):
            problems.append(f"{key}: needs a Pashto title and an English title")
        if (data.get("language_review") or {}).get("status") not in ("needed", "checked"):
            problems.append(f"{key}: Pashto review status missing")
        pic = data.get("picture")
        if pic and not _static_exists(pic):
            problems.append(f"{key}: picture {pic} not found")
        if item["kind"] == "lesson":
            if not data.get("sections") or any(
                not s.get("ps") or not s.get("en") for s in data["sections"]
            ):
                problems.append(f"{key}: every section needs Pashto and English")
            if not (data.get("curriculum") or {}).get("unit"):
                problems.append(f"{key}: no curriculum unit")
            ex = data.get("experiment") or {}
            for part in ("title", "materials", "steps", "result", "safety"):
                if not ex.get(part):
                    problems.append(f"{key}: experiment has no {part}")
            for w in data.get("vocab", []):
                if w not in glossary_keys:
                    problems.append(f"{key}: word {w!r} is not in the glossary")
        if item["kind"] == "quiz":
            if data.get("lesson") not in lesson_keys:
                problems.append(f"{key}: quiz names no bundled lesson")
            qs = data.get("questions") or []
            if len(qs) < 3:
                problems.append(f"{key}: a quiz needs at least three questions")
            for q in qs:
                problems += [f"{key}: {p}" for p in check_question(q)]
    for t in pack_glossary()["data"]["glossary"]:
        for part in ("ps", "en", "meaning_ps", "meaning_en"):
            if not t.get(part):
                problems.append(f"glossary {t.get('key')}: no {part}")
    return problems


# ---- turning published versions into pages ----------------------------------------------


@dataclass(frozen=True)
class Term:
    key: str
    ps: str
    en: str
    meaning_ps: str
    meaning_en: str
    lessons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Lesson:
    version_id: int
    key: str
    order: int
    grade: int | None
    title: str
    title_en: str
    picture: str | None
    sections: list[dict[str, str]]
    experiment: dict[str, Any]
    vocab: tuple[str, ...]
    unit: str
    needs_language_check: bool
    quiz_version_id: int | None = None
    words: list[Term] = field(default_factory=list)


def lesson_from_version(v, quiz_version_id: int | None = None, glossary=None) -> Lesson:
    data = v.data or {}
    sections = data.get("sections") or [
        {"ps": p, "en": ""} for p in v.body.split("\n\n") if p.strip()
    ]
    vocab = tuple(data.get("vocab", []))
    words = [glossary[w] for w in vocab if glossary and w in glossary]
    return Lesson(
        version_id=v.id,
        key=data.get("key", f"v{v.id}"),
        order=data.get("order", 999),
        grade=v.item.grade,
        title=v.title,
        title_en=data.get("title_en", ""),
        picture=data.get("picture"),
        sections=sections,
        experiment=data.get("experiment") or {},
        vocab=vocab,
        unit=(data.get("curriculum") or {}).get("unit", ""),
        needs_language_check=(data.get("language_review") or {}).get("status") == "needed",
        quiz_version_id=quiz_version_id,
        words=words,
    )


def terms_from_version(v) -> dict[str, Term]:
    """The glossary words in a published glossary version, by key."""
    out = {}
    for t in (v.data or {}).get("glossary", []):
        out[t["key"]] = Term(
            key=t["key"],
            ps=t["ps"],
            en=t["en"],
            meaning_ps=t.get("meaning_ps", ""),
            meaning_en=t.get("meaning_en", ""),
            lessons=tuple(t.get("lessons", [])),
        )
    return out


def search(terms: list[Term], q: str) -> list[Term]:
    """Words whose Pashto or English matches ``q`` (case-insensitive, either part; Peshawar and
    Afghan spellings match each other)."""
    q = orthography.fold(q.strip()).casefold()
    if not q:
        return terms
    return [t for t in terms if q in orthography.fold(t.ps) or q in t.en.casefold()]


def materials_list() -> list[tuple[str, str, list[str]]]:
    """Every experiment material in the pack: (Pashto, English, lesson titles), for the
    teacher's shopping list. Most are free or found at home."""
    seen: dict[str, tuple[str, str, list[str]]] = {}
    for item in pack_lessons():
        for m in item["data"]["experiment"]["materials"]:
            entry = seen.setdefault(m["en"], (m["ps"], m["en"], []))
            entry[2].append(item["data"]["title_en"])
    return sorted(seen.values(), key=lambda e: e[1])
