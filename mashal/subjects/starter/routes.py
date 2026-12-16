"""Starter pages: the pupil's cards and practice, and the teacher's decks and audio slots.

Pupil pages are Pashto and right to left, built on the library layout (same navigation, text
size, contrast and talking buttons). They work without JavaScript: practice is a form per
item, marked on the hub by fixed rules. Teacher pages are English, like the library's.
"""

from typing import Annotated
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, object_session

from mashal.core import auth
from mashal.core.models import Pupil, Teacher
from mashal.db import get_db
from mashal.library import comfort
from mashal.library.routes import asset_version
from mashal.subjects.starter import audio, practice, store, strings
from mashal.subjects.starter.decks import DECK_TYPES, pashto_digits
from mashal.web import templates

router = APIRouter(prefix="/subjects/starter", tags=["starter"])
Db = Annotated[Session, Depends(get_db)]
CurrentPupil = Annotated[Pupil, Depends(auth.current_pupil)]
CurrentTeacher = Annotated[Teacher, Depends(auth.current_teacher)]
HOME = "/subjects/starter/home"

PROMPTS = {
    "picture": "which_word",
    "match": "which_picture",
    "next": "what_next",
    "first": "first_letter",
    "listen": "listen_pick",
}


def _page(request: Request, name: str, pupil: Pupil, **ctx) -> HTMLResponse:
    db = object_session(pupil)
    prefs = comfort.prefs_of(db, pupil)
    response = templates.TemplateResponse(
        request,
        f"subjects/starter/{name}",
        {
            "t": strings.ps,
            "t_en": strings.en,
            "v": asset_version(),
            "pupil": pupil,
            "prefs": prefs,
            "voices": comfort.voice_urls(db) if prefs.talking else {},
            "digits": pashto_digits,
            **ctx,
        },
    )
    response.headers["Cache-Control"] = "private, no-cache"
    return response


