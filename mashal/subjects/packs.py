"""Content packs: a subject's starting lessons, quizzes and exercises, imported as drafts.

Each file ``mashal/subjects/<key>/content/*.json`` holds one object::

    {"kind": "lesson" | "quiz" | "exercise" | "knowledge_page" | "story",
     "grade": 5, "title": "...", "body": "...", "data": {...}, "language": "ps"}

Loading makes system drafts; teachers review, approve and publish them as usual. Loading again
skips files already imported (``data["source"]`` is ``"<key>/<file name>"``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.content_models import CONTENT_KINDS, ContentItem, ContentVersion
from mashal.subjects import quiz, registry


@dataclass
class LoadReport:
    drafts: list[ContentVersion] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def pack_dir(key: str) -> Path:
    return registry.PACKAGE_DIR / key / "content"


def read_pack_file(key: str, path: Path) -> dict:
    """Read and check one file; raise ValueError naming the file if it is wrong."""
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{key}/{path.name}: not valid JSON ({exc})") from exc
    if not isinstance(entry, dict):
        raise ValueError(f"{key}/{path.name}: must be one JSON object")
    if entry.get("kind") not in CONTENT_KINDS:
        raise ValueError(f"{key}/{path.name}: unknown kind {entry.get('kind')!r}")
    if not str(entry.get("title", "")).strip():
        raise ValueError(f"{key}/{path.name}: title is empty")
    # A quiz must have questions; an exercise may (otherwise it is a library practice set).
    if entry["kind"] == "quiz" or quiz.questions_of(entry.get("data")):
        try:
            quiz.validate(quiz.questions_of(entry.get("data")))
        except quiz.QuestionError as exc:
            raise ValueError(f"{key}/{path.name}: {exc}") from exc
    return entry


def _imported(db: Session) -> set[str]:
    rows = db.scalars(
        select(ContentVersion).join(ContentItem).where(ContentItem.subject != "pashto")
    )
    return {str(v.data["source"]) for v in rows if v.data and v.data.get("source")}


def load(db: Session, key: str | None = None) -> LoadReport:
    """Import every subject's pack (or one subject's) as district-wide system drafts."""
    report = LoadReport()
    done = _imported(db)
    specs = registry.subjects()
    keys = [key] if key else [k for k in specs if k != "pashto"]
    for k in keys:
        spec = specs.get(k)
        if spec is None:
            raise ValueError(f"no subject {k!r}")
        folder = pack_dir(k)
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            source = f"{k}/{path.name}"
            if source in done:
                report.skipped.append(f"{source}: already imported")
                continue
            entry = read_pack_file(k, path)
            data = dict(entry.get("data") or {})
            data["source"] = source
            report.drafts.append(
                wf.create_item(
                    db,
                    wf.Actor.system(),
                    kind=entry["kind"],
                    title=entry["title"].strip(),
                    body=entry.get("body", ""),
                    data=data,
                    grade=entry.get("grade"),
                    language=entry.get("language", spec.lang),
                    subject=k,
                )
            )
    return report
