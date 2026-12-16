"""Approved local guides, and finding the parts of them that answer a question.

A guide is ordinary content: a ``knowledge_page`` whose data has a ``helpdesk`` block,

    {"helpdesk": {"topic": "health", "audience": "adults",
                  "source": "WHO, ...", "source_url": "https://...", "accessed": "2026-12-16"}}

It goes through the normal content workflow, so two teachers approve it (and, for health, the
Lady Health Worker should read it) before the desk can use it. Only PUBLISHED guides for adults,
district-wide or this school's, are ever searched. Guides can be in English or Pashto
(ContentItem.language); a Pashto question is matched against Pashto guides directly and, once
translated, against English ones.

Finding passages uses BM25 over paragraphs, in plain Python: a hub has tens of guides, not
millions, and it needs no extra model. The desk improves as guides are added: a question that
no guide answers goes on the "needs a guide" list for teachers.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from mashal import orthography
from mashal.ai import guard
from mashal.core import content as wf
from mashal.core.content_models import ContentVersion

KIND = "knowledge_page"
TOPICS = ("health", "farming", "money", "family", "services", "other")
LANGUAGES = ("en", "ps")
MAX_CHUNK = 900
TOP_K = 3
# Share of the question's words (after dropping little words) a passage must contain before it
# is used at all. Below it, the desk says the question is not in the guides instead of
# stretching a weak match. A starting value: check it against helpers' ratings.
MIN_COVERAGE = 0.34

_EN_STOP = set(
    """a an and are as at be but by can do does for from has have how i if in is it its me my
    of on or our should so than that the their them then there they this to was we what when
    where which who why will with you your about after before into get got please tell""".split()
)
_PS_STOP = set(
    orthography.fold(
        """او پۀ د لۀ ته کې چې دا دې هغه زۀ ته موږ تاسو یې ده دے وی شی څۀ څنګه ولې کله چېرته
    کوم کومه سره نۀ هم یو یوه لپاره څخه ځینې"""
    ).split()
)
_WORD = re.compile(r"[^\W\d_]+|\d+", re.UNICODE)


def tokens(text: str, lang: str) -> list[str]:
    # Fold Peshawar and Afghan spellings so a question finds a guide written in the other one.
    text = orthography.fold(text).lower().translate(str.maketrans("ك", "ک"))
    out = []
    for w in _WORD.findall(text):
        if lang == "en":
            if w in _EN_STOP or len(w) < 2:
                continue
            for suffix in ("ing", "es", "ed", "s"):  # a very light stemmer
                if len(w) > len(suffix) + 2 and w.endswith(suffix):
                    w = w[: -len(suffix)]
                    break
        elif w in _PS_STOP:
            continue
        out.append(w)
    return out


@dataclass(frozen=True)
class Passage:
    key: str  # "g<version id>-<n>", what the model cites
    version_id: int
    title: str
    topic: str
    language: str
    text: str
    source: str


@dataclass(frozen=True)
class Found:
    passage: Passage
    weight: float


def is_guide(v: ContentVersion) -> bool:
    meta = (v.data or {}).get("helpdesk") if isinstance(v.data, dict) else None
    return (
        v.item.kind == KIND
        and isinstance(meta, dict)
        and meta.get("audience") == "adults"
        and meta.get("topic") in TOPICS
    )


def quarantine_reasons(title: str, body: str) -> list[str]:
    """Why a guide must not reach the model: it carries text written as an instruction to an
    AI (for example a web page pasted with a planted "ignore the question..."). Two teachers
    approved it, but they read it as people, not as a model would."""
    return guard.injection_signals(f"{title}\n{body}")


def _all_guides(db: Session, school_id: int | None) -> list[ContentVersion]:
    return [
        v
        for v in wf.published(db, school_id=school_id, kind=KIND)
        if is_guide(v) and v.item.language in LANGUAGES
    ]


def approved_guides(db: Session, school_id: int | None) -> list[ContentVersion]:
    """Published adult guides the desk may search and the model may read. A guide in
    quarantine (quarantine_reasons) is left out until a teacher edits the planted text away;
    /helpdesk/needs lists it."""
    return [v for v in _all_guides(db, school_id) if not quarantine_reasons(v.title, v.body)]


def quarantined_guides(db: Session, school_id: int | None) -> list[tuple[ContentVersion, list]]:
    out = []
    for v in _all_guides(db, school_id):
        reasons = quarantine_reasons(v.title, v.body)
        if reasons:
            out.append((v, reasons))
    return out


def _chunks(body: str) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    out: list[str] = []
    for p in paras:
        while len(p) > MAX_CHUNK:
            cut = p.rfind(" ", 0, MAX_CHUNK)
            cut = cut if cut > MAX_CHUNK // 2 else MAX_CHUNK
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if p:
            out.append(p)
    return out


def passages(guides: list[ContentVersion]) -> list[Passage]:
    out = []
    for v in guides:
        meta = v.data["helpdesk"]
        for n, text in enumerate(_chunks(v.body), 1):
            out.append(
                Passage(
                    key=f"g{v.id}-{n}",
                    version_id=v.id,
                    title=v.title,
                    topic=meta["topic"],
                    language=v.item.language,
                    text=text,
                    source=str(meta.get("source", "")),
                )
            )
    return out


def search(all_passages: list[Passage], queries: dict[str, str], k: int = TOP_K) -> list[Found]:
    """BM25 (k1 1.5, b 0.75) per language: queries maps a language to the question in that
    language. Returns at most k passages that contain at least MIN_COVERAGE of the question's
    words, best first."""
    found: list[Found] = []
    for lang, query in queries.items():
        pool = [p for p in all_passages if p.language == lang]
        q = set(tokens(query or "", lang))
        if not pool or not q:
            continue
        docs = [tokens(p.title + " " + p.text, lang) for p in pool]
        avg = sum(len(d) for d in docs) / len(docs) or 1.0
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        for p, d in zip(pool, docs, strict=True):
            tf = Counter(d)
            w, hits = 0.0, 0
            for t in q:
                if t not in tf:
                    continue
                hits += 1
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                w += idf * tf[t] * 2.5 / (tf[t] + 1.5 * (0.25 + 0.75 * len(d) / avg))
            if hits and hits / len(q) >= MIN_COVERAGE:
                found.append(Found(p, round(w, 3)))
    found.sort(key=lambda f: -f.weight)
    return found[:k]


# --- loading a guide pack --------------------------------------------------------------------


class PackError(ValueError):
    pass


def check_pack(pack: Any) -> list[dict[str, Any]]:
    """A pack is {"guides": [{title, body, topic, language, source, source_url, accessed}]}.
    Every guide must name its source: the desk cites it to the people who ask."""
    if not isinstance(pack, dict) or not isinstance(pack.get("guides"), list):
        raise PackError('a guide pack is {"guides": [...]}')
    out = []
    for n, g in enumerate(pack["guides"], 1):
        if not isinstance(g, dict):
            raise PackError(f"guide {n} is not an object")
        for key in ("title", "body", "topic", "language", "source"):
            if not str(g.get(key, "")).strip():
                raise PackError(f"guide {n} has no {key}")
        if g["topic"] not in TOPICS:
            raise PackError(f"guide {n}: topic must be one of {', '.join(TOPICS)}")
        if g["language"] not in LANGUAGES:
            raise PackError(f"guide {n}: language must be en or ps")
        planted = quarantine_reasons(str(g["title"]), str(g["body"]))
        if planted:
            raise PackError(
                f"guide {n} has text written as an instruction to an AI: {planted[0]!r}"
            )
        out.append(g)
    return out


def load_pack(db: Session, path: Path, school_id: int | None = None) -> list[ContentVersion]:
    """Each guide becomes a system DRAFT: teachers review, approve and publish it as usual."""
    guides = check_pack(json.loads(Path(path).read_text(encoding="utf-8")))
    made = []
    for g in guides:
        made.append(
            wf.create_item(
                db,
                wf.Actor.system(),
                kind=KIND,
                title=g["title"].strip(),
                body=g["body"].strip(),
                data={
                    "helpdesk": {
                        "topic": g["topic"],
                        "audience": "adults",
                        "source": g["source"].strip(),
                        "source_url": str(g.get("source_url", "")).strip(),
                        "accessed": str(g.get("accessed", "")).strip(),
                    }
                },
                language=g["language"],
                school_id=school_id,
            )
        )
    return made
