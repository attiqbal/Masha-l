"""Practice words and letters as content that teachers approve.

Practice words and the letter chart are core content items of kind ``exercise``, so they go
through the same workflow as stories: drafted, checked by another teacher, published, and
edited by making a new version. Pupils only practise with published sets.

A set's text (the version body) is the source of truth, one entry per line, so a teacher can
read and edit it in the ordinary content page:

    word set (data.practice = "words"):   Pashto word | English | picture
    letter set (data.practice = "letters"): letter | example word | English

The English part names the word for teachers and gives it a stable id (``apple``), which keeps
a pupil's practice history when the set is edited. The picture is optional (an emoji).

A line that does not fit is skipped, not guessed at, and listed as a problem on the teacher's
practice page. The bundled words and letters (content/words.json, content/letters.json) are
imported as system drafts by ``mashal.library.samples``, like the sample stories.
"""

import re
from dataclasses import dataclass, field
from functools import cache

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.library.content import (
    ContentError,
    Letter,
    Word,
    check_pashto,
    letters,
    split_letters,
    word_sets,
    words,
)

PRACTICE_KINDS = ("words", "letters")
# Letters that never join the letter after them.
NON_JOINING = "ادډذرړزژږوے"
MAX_LINES = 200
WORD_ID = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Problem:
    line: int
    text: str
    why: str


@dataclass(frozen=True)
class ParsedSet:
    words: tuple[Word, ...] = ()
    letters: tuple[Letter, ...] = ()
    problems: tuple[Problem, ...] = ()


@dataclass(frozen=True)
class Pool:
    """Everything a pupil can practise: the words and letters of the published sets."""

    words: dict[str, Word] = field(default_factory=dict)
    letters: tuple[Letter, ...] = ()

    def letter(self, ch: str) -> Letter | None:
        return next((x for x in self.letters if x.letter == ch), None)


def word_id(en: str, word: str) -> str:
    slug = WORD_ID.sub("-", en.strip().lower()).strip("-")
    if slug:
        return slug
    # No English given: an id from the Pashto itself, still stable while the word is unchanged.
    return "ps-" + "-".join(f"{ord(c):x}" for c in word)


def _parts(line: str) -> list[str]:
    return [p.strip() for p in line.split("|")]


def parse(practice: str, body: str) -> ParsedSet:
    """The entries of a set, and the lines that could not be used."""
    out_words: dict[str, Word] = {}
    out_letters: dict[str, Letter] = {}
    problems: list[Problem] = []
    lines = [(n, raw.strip()) for n, raw in enumerate(body.splitlines(), 1) if raw.strip()]
    for n, line in lines[:MAX_LINES]:
        parts = _parts(line)
        try:
            if practice == "words":
                if len(parts) < 2 or not parts[0]:
                    raise ContentError("write: Pashto word | English | picture")
                ps, en = parts[0], parts[1]
                if " " in ps:
                    raise ContentError("one word per line")
                check_pashto(ps, "word")
                wid = word_id(en, ps)
                if wid in out_words:
                    raise ContentError(f"{en or ps} is already in this set")
                picture = parts[2] if len(parts) > 2 else ""
                out_words[wid] = Word(wid, ps, en, picture, split_letters(ps))
            elif practice == "letters":
                if len(parts) < 2 or len(parts[0]) != 1:
                    raise ContentError("write: letter | example word | English")
                ch, example = parts[0], parts[1]
                check_pashto(ch + example, "letter")
                if ch not in example:
                    raise ContentError(f"the example does not contain {ch}")
                if ch in out_letters:
                    raise ContentError(f"{ch} is already in this set")
                en = parts[2] if len(parts) > 2 else ""
                out_letters[ch] = Letter(ch, example, en, ch not in NON_JOINING)
            else:
                raise ContentError("not a practice set")
        except ContentError as exc:
            problems.append(
                Problem(n, line, str(exc).removeprefix("word: ").removeprefix("letter: "))
            )
    if len(lines) > MAX_LINES:
        problems.append(Problem(MAX_LINES + 1, "", f"only the first {MAX_LINES} lines are used"))
    return ParsedSet(tuple(out_words.values()), tuple(out_letters.values()), tuple(problems))


