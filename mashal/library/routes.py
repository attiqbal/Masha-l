"""Pupil library pages and the small JSON API the reading devices use.

Pupils sign in by picking their name on a device a teacher opened for their class (mashal.core
.auth). They only see stories teachers have published (mashal.core.content.published).

Reading needs no JavaScript; audio read-along, practice and the offline outbox add it on top.
Devices send practice answers and reading events in batches to ``/library/api/sync``. Each
carries a key the device made, so a resend is stored once. A batch may hold entries from
pupils who used the device earlier, so the hub accepts any pupil in the device's class.
"""

import hashlib
import os
import re
from dataclasses import replace
from datetime import UTC, datetime
from functools import cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session, object_session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.db import get_db
from mashal.library import (
    comfort,
    content,
    elders,
    exercises,
    language,
    money,
    practice,
    strings,
)
from mashal.library.models import PracticeAnswer, PracticeState, ReadingEvent
from mashal.web import STATIC_DIR, templates

router = APIRouter(prefix="/library", tags=["library"])
Db = Annotated[Session, Depends(get_db)]
CurrentPupil = Annotated[Pupil, Depends(auth.current_pupil)]

MAX_BATCH = 200
AUDIO_FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
NEW_PER_DECK = 4


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


@cache
def asset_version() -> str:
    """Changes whenever a library static file or font changes, to bust device caches."""
    h = hashlib.sha256()
    shared = [STATIC_DIR / "base.css", STATIC_DIR / "display.css", STATIC_DIR / "display.js"]
    files = [*(STATIC_DIR / "library").rglob("*"), *(STATIC_DIR / "fonts").glob("*"), *shared]
    for path in sorted(files):
        if path.is_file():
            h.update(path.name.encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:10]


def _page(request: Request, name: str, pupil: Pupil | None = None, **ctx) -> HTMLResponse:
    db = object_session(pupil) if pupil is not None else None
    prefs = comfort.prefs_of(db, pupil) if db is not None and pupil is not None else None
    # Talking buttons: label key -> recording, only when this pupil has them on.
    voices = comfort.voice_urls(db) if db is not None and prefs and prefs.talking else {}
    response = templates.TemplateResponse(
        request,
        f"library/{name}",
        {
            "t": strings.ps,
            "t_en": strings.en,
            "v": asset_version(),
            "pupil": pupil,
            "prefs": prefs,
            "voices": voices,
            **ctx,
        },
    )
    if pupil is not None:
        # One pupil's page: never kept by a shared browser cache. The offline cache (sw.js)
        # keeps it per pupil, using this header.
        response.headers["Cache-Control"] = "private, no-cache"
        response.headers["X-Mashal-Pupil"] = str(pupil.id)
    return response


def _visible(v: ContentVersion | None, school_id: int) -> bool:
    return (
        v is not None
        and v.item.kind in content.KINDS
        and v.item.subject == "pashto"  # other subjects' stories open on their own pages
        and v.item.school_id in (None, school_id)
    )


def _stories_for(db: Session, pupil: Pupil) -> list[content.Story]:
    """Published stories for the pupil's school: their own grade first, then the others."""
    cls = pupil.school_class
    versions = [
        v
        for kind in content.KINDS
        for v in wf.published(db, school_id=cls.school_id, kind=kind, subject="pashto")
    ]
    states = language.version_states(db, versions)
    stories = [
        replace(content.story_from_version(v), native_speaker_checked=states[v.id] == "ok")
        for v in versions
        if states[v.id] != "needs_fix"  # a native speaker said it needs a fix: hide it
    ]
    return sorted(stories, key=lambda s: (s.grade != cls.grade, s.grade or 0, s.id))


# ---- pages -------------------------------------------------------------------------------


@router.get("", include_in_schema=False)
def library_root():
    return RedirectResponse("/library/", status_code=303)


@router.get("/", response_class=HTMLResponse)
def shelf(request: Request, db: Db, pupil: CurrentPupil):
    stories = _stories_for(db, pupil)
    return _page(
        request,
        "shelf.html",
        pupil,
        stories=[s for s in stories if s.kind == "story"],
        money=[s for s in stories if s.kind == "money_story"],
        money_steps=money.path(db, pupil.school_class.school_id, pupil),
        elder_stories=_shared_elders(db, pupil),
    )


def _shared_elders(db: Session, pupil: Pupil) -> list:
    """Elders' stories a teacher has shared with the pupil's school."""
    return elders.for_school(db, pupil.school_class.school_id, ("school", "publish_agreed"))


def _shared_elder(db: Session, pupil: Pupil, story_id: int):
    story = elders.get(db, pupil.school_class.school_id, story_id)
    if story is None or story.status not in ("school", "publish_agreed"):
        raise HTTPException(404, "No such story")
    return story


@router.get("/elders/{story_id}", response_class=HTMLResponse)
def elder_story(request: Request, story_id: int, db: Db, pupil: CurrentPupil):
    story = _shared_elder(db, pupil, story_id)
    return _page(request, "elder.html", pupil, story=story, speaker=elders.speaker_label(story))


