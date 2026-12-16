"""Pashto checks: a native speaker reads each piece of library text and says it reads
correctly, or that it needs a fix (with a suggested correction).

Every story, practice word, letter example and screen label starts unchecked. A check is tied
to the exact text it saw (a hash), so editing the text makes it unchecked again.

What a "needs a fix" does:
- a story is hidden from pupils until a new version is published and checked;
- a practice word or letter is taken out of practice until its set is edited (a new version,
  approved and published) or a checker marks it ok;
- a screen label is listed for the developers to change (labels live in strings.py).

Any teacher at the school can check, since teachers are the native speakers on site, but not
text they wrote themselves.
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Teacher
from mashal.library import content, exercises, strings
from mashal.library.models import LanguageCheck

VERDICTS = ("ok", "needs_fix")


@dataclass(frozen=True)
class Target:
    key: str  # e.g. "word:apple"
    group: str  # story | word | letter | ui
    label: str  # English, for the list
    text: str  # the Pashto exactly as pupils see it
    author_teacher_id: int | None = None


@dataclass(frozen=True)
class Status:
    target: Target
    state: str  # unchecked | ok | needs_fix | changed
    last: LanguageCheck | None


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def version_text(v: ContentVersion) -> str:
    data = v.data or {}
    qs = [q.get("ps", "") for q in data.get("questions", [])]
    return "\n".join([v.title, v.body, *qs]).strip()


def story_targets(db: Session, school_id: int) -> list[Target]:
    """Every story, money story or reading-check passage version not yet retired, for this
    school or district-wide."""
    rows = db.scalars(
        select(ContentVersion)
        .join(ContentItem)
        .where(
            ContentItem.kind.in_(content.SAMPLE_KINDS),
            ContentVersion.status != "retired",
            (ContentItem.school_id.is_(None)) | (ContentItem.school_id == school_id),
        )
        .order_by(ContentVersion.id)
    )
    return [
        Target(
            f"version:{v.id}",
            "passage" if v.item.kind == content.PASSAGE_KIND else "story",
            f"{(v.data or {}).get('title_en') or v.title} (v{v.version}, {v.status})",
            version_text(v),
            v.author_teacher_id,
        )
        for v in rows
    ]


def practice_targets(db: Session, school_id: int) -> list[Target]:
    """Each word and letter of the published practice sets (exercises.pool)."""
    out: list[Target] = []
    seen: set[str] = set()
    for v in exercises.sets(db, school_id):
        parsed = exercises.parse_version(v)
        for w in parsed.words:
            if f"word:{w.id}" not in seen:
                seen.add(f"word:{w.id}")
                out.append(Target(f"word:{w.id}", "word", w.en, w.word, v.author_teacher_id))
        for x in parsed.letters:
            if f"letter:{x.letter}" not in seen:
                seen.add(f"letter:{x.letter}")
                out.append(
                    Target(
                        f"letter:{x.letter}",
                        "letter",
                        f"{x.letter}: {x.example_en}",
                        f"{x.letter} {x.example}",
                        v.author_teacher_id,
                    )
                )
    return out


def ui_targets() -> list[Target]:
    return [Target(f"ui:{k}", "ui", en, ps) for k, (ps, en) in strings.UI.items()]


def all_targets(db: Session, school_id: int) -> list[Target]:
    return story_targets(db, school_id) + practice_targets(db, school_id) + ui_targets()


def find_target(db: Session, school_id: int, key: str) -> Target | None:
    return next((t for t in all_targets(db, school_id) if t.key == key), None)


def latest(db: Session, keys: list[str] | None = None) -> dict[str, LanguageCheck]:
    stmt = select(LanguageCheck).order_by(LanguageCheck.id)
    if keys is not None:
        stmt = stmt.where(LanguageCheck.target.in_(keys))
    out: dict[str, LanguageCheck] = {}
    for row in db.scalars(stmt):
        out[row.target] = row  # later rows win
    return out


def status_of(t: Target, last: LanguageCheck | None) -> Status:
    if last is None:
        return Status(t, "unchecked", None)
    if last.text_hash != text_hash(t.text):
        return Status(t, "changed", last)
    return Status(t, last.verdict, last)


def statuses(db: Session, targets: list[Target]) -> list[Status]:
    last = latest(db, [t.key for t in targets])
    return [status_of(t, last.get(t.key)) for t in targets]


def record(
    db: Session,
    teacher: Teacher,
    t: Target,
    verdict: str,
    seen_hash: str,
    suggestion: str = "",
    note: str = "",
) -> LanguageCheck:
    if verdict not in VERDICTS:
        raise ValueError("verdict must be ok or needs_fix")
    if seen_hash != text_hash(t.text):
        raise ValueError("the text changed while you were reading it")
    if t.author_teacher_id is not None and t.author_teacher_id == teacher.id:
        raise PermissionError("another teacher must check text you wrote")
    if verdict == "needs_fix" and not (suggestion.strip() or note.strip()):
        raise ValueError("say what needs fixing")
    row = LanguageCheck(
        target=t.key,
        text_hash=seen_hash,
        verdict=verdict,
        suggestion=suggestion.strip(),
        note=note.strip(),
        teacher_id=teacher.id,
        checked_at=datetime.now(UTC).replace(tzinfo=None),
    )
    db.add(row)
    db.flush()
    return row


# ---- what pupils see -----------------------------------------------------------------------


def version_states(db: Session, versions: list[ContentVersion]) -> dict[int, str]:
    """unchecked | ok | needs_fix | changed, per version id."""
    keys = [f"version:{v.id}" for v in versions]
    last = latest(db, keys)
    out = {}
    for v in versions:
        t = Target(f"version:{v.id}", "story", "", version_text(v))
        out[v.id] = status_of(t, last.get(t.key)).state
    return out


def hidden_practice(db: Session, school_id: int) -> frozenset[str]:
    """Word ids and letters whose current check says they need a fix."""
    targets = practice_targets(db, school_id)
    return frozenset(
        s.target.key.split(":", 1)[1] for s in statuses(db, targets) if s.state == "needs_fix"
    )


def export_fixes(db: Session, school_id: int) -> str:
    """Suggested fixes to practice words, letters and screen labels, as JSON. Teachers fix
    words and letters by editing their set; labels are fixed by the developers."""
    out = [
        {
            "target": s.target.key,
            "text": s.target.text,
            "suggestion": s.last.suggestion,
            "note": s.last.note,
        }
        for s in statuses(db, practice_targets(db, school_id) + ui_targets())
        if s.state == "needs_fix" and s.last is not None
    ]
    return json.dumps(out, ensure_ascii=False, indent=1)
