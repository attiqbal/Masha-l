"""English pages: the pupil's English home, the left-to-right reader, listening slots, word
practice, and the teacher's page for listening recordings.

Unit quizzes open in the framework's quiz page, which saves the attempt. Everything else has a
page here, because English needs more than the generic pages give: sounds and word lists with
Pashto glosses, grammar rules with their questions, reading left to right in the library
reader, the teacher's audio, and word practice built from the published word sets. Practice
here is marked by fixed rules and not saved.
"""

import hashlib
import os
import re
from datetime import date
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentVersion
from mashal.core.models import Pupil, Teacher
from mashal.db import get_db
from mashal.library.elders import AUDIO_TYPES
from mashal.library.routes import asset_version
from mashal.security.uploads import audio_matches
from mashal.subjects.english import marking
from mashal.subjects.english.packs import CURRICULUM, STRAND_LABELS
from mashal.web import templates

KEY = "english"
router = APIRouter(prefix=f"/subjects/{KEY}", tags=["english"])
Db = Annotated[Session, Depends(get_db)]
CurrentPupil = Annotated[Pupil, Depends(auth.current_pupil)]
CurrentTeacher = Annotated[Teacher, Depends(auth.current_teacher)]

MEDIA_DIR = "english_audio"
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # a one-minute script is well under this
AUDIO_NAME = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{2,5}$")
MAX_ROUND = 50


def media_dir(request: Request) -> Path:
    d = Path(request.app.state.settings.data_dir) / "media" / MEDIA_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _strand(v: ContentVersion) -> str:
    return (v.data or {}).get("strand", "")


def _is_english(v: ContentVersion | None) -> bool:
    return v is not None and getattr(v.item, "subject", None) == KEY


def _published(db: Session, school_id: int, grade: int | None = None) -> list[ContentVersion]:
    return wf.published(db, school_id=school_id, grade=grade, subject=KEY)


STUDY_STRANDS = ("phonics", "sight_words", "vocabulary", "grammar")


def _for_pupil(
    db: Session, pupil: Pupil, version_id: int, strand: str | tuple[str, ...]
) -> ContentVersion:
    v = wf.get_published(db, version_id)
    school_id = pupil.school_class.school_id
    if (
        not _is_english(v)
        or _strand(v) not in ((strand,) if isinstance(strand, str) else strand)
        or v.item.school_id not in (None, school_id)
    ):
        raise HTTPException(404)
    return v


def _page(request: Request, name: str, pupil: Pupil | None = None, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        f"subjects/english/{name}",
        {"lang": "en", "dir": "ltr", "v": asset_version(), "pupil": pupil, **ctx},
    )


def _answers(form) -> dict[int, str]:
    out = {}
    for k, val in form.items():
        if k.startswith("q") and k[1:].isdigit():
            out[int(k[1:])] = str(val)[:200]
    return out


def _audio_url(v: ContentVersion) -> str | None:
    audio = (v.data or {}).get("audio") or {}
    name = audio.get("file", "")
    return f"/subjects/{KEY}/audio/{name}" if AUDIO_NAME.match(name) else None


# --- pupils -------------------------------------------------------------------------------


@router.get("/home", response_class=HTMLResponse)
def home(request: Request, db: Db, pupil: CurrentPupil, grade: int | None = None):
    own = pupil.school_class.grade
    grade = grade if grade in (5, 6) else (own if own in (5, 6) else 5)
    items = _published(db, pupil.school_class.school_id, grade)
    strands = [
        (key, label, [v for v in items if _strand(v) == key])
        for key, label in STRAND_LABELS.items()
    ]
    has_words = any(_strand(v) in ("vocabulary", "sight_words") for v in items)
    return _page(request, "home.html", pupil, grade=grade, strands=strands, has_words=has_words)


def link_for(v: ContentVersion) -> str:
    strand = _strand(v)
    if strand == "reader":
        return f"/subjects/{KEY}/read/{v.id}"
    if strand == "listening":
        return f"/subjects/{KEY}/listen/{v.id}"
    if strand in STUDY_STRANDS:
        return f"/subjects/{KEY}/study/{v.id}"
    return f"/subjects/{KEY}/quiz/{v.id}"


templates.env.globals.setdefault("english_link", link_for)


@router.get("/study/{version_id}", response_class=HTMLResponse)
def study(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, STUDY_STRANDS)
    return _page(request, "study.html", pupil, item=v, strand=_strand(v), result=None)


@router.post("/study/{version_id}", response_class=HTMLResponse)
async def study_check(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, STUDY_STRANDS)
    result = marking.mark((v.data or {}).get("questions", []), _answers(await request.form()))
    return _page(request, "study.html", pupil, item=v, strand=_strand(v), result=result)


@router.get("/read/{version_id}", response_class=HTMLResponse)
def read(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, "reader")
    paragraphs = [p.split() for p in v.body.split("\n") if p.strip()]
    return _page(request, "read.html", pupil, story=v, paragraphs=paragraphs, result=None)


@router.post("/read/{version_id}", response_class=HTMLResponse)
async def read_check(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, "reader")
    result = marking.mark((v.data or {}).get("questions", []), _answers(await request.form()))
    paragraphs = [p.split() for p in v.body.split("\n") if p.strip()]
    return _page(request, "read.html", pupil, story=v, paragraphs=paragraphs, result=result)


@router.get("/listen/{version_id}", response_class=HTMLResponse)
def listen(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, "listening")
    return _page(request, "listen.html", pupil, item=v, audio=_audio_url(v), result=None)


@router.post("/listen/{version_id}", response_class=HTMLResponse)
async def listen_check(request: Request, version_id: int, db: Db, pupil: CurrentPupil):
    v = _for_pupil(db, pupil, version_id, "listening")
    result = marking.mark((v.data or {}).get("questions", []), _answers(await request.form()))
    return _page(request, "listen.html", pupil, item=v, audio=_audio_url(v), result=result)