def _teacher_page(request: Request, name: str, teacher: Teacher, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(
        request, f"subjects/starter/{name}", {"teacher": teacher, **ctx}
    )


def _deck(db: Session, pupil: Pupil, version_id: int):
    v = store.published(db, pupil.school_class.school_id, version_id)
    if v is None:
        raise HTTPException(404, "No such deck")
    return v, store.deck_of(v)


def _data_dir(request: Request):
    return request.app.state.settings.data_dir


# ---- pupil pages ------------------------------------------------------------------------------


@router.get("/home", response_class=HTMLResponse)
def home(request: Request, db: Db, pupil: CurrentPupil):
    decks = [(v, store.deck_of(v)) for v in store.versions(db, pupil.school_class.school_id)]
    return _page(request, "home.html", pupil, decks=[(v, d) for v, d in decks if d.cards])


@router.get("/deck/{version_id}", response_class=HTMLResponse)
def deck_page(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v, deck = _deck(db, pupil, version_id)
    return _page(request, "deck.html", pupil, version=v, deck=deck, clips=audio.urls(db, deck))


def _practice_page(request, pupil, v, deck, clips, seed, i, right, result=None):
    ids = practice.round_items(deck, seed, frozenset(clips))
    if i >= len(ids):
        return _page(
            request,
            "practice_done.html",
            pupil,
            version=v,
            deck=deck,
            right=right,
            total=len(ids),
            again=f"/subjects/starter/deck/{v.id}/practice?seed={quote(seed + 'x')}",
        )
    it = practice.item(deck, ids[i], frozenset(clips))
    return _page(
        request,
        "practice.html",
        pupil,
        version=v,
        deck=deck,
        item=it,
        prompt_key=PROMPTS[it.kind],
        clip=clips.get(it.key, ""),
        seed=seed,
        i=i,
        right=right,
        total=len(ids),
        result=result,
        next_url=f"/subjects/starter/deck/{v.id}/practice?"
        + urlencode({"seed": seed, "i": i + 1, "right": right}),
    )


@router.get("/deck/{version_id}/practice", response_class=HTMLResponse)
def practice_get(
    request: Request,
    version_id: int,
    db: Db,
    pupil: CurrentPupil,
    seed: str = "",
    i: int = 0,
    right: int = 0,
):
    v, deck = _deck(db, pupil, version_id)
    seed = seed[:40] or f"{pupil.id}"
    clips = audio.urls(db, deck)
    return _practice_page(request, pupil, v, deck, clips, seed, max(i, 0), max(right, 0))


@router.post("/deck/{version_id}/practice", response_class=HTMLResponse)
def practice_post(
    request: Request,
    version_id: int,
    db: Db,
    pupil: CurrentPupil,
    item_id: Annotated[str, Form()],
    answer: Annotated[str, Form()],
    seed: Annotated[str, Form()] = "",
    i: Annotated[int, Form()] = 0,
    right: Annotated[int, Form()] = 0,
):
    """Mark one answer by the fixed rule. Nothing is stored: practice is a study aid."""
    v, deck = _deck(db, pupil, version_id)
    clips = audio.urls(db, deck)
    it = practice.item(deck, item_id, frozenset(clips))
    if it is None:
        raise HTTPException(404, "No such item")
    correct = practice.mark(it, answer)
    right = max(right, 0) + (1 if correct else 0)
    ids = practice.round_items(deck, seed[:40], frozenset(clips))
    i = max(i, 0)
    if i >= len(ids) or ids[i] != item_id:
        # The deck changed under the pupil (a new version was published): start a new round.
        return RedirectResponse(f"/subjects/starter/deck/{v.id}/practice", status_code=303)
    result = {"correct": correct, "answer": answer}
    return _practice_page(request, pupil, v, deck, clips, seed[:40], i, right, result)


@router.get("/audio/{file}")
def clip(
    request: Request,
    file: str,
    db: Db,
    pupil: Annotated[Pupil | None, Depends(auth.optional_pupil)],
    teacher: Annotated[Teacher | None, Depends(auth.optional_teacher)],
):
    """A teacher's recording of a card. For a signed-in pupil or teacher only."""
    if pupil is None and teacher is None:
        raise HTTPException(404)
    found = audio.path_of(db, _data_dir(request), file)
    if found is None:
        raise HTTPException(404)
    path, mime = found
    return FileResponse(
        path, media_type=mime, headers={"Cache-Control": "private, max-age=31536000, immutable"}
    )


# ---- teacher pages ----------------------------------------------------------------------------


@router.get("/teacher", response_class=HTMLResponse)
def teacher_home(request: Request, db: Db, teacher: CurrentTeacher):
    rows = []
    for v in store.latest_versions(db, teacher.school_id):
        deck = store.deck_of(v)
        rows.append((v, deck, len(audio.current(db, deck))))
    published_ids = {v.item_id for v in store.versions(db, teacher.school_id)}
    return _teacher_page(
        request, "teacher.html", teacher, rows=rows, published_ids=published_ids, types=DECK_TYPES
    )


def _teacher_deck(db: Session, teacher: Teacher, version_id: int):
    v = store.for_teacher(db, teacher.school_id, version_id)
    if v is None:
        raise HTTPException(404, "No such deck")
    return v, store.deck_of(v)


@router.get("/teacher/deck/{version_id}/audio", response_class=HTMLResponse)
def teacher_audio(
    request: Request, version_id: int, db: Db, teacher: CurrentTeacher, error: str = ""
):
    v, deck = _teacher_deck(db, teacher, version_id)
    have = audio.clips(db, deck.type.key)
    rows = [(c, have.get(c.key), audio.is_current(have.get(c.key), c)) for c in deck.cards]
    done = sum(1 for r in rows if r[2])
    return _teacher_page(
        request,
        "teacher_audio.html",
        teacher,
        version=v,
        deck=deck,
        rows=rows,
        done=done,
        error=error,
    )


def _local_redirect(url: str) -> RedirectResponse:
    # Only ever a path on this hub, never another site.
    if not url.startswith("/") or url.startswith("//") or "\\" in url:
        raise HTTPException(400, "Bad redirect")
    return RedirectResponse(url, status_code=303)


@router.post("/teacher/deck/{version_id}/audio/{key}")
async def teacher_audio_save(
    request: Request,
    version_id: int,
    key: str,
    db: Db,
    teacher: CurrentTeacher,
    file: Annotated[UploadFile, File(alias="audio")],
):
    v, deck = _teacher_deck(db, teacher, version_id)
    back = f"/subjects/starter/teacher/deck/{v.id}/audio"
    data = await file.read(audio.MAX_CLIP_BYTES + 1)
    try:
        audio.save(db, _data_dir(request), teacher, deck, key, file.filename or "", data)
    except audio.AudioError as exc:
        return _local_redirect(f"{back}?error={quote(str(exc))}#c-{quote(key)}")
    db.commit()
    return _local_redirect(f"{back}#c-{quote(key)}")


@router.post("/teacher/deck/{version_id}/audio/{key}/delete")
def teacher_audio_delete(
    request: Request, version_id: int, key: str, db: Db, teacher: CurrentTeacher
):
    v, deck = _teacher_deck(db, teacher, version_id)
    audio.delete(db, _data_dir(request), deck.type.key, key)
    db.commit()
    return _local_redirect(f"/subjects/starter/teacher/deck/{v.id}/audio#c-{quote(key)}")