def practice_of(v: ContentVersion) -> str | None:
    """'words' or 'letters' for a practice set; None for any other exercise."""
    p = (v.data or {}).get("practice")
    return p if v.item.kind == "exercise" and p in PRACTICE_KINDS else None


def parse_version(v: ContentVersion) -> ParsedSet:
    return parse(practice_of(v) or "", v.body)


def sets(db: Session, school_id: int, status: str | None = "published") -> list[ContentVersion]:
    """Practice sets for this school (its own and district-wide), oldest item first."""
    stmt = (
        select(ContentVersion)
        .join(ContentItem)
        .where(
            ContentItem.kind == "exercise",
            ContentItem.subject == "pashto",  # other subjects' exercises are on their own pages
            or_(ContentItem.school_id.is_(None), ContentItem.school_id == school_id),
        )
        .order_by(ContentItem.id, ContentVersion.version)
    )
    if status is not None:
        stmt = stmt.where(ContentVersion.status == status)
    return [v for v in db.scalars(stmt) if practice_of(v)]


def pool(db: Session, school_id: int) -> Pool:
    """The published words and letters. A word or letter in two sets counts once (first set)."""
    out_words: dict[str, Word] = {}
    out_letters: dict[str, Letter] = {}
    for v in sets(db, school_id):
        parsed = parse_version(v)
        for w in parsed.words:
            out_words.setdefault(w.id, w)
        for x in parsed.letters:
            out_letters.setdefault(x.letter, x)
    return Pool(out_words, tuple(out_letters.values()))


@cache
def bundled_pool() -> Pool:
    """The words and letters shipped with the hub, as plain data (for tests and the importer)."""
    return Pool(dict(words()), letters())


# ---- bundled sets ----------------------------------------------------------------------------


@dataclass(frozen=True)
class BundledSet:
    source_id: str
    practice: str
    title: str
    title_en: str
    body: str


def word_line(w: Word) -> str:
    return f"{w.word} | {w.en} | {w.picture}" if w.picture else f"{w.word} | {w.en}"


def letter_line(x: Letter) -> str:
    return f"{x.letter} | {x.example} | {x.example_en}"


def bundled_sets() -> list[BundledSet]:
    """The bundled words in themed sets, then the letter chart."""
    all_words = words()
    out = [
        BundledSet(
            s["id"],
            "words",
            s["title"],
            s["title_en"],
            "\n".join(word_line(all_words[i]) for i in s["words"]),
        )
        for s in word_sets()
    ]
    out.append(
        BundledSet(
            "letters",
            "letters",
            "د پښتو توری",
            "Pashto letters",
            "\n".join(letter_line(x) for x in letters()),
        )
    )
    return out


def imported_source_ids(db: Session) -> set[str]:
    rows = db.scalars(
        select(ContentVersion).join(ContentItem).where(ContentItem.kind == "exercise")
    )
    return {v.data["source_id"] for v in rows if practice_of(v) and v.data.get("source_id")}


def import_sets(db: Session) -> list[ContentVersion]:
    """The bundled sets as district-wide system drafts, for teachers to check and publish.
    Sets already imported are skipped."""
    have = imported_source_ids(db)
    made = []
    for s in bundled_sets():
        if s.source_id in have:
            continue
        made.append(
            wf.create_item(
                db,
                wf.Actor.system(),
                kind="exercise",
                title=s.title,
                body=s.body,
                data={
                    "practice": s.practice,
                    "source_id": s.source_id,
                    "title_en": s.title_en,
                    "native_speaker_checked": False,
                },
            )
        )
    db.flush()
    return made


def new_set(
    db: Session, actor: wf.Actor, practice: str, title: str, title_en: str = ""
) -> ContentVersion:
    """An empty set a teacher fills in on the content page."""
    if practice not in PRACTICE_KINDS:
        raise ValueError("practice must be words or letters")
    return wf.create_item(
        db,
        actor,
        kind="exercise",
        title=title,
        body="",
        data={"practice": practice, "title_en": title_en},
    )
