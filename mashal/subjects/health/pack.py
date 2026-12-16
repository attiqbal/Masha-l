"""The bundled health lessons and quizzes, and the checks they must pass.

A lesson's ``data.facts`` lists each health fact it teaches, in Pashto and English, with the
id of its source. Every quiz question names a source too. The checks are plain code, so a
teacher, a test and CI all get the same answer:

- every source id is one of ``sources.json``;
- every quiz belongs to a lesson of the same grade;
- every choice question has its answer among its options, and every number question a
  whole-number answer;
- ids are unique;
- Pashto text has no Arabic or Urdu look-alike letters and is NFC-normalised (the library's
  ``check_pashto``).

The pack is loaded into the content workflow by the subjects framework; nothing here
publishes anything.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from mashal import orthography
from mashal.library.content import ContentError, check_pashto

HERE = Path(__file__).parent
CONTENT_DIR = HERE / "content"
SOURCES_FILE = HERE / "sources.json"
GRADES = (5, 6)
QUESTION_TYPES = ("choice", "short", "number")


class PackError(ValueError):
    """The bundled pack breaks one of the rules above."""


@dataclass(frozen=True)
class Source:
    id: str
    org: str
    title: str
    url: str


@dataclass(frozen=True)
class Entry:
    file: str
    kind: str
    grade: int
    title: str
    body: str
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return self.data["id"]


@cache
def sources() -> dict[str, Source]:
    raw = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    return {s["id"]: Source(s["id"], s["org"], s["title"], s["url"]) for s in raw["sources"]}


def sources_accessed() -> str:
    return json.loads(SOURCES_FILE.read_text(encoding="utf-8"))["accessed"]


def _read(path: Path) -> Entry:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Entry(path.name, raw["kind"], raw["grade"], raw["title"], raw["body"], raw["data"])


@cache
def entries() -> tuple[Entry, ...]:
    """Every lesson and quiz, checked, in teaching order (grade, then lesson order)."""
    found = tuple(_read(p) for p in sorted(CONTENT_DIR.glob("*.json")))
    problems = check(found)
    if problems:
        raise PackError("; ".join(problems))
    kind_rank = {"lesson": 0, "quiz": 1}
    return tuple(sorted(found, key=lambda e: (e.grade, e.data["order"], kind_rank[e.kind])))


def lessons() -> list[Entry]:
    return [e for e in entries() if e.kind == "lesson"]


def quizzes() -> list[Entry]:
    return [e for e in entries() if e.kind == "quiz"]


def quiz_for(lesson_id: str) -> Entry | None:
    return next((q for q in quizzes() if q.data["lesson"] == lesson_id), None)


def check(found: tuple[Entry, ...]) -> list[str]:
    """Everything wrong with these entries, as sentences; empty when the pack is sound."""
    known = sources()
    problems: list[str] = []
    ids: set[str] = set()
    lesson_grades: dict[str, int] = {}

    def cite(where: str, source: str | None) -> None:
        if source not in known:
            problems.append(f"{where}: unknown source {source!r}")

    def pashto(where: str, text: str) -> None:
        try:
            check_pashto(text, where, orthography.BUNDLED)
        except ContentError as exc:
            problems.append(str(exc))

    for e in found:
        where = e.file
        if e.kind not in ("lesson", "quiz"):
            problems.append(f"{where}: kind must be lesson or quiz, not {e.kind!r}")
            continue
        if e.grade not in GRADES:
            problems.append(f"{where}: grade {e.grade} is not one of {GRADES}")
        if not e.title.strip() or not e.body.strip():
            problems.append(f"{where}: title and body are needed")
        if e.id in ids:
            problems.append(f"{where}: id {e.id} is used twice")
        ids.add(e.id)
        pashto(f"{where} title", e.title)
        pashto(f"{where} body", e.body)
        if e.kind == "lesson":
            lesson_grades[e.id] = e.grade
            facts = e.data.get("facts") or []
            if not facts:
                problems.append(f"{where}: a lesson needs at least one sourced fact")
            for i, fact in enumerate(facts, 1):
                if not fact.get("ps", "").strip() or not fact.get("en", "").strip():
                    problems.append(f"{where}: fact {i} needs Pashto and English")
                cite(f"{where} fact {i}", fact.get("source"))
                pashto(f"{where} fact {i}", fact.get("ps", ""))
            for s in e.data.get("sources", []):
                cite(f"{where} sources", s)
        else:
            questions = e.data.get("questions") or []
            if not questions:
                problems.append(f"{where}: a quiz needs questions")
            for i, q in enumerate(questions, 1):
                problems.extend(f"{where} question {i}: {p}" for p in _check_question(q))
                cite(f"{where} question {i}", q.get("source"))
                for text in [q.get("prompt", ""), *q.get("options", [])]:
                    pashto(f"{where} question {i}", str(text))
    for e in found:
        if e.kind == "quiz":
            lesson = e.data.get("lesson")
            if lesson not in lesson_grades:
                problems.append(f"{e.file}: no lesson {lesson!r}")
            elif lesson_grades[lesson] != e.grade:
                problems.append(f"{e.file}: grade differs from its lesson")
    return problems


def _check_question(q: dict[str, Any]) -> list[str]:
    kind = q.get("type")
    if kind not in QUESTION_TYPES:
        return [f"type must be one of {QUESTION_TYPES}"]
    out = []
    if not str(q.get("prompt", "")).strip():
        out.append("prompt is empty")
    if kind == "choice":
        options = q.get("options") or []
        if len(options) < 2 or len(set(options)) != len(options):
            out.append("needs two or more different options")
        answer = q.get("answer")
        if (
            not isinstance(answer, int)
            or isinstance(answer, bool)
            or not 0 <= answer < len(options)
        ):
            out.append("answer is not the index of an option")
        if "options_en" in q and len(q["options_en"]) != len(options):
            out.append("options_en does not match options")
    elif kind == "number":
        if not isinstance(q.get("answer"), int) or isinstance(q.get("answer"), bool):
            out.append("answer must be a whole number")
    elif not q.get("answers"):
        out.append("a short question needs accepted answers")
    return out


def cited_by() -> dict[str, list[Entry]]:
    """Source id -> the lessons and quizzes that cite it, for the teachers' sources page."""
    out: dict[str, list[Entry]] = {s: [] for s in sources()}
    for e in entries():
        cited = {f["source"] for f in e.data.get("facts", [])}
        cited |= {q["source"] for q in e.data.get("questions", [])}
        for s in sorted(cited):
            out[s].append(e)
    return out