@router.get("/elders/{story_id}/audio")
def elder_audio(request: Request, story_id: int, db: Db, pupil: CurrentPupil):
    story = _shared_elder(db, pupil, story_id)
    path = elders.audio_path(request.app.state.settings.data_dir, story)
    if path is None:
        raise HTTPException(404)
    # Not kept by the browser or the offline cache: the recording belongs to the village.
    return FileResponse(
        path, media_type=story.audio_type, headers={"Cache-Control": "private, no-store"}
    )


@router.get("/voice/{file}")
def voice_clip(request: Request, file: str, db: Db, pupil: CurrentPupil):
    """A teacher's recording of a screen label. A new recording gets a new file name, so this
    one never changes and may be kept for good."""
    found = comfort.clip_path(db, request.app.state.settings.data_dir, file)
    if found is None:
        raise HTTPException(404)
    path, mime = found
    return FileResponse(
        path, media_type=mime, headers={"Cache-Control": "private, max-age=31536000, immutable"}
    )


@router.get("/read/{version_id}", response_class=HTMLResponse)
def read(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = wf.get_published(db, version_id)
    if not _visible(v, pupil.school_class.school_id):
        raise HTTPException(404, "No such story")
    state = language.version_states(db, [v])[v.id]
    if state == "needs_fix":
        raise HTTPException(404, "No such story")
    story = replace(content.story_from_version(v), native_speaker_checked=state == "ok")
    step = money.step_of(db, pupil.school_class.school_id, v)
    return _page(request, "read.html", pupil, story=story, money_step=step)


@router.get("/money", response_class=HTMLResponse)
def money_path(request: Request, db: Db, pupil: CurrentPupil):
    steps = money.path(db, pupil.school_class.school_id, pupil)
    return _page(request, "money.html", pupil, steps=steps)


@router.get("/letters", response_class=HTMLResponse)
def letter_chart(request: Request, db: Db, pupil: CurrentPupil):
    return _page(
        request,
        "letters.html",
        pupil,
        letters=exercises.pool(db, pupil.school_class.school_id).letters,
    )


@router.get("/practice", response_class=HTMLResponse)
def practice_page(request: Request, pupil: CurrentPupil):
    return _page(request, "practice.html", pupil)


@router.get("/timing/{version_id}", response_class=HTMLResponse)
def timing_tool(
    request: Request,
    version_id: int,
    db: Db,
    teacher: Annotated[Teacher, Depends(auth.current_teacher)],
):
    """Teacher tool: tap along with a recording to make the word timings for read-along.
    Works on any version (a draft too), so timings can be added before review."""
    v = db.get(ContentVersion, version_id)
    if not _visible(v, teacher.school_id):
        raise HTTPException(404, "No such story")
    return _page(request, "timing.html", story=content.story_from_version(v))


@router.get("/audio/{name}")
def audio(name: str, pupil: CurrentPupil):
    # Only a plain file name inside the bundled audio folder (no folders, no dot files, not too
    # long for the disk).
    if not AUDIO_FILE.fullmatch(name):
        raise HTTPException(404)
    folder = os.path.normpath(content.AUDIO_DIR)
    path = os.path.normpath(os.path.join(folder, name))
    if not path.startswith(folder + os.sep) or not os.path.isfile(path):
        raise HTTPException(404)
    return FileResponse(path, headers={"Cache-Control": "private, max-age=604800"})


@router.get("/sw.js")
def service_worker():
    """Offline cache for devices that reach the hub over HTTPS (browsers allow service workers
    only on secure origins). Over plain HTTP the pages still work, with the outbox alone."""
    body = templates.get_template("library/sw.js").render(v=asset_version())
    return Response(
        body,
        media_type="text/javascript",
        headers={"Service-Worker-Allowed": "/library/", "Cache-Control": "no-cache"},
    )


# ---- API ---------------------------------------------------------------------------------


@router.get("/api/deck")
def deck(db: Db, pupil: CurrentPupil, limit: Annotated[int, Query(ge=1, le=40)] = 12):
    """Items due now for this pupil, then a few new ones. Devices keep the deck, so a pupil can
    carry on practising if the Wi-Fi drops."""
    now = _now()
    states = {
        s.item_id: s
        for s in db.scalars(select(PracticeState).where(PracticeState.pupil_id == pupil.id))
    }
    pool = exercises.pool(db, pupil.school_class.school_id)
    hidden = language.hidden_practice(db, pupil.school_class.school_id)
    due = sorted((s for s in states.values() if s.due_at <= now), key=lambda s: s.due_at)
    due_ids = [s.item_id for s in due if practice.item(s.item_id, hidden, pool) is not None]
    ids = due_ids[:limit]
    if len(ids) < limit:
        fresh = [i for i in practice.curriculum(hidden, pool) if i not in states]
        ids += fresh[: min(NEW_PER_DECK, limit - len(ids))]
    items = [
        it.as_dict() | {"box": states[i].box if i in states else 0}
        for i in ids
        if (it := practice.item(i, hidden, pool)) is not None
    ]
    return {
        "pupil": pupil.id,
        "rules_version": practice.RULES_VERSION,
        "schedule_version": practice.SCHEDULE_VERSION,
        "items": items,
    }


class PrefsIn(BaseModel):
    text_size: Literal[0, 1, 2] | None = None
    high_contrast: bool | None = None
    talking: bool | None = None


@router.post("/api/prefs")
def save_prefs(body: PrefsIn, db: Db, pupil: CurrentPupil):
    """The pupil changed text size, contrast or talking buttons in the "Aa" panel."""
    row = comfort.set_prefs(
        db,
        pupil,
        text_size=body.text_size,
        high_contrast=body.high_contrast,
        talking=body.talking,
        by="pupil",
    )
    db.commit()
    return {"text_size": row.text_size, "high_contrast": row.high_contrast, "talking": row.talking}


class AnswerIn(BaseModel):
    key: str = Field(min_length=8, max_length=64)
    pupil: int
    item: str = Field(max_length=128)
    answer: str = Field(max_length=128)
    at: str = Field(default="", max_length=40)


class EventIn(BaseModel):
    key: str = Field(min_length=8, max_length=64)
    pupil: int
    story: int | None = None  # none for practice time
    kind: Literal["open", "listen", "finish", "practice"]
    seconds: float = Field(default=0, ge=0, le=4 * 3600)


class SyncIn(BaseModel):
    answers: list[AnswerIn] = Field(default_factory=list, max_length=MAX_BATCH)
    events: list[EventIn] = Field(default_factory=list, max_length=MAX_BATCH)


Status = Literal["ok", "duplicate", "rejected"]


def _apply_answer(
    db: Session, a: AnswerIn, pupils: set[int], pool: exercises.Pool, now: datetime
) -> tuple[Status, bool | None]:
    it = practice.item(a.item, pool=pool)
    if it is None or a.pupil not in pupils:
        return "rejected", None
    correct = practice.mark(it, a.answer)
    inserted = db.execute(
        insert(PracticeAnswer)
        .values(
            key=a.key,
            pupil_id=a.pupil,
            item_id=a.item,
            answer=a.answer,
            correct=correct,
            rules_version=practice.RULES_VERSION,
            answered_at_device=a.at,
            received_at=now,
        )
        .on_conflict_do_nothing(index_elements=["key"])
    ).rowcount
    if not inserted:
        return "duplicate", None
    state = db.get(PracticeState, (a.pupil, a.item))
    if state is None:
        state = PracticeState(
            pupil_id=a.pupil,
            item_id=a.item,
            box=1,
            due_at=now,
            answers=0,
            misses=0,
            schedule_version=practice.SCHEDULE_VERSION,
        )
        db.add(state)
    state.box, state.due_at = practice.next_state(state.box, correct, now)
    state.answers += 1
    state.misses += 0 if correct else 1
    state.schedule_version = practice.SCHEDULE_VERSION
    db.flush()
    return "ok", correct


def _apply_event(
    db: Session, e: EventIn, pupils: set[int], school_id: int, now: datetime
) -> Status:
    if e.pupil not in pupils:
        return "rejected"
    if e.kind == "practice":
        if e.story is not None:
            return "rejected"
    elif e.story is None or not _visible(db.get(ContentVersion, e.story), school_id):
        return "rejected"
    inserted = db.execute(
        insert(ReadingEvent)
        .values(
            key=e.key,
            pupil_id=e.pupil,
            version_id=e.story,
            kind=e.kind,
            seconds=e.seconds,
            received_at=now,
        )
        .on_conflict_do_nothing(index_elements=["key"])
    ).rowcount
    return "ok" if inserted else "duplicate"


@router.post("/api/sync")
def sync(body: SyncIn, db: Db, cls: Annotated[SchoolClass | None, Depends(auth.device_class)]):
    """Store a batch from a device's outbox. Every entry gets a status: ok, duplicate (already
    stored; the device can forget it) or rejected (will never be stored; forget it too).

    Only a device a teacher opened for a class may send, and only for pupils in that class.
    A closed device gets 401 and keeps its outbox until a teacher opens it again."""
    if cls is None:
        raise HTTPException(401, "This device is not open for a class")
    pupils = {p.id for p in auth.class_list(db, cls)}
    pool = exercises.pool(db, cls.school_id)
    now = _now()
    out: dict[str, dict] = {}
    for a in body.answers:
        status, correct = _apply_answer(db, a, pupils, pool, now)
        out[a.key] = {"status": status} | ({"correct": correct} if correct is not None else {})
    for e in body.events:
        out[e.key] = {"status": _apply_event(db, e, pupils, cls.school_id, now)}
    db.commit()
    return {"results": out}


# Teacher pages (Pashto checks, class progress) live in their own module.
from mashal.library.teacher_routes import router as _teacher_router  # noqa: E402

router.include_router(_teacher_router)