def _word_round(db: Session, pupil: Pupil, grade: int, n: int) -> tuple[str, list[dict]]:
    words = [
        w
        for v in _published(db, pupil.school_class.school_id, grade)
        if _strand(v) in ("vocabulary", "sight_words")
        for w in (v.data or {}).get("words", [])
    ]
    seed = f"{pupil.id}:{date.today().isoformat()}:{grade}:{n}"
    return seed, marking.word_round(words, seed)


def _grade_of(pupil: Pupil, grade: int | None) -> int:
    if grade in (5, 6):
        return grade
    return pupil.school_class.grade if pupil.school_class.grade in (5, 6) else 5


@router.get("/words", response_class=HTMLResponse)
def words(request: Request, db: Db, pupil: CurrentPupil, grade: int | None = None, round: int = 1):
    grade, n = _grade_of(pupil, grade), max(1, min(round, MAX_ROUND))
    _, questions = _word_round(db, pupil, grade, n)
    return _page(request, "words.html", pupil, grade=grade, n=n, questions=questions, result=None)


@router.post("/words", response_class=HTMLResponse)
async def words_check(request: Request, db: Db, pupil: CurrentPupil):
    form = await request.form()
    try:
        grade, n = int(form.get("grade", 0)), int(form.get("round", 1))
    except ValueError:
        raise HTTPException(400) from None
    grade, n = _grade_of(pupil, grade), max(1, min(n, MAX_ROUND))
    _, questions = _word_round(db, pupil, grade, n)
    result = marking.mark(questions, _answers(form), marking.WORD_RULES)
    return _page(request, "words.html", pupil, grade=grade, n=n, questions=questions, result=result)


@router.get("/audio/{name}")
def audio(
    request: Request,
    name: str,
    pupil: Annotated[Pupil | None, Depends(auth.optional_pupil)],
    teacher: Annotated[Teacher | None, Depends(auth.optional_teacher)],
):
    if pupil is None and teacher is None:
        raise HTTPException(403)
    if not AUDIO_NAME.match(name):
        raise HTTPException(404)
    folder = os.path.normpath(media_dir(request))
    path = os.path.normpath(os.path.join(folder, name))
    if not path.startswith(folder + os.sep) or not os.path.isfile(path):
        raise HTTPException(404)
    return FileResponse(path)


# --- teachers -----------------------------------------------------------------------------


@router.get("/teacher", response_class=HTMLResponse)
def teacher_page(request: Request, db: Db, teacher: CurrentTeacher, msg: str = ""):
    versions = [v for v in wf.versions_for_teacher(db, teacher, subject=KEY) if _strand(v)]
    latest: dict[int, ContentVersion] = {}
    for v in versions:  # newest first: keep each item's newest version
        latest.setdefault(v.item_id, v)
    rows = sorted(
        latest.values(),
        key=lambda v: (
            v.item.grade or 0,
            list(STRAND_LABELS).index(_strand(v)) if _strand(v) in STRAND_LABELS else 99,
            v.title,
        ),
    )
    return _page(
        request,
        "teacher.html",
        teacher=teacher,
        rows=rows,
        labels=STRAND_LABELS,
        curriculum=CURRICULUM,
        audio_url=_audio_url,
        msg=msg,
        accept=",".join(sorted(AUDIO_TYPES)),
    )


def attach_audio(db: Session, teacher: Teacher, v: ContentVersion, name: str) -> ContentVersion:
    """Put a recording on a listening slot. It goes through review like any edit: a draft is
    changed in place; an approved or published slot gets a new draft version."""
    actor = wf.Actor.of(teacher)
    data = dict(v.data or {})
    data["audio"] = {"file": name, "recorded_by": teacher.name}
    if v.status == "draft":
        wf.edit_draft(db, v, actor, data=data)
        return v
    if v.status in ("approved", "published"):
        return wf.new_version(db, v.item, actor, data=data)
    raise wf.WorkflowError("this version is in review; wait for the review, then add audio")


@router.post("/teacher/audio/{version_id}")
async def upload_audio(
    request: Request,
    version_id: int,
    db: Db,
    teacher: CurrentTeacher,
    audio: Annotated[UploadFile, File()],
):
    v = db.get(ContentVersion, version_id)
    if not _is_english(v) or _strand(v) != "listening":
        raise HTTPException(404)
    if v.item.school_id not in (None, teacher.school_id):
        raise HTTPException(404)
    ext = Path(audio.filename or "").suffix.lower()
    blob = await audio.read(MAX_AUDIO_BYTES + 1)
    problem = ""
    if ext not in AUDIO_TYPES:
        problem = "Use a sound file (" + ", ".join(sorted(AUDIO_TYPES)) + ")."
    elif not blob:
        problem = "The recording is empty."
    elif len(blob) > MAX_AUDIO_BYTES:
        problem = "The recording is too large (15 MB at most)."
    elif not audio_matches(ext, blob):
        problem = f"This file is not a {ext} sound recording."
    if problem:
        return RedirectResponse(f"/subjects/{KEY}/teacher?msg={quote(problem)}", status_code=303)
    name = hashlib.sha256(blob).hexdigest()[:32] + ext
    (media_dir(request) / name).write_bytes(blob)
    try:
        target = attach_audio(db, teacher, v, name)
    except wf.WorkflowError as exc:
        db.rollback()
        return RedirectResponse(f"/subjects/{KEY}/teacher?msg={quote(str(exc))}", status_code=303)
    db.commit()
    # Another teacher reviews the recording before pupils hear it.
    return RedirectResponse(f"/teacher/content/{target.id}", status_code=303)
