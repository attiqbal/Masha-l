"""Teacher pages for the library: Pashto checks and (later) class progress.

Teacher pages are English for now, like the reading check pages; Pashto text is shown
right-to-left. Pashto labels come with the teacher co-design workshops.
"""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from mashal.core import auth
from mashal.core import content as wf
from mashal.core.content_models import ContentItem
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.db import get_db
from mashal.library import comfort, elders, exercises, language, money, progress, strings
from mashal.web import templates

router = APIRouter(prefix="/teacher")
Db = Annotated[Session, Depends(get_db)]
CurrentTeacher = Annotated[Teacher, Depends(auth.current_teacher)]

GROUPS = {
    "story": "Stories",
    "passage": "Reading-check passages",
    "word": "Practice words",
    "letter": "Letter chart",
    "ui": "Screen labels",
}
STATE_LABELS = {
    "unchecked": "Not yet checked",
    "changed": "Changed since checked",
    "ok": "Reads correctly",
    "needs_fix": "Needs a fix",
}


def _page(request: Request, name: str, teacher: Teacher, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        f"library/teacher/{name}",
        {"teacher": teacher, "STATE_LABELS": STATE_LABELS, "GROUPS": GROUPS, **ctx},
    )


@router.get("/", response_class=HTMLResponse)
def home(request: Request, teacher: CurrentTeacher, db: Db):
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    todo = sum(1 for s in sts if s.state in ("unchecked", "changed"))
    fixes = sum(1 for s in sts if s.state == "needs_fix")
    return _page(
        request,
        "home.html",
        teacher,
        todo=todo,
        fixes=fixes,
        classes=progress.classes_for(teacher),
    )


@router.get("/classes/{class_id}", response_class=HTMLResponse)
def class_progress(request: Request, class_id: int, teacher: CurrentTeacher, db: Db):
    cls = db.get(SchoolClass, class_id)
    if cls is None or not progress.may_see(teacher, cls):
        raise HTTPException(404, "Class not found")
    return _page(
        request,
        "class.html",
        teacher,
        cu=progress.class_use(db, cls),
        money_steps=money.class_steps(db, cls),
    )


@router.get("/pupils/{pupil_id}", response_class=HTMLResponse)
def pupil_progress(request: Request, pupil_id: int, teacher: CurrentTeacher, db: Db):
    pupil = db.get(Pupil, pupil_id)
    if pupil is None or not progress.may_see(teacher, pupil.school_class):
        raise HTTPException(404, "Pupil not found")
    return _page(
        request,
        "pupil.html",
        teacher,
        pupil=pupil,
        prefs=comfort.prefs_of(db, pupil),
        **progress.pupil_detail(db, pupil),
    )


@router.post("/pupils/{pupil_id}/prefs")
def pupil_prefs(
    pupil_id: int,
    teacher: CurrentTeacher,
    db: Db,
    text_size: Annotated[int, Form()] = 0,
    high_contrast: Annotated[bool, Form()] = False,
    talking: Annotated[bool, Form()] = False,
):
    """A teacher sets reading comfort for a pupil they teach (it follows them to any tablet)."""
    pupil = db.get(Pupil, pupil_id)
    if pupil is None or not progress.may_see(teacher, pupil.school_class):
        raise HTTPException(404, "Pupil not found")
    try:
        comfort.set_prefs(
            db,
            pupil,
            text_size=text_size,
            high_contrast=high_contrast,
            talking=talking,
            by="teacher",
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.commit()
    return _go(f"/library/teacher/pupils/{pupil_id}?saved=1")


@router.get("/language", response_class=HTMLResponse)
def language_list(request: Request, teacher: CurrentTeacher, db: Db, state: str = "todo"):
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    counts = {k: sum(1 for s in sts if s.state == k) for k in STATE_LABELS}
    if state == "todo":
        shown = [s for s in sts if s.state in ("unchecked", "changed")]
    elif state in STATE_LABELS:
        shown = [s for s in sts if s.state == state]
    else:
        shown = sts
    grouped = {g: [s for s in shown if s.target.group == g] for g in GROUPS}
    return _page(
        request,
        "language.html",
        teacher,
        grouped=grouped,
        counts=counts,
        state=state,
        total=len(sts),
    )


@router.get("/language/item", response_class=HTMLResponse)
def language_item(request: Request, teacher: CurrentTeacher, db: Db, key: str, error: str = ""):
    t = language.find_target(db, teacher.school_id, key)
    if t is None:
        raise HTTPException(404, "Nothing to check with that name")
    st = language.statuses(db, [t])[0]
    nxt = _next_todo(db, teacher, after=key)
    return _page(
        request,
        "language_item.html",
        teacher,
        s=st,
        hash=language.text_hash(t.text),
        own=t.author_teacher_id == teacher.id,
        error=error,
        next_key=nxt,
        checker=db.get(Teacher, st.last.teacher_id) if st.last else None,
    )


def _next_todo(db: Session, teacher: Teacher, after: str) -> str | None:
    sts = language.statuses(db, language.all_targets(db, teacher.school_id))
    todo = [
        s.target.key
        for s in sts
        if s.state in ("unchecked", "changed") and s.target.author_teacher_id != teacher.id
    ]
    if after in todo:
        i = todo.index(after)
        todo = todo[i + 1 :] + todo[:i]
    return todo[0] if todo else None


@router.post("/language/item")
def language_check(
    teacher: CurrentTeacher,
    db: Db,
    key: Annotated[str, Form()],
    verdict: Annotated[str, Form()],
    seen: Annotated[str, Form()],
    suggestion: Annotated[str, Form()] = "",
    note: Annotated[str, Form()] = "",
):
    t = language.find_target(db, teacher.school_id, key)
    if t is None:
        raise HTTPException(404, "Nothing to check with that name")
    back = f"/library/teacher/language/item?key={quote(key)}"
    try:
        language.record(db, teacher, t, verdict, seen, suggestion, note)
    except PermissionError:
        return RedirectResponse(back + "&error=own", status_code=303)
    except ValueError as exc:
        code = "changed" if "changed" in str(exc) else "why"
        return RedirectResponse(back + f"&error={code}", status_code=303)
    db.commit()
    nxt = _next_todo(db, teacher, after=key)
    url = f"/library/teacher/language/item?key={quote(nxt)}" if nxt else "/library/teacher/language"
    return RedirectResponse(url, status_code=303)


@router.get("/language/fixes.json")
def language_fixes(teacher: CurrentTeacher, db: Db):
    """Suggested fixes to practice words, letters and labels."""
    return Response(language.export_fixes(db, teacher.school_id), media_type="application/json")


# ---- talking buttons: recordings of screen labels ----------------------------------------------


@router.get("/voices", response_class=HTMLResponse)
def voices(request: Request, teacher: CurrentTeacher, db: Db, error: str = ""):
    have = comfort.all_clips(db)
    current = comfort.clips(db)
    rows = [(key, ps, en, have.get(key), key in current) for key, (ps, en) in strings.UI.items()]
    done = sum(1 for r in rows if r[4])
    return _page(request, "voices.html", teacher, rows=rows, done=done, error=error)


@router.get("/voices/{key}/audio")
def voice_audio(request: Request, key: str, teacher: CurrentTeacher, db: Db):
    clip = comfort.all_clips(db).get(key)
    found = clip and comfort.clip_path(db, _data_dir(request), clip.file)
    if not found:
        raise HTTPException(404)
    path, mime = found
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, no-store"})


@router.post("/voices/{key}")
async def voice_save(
    request: Request,
    key: str,
    teacher: CurrentTeacher,
    db: Db,
    audio: Annotated[UploadFile, File()],
):
    data = await audio.read()
    try:
        comfort.save_clip(db, _data_dir(request), teacher, key, audio.filename or "", data)
    except ValueError as exc:
        return _go(f"/library/teacher/voices?error={quote(str(exc))}#{quote(key)}")
    db.commit()
    return _go(f"/library/teacher/voices#{quote(key)}")


@router.post("/voices/{key}/delete")
def voice_delete(request: Request, key: str, teacher: CurrentTeacher, db: Db):
    comfort.delete_clip(db, _data_dir(request), key)
    db.commit()
    return _go(f"/library/teacher/voices#{quote(key)}")


# ---- money path ------------------------------------------------------------------------------


@router.get("/money", response_class=HTMLResponse)
def money_page(request: Request, teacher: CurrentTeacher, db: Db, saved: int = 0):
    overrides = money.topic_overrides(db, teacher.school_id)
    stories = [
        (v, money.topic_of(v, overrides)) for v in money.published_money(db, teacher.school_id)
    ]
    return _page(
        request,
        "money.html",
        teacher,
        steps=money.steps(),
        stories=stories,
        path=money.path(db, teacher.school_id),
        saved=saved,
    )


@router.post("/money")
def money_set(
    teacher: CurrentTeacher,
    db: Db,
    item_id: Annotated[int, Form()],
    topic: Annotated[str, Form()] = "",
):
    item = db.get(ContentItem, item_id)
    if item is None:
        raise HTTPException(404, "No such story")
    try:
        money.set_topic(db, teacher, item, topic or None)
    except PermissionError as exc:
        raise HTTPException(404, "No such story") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.commit()
    return _go("/library/teacher/money?saved=1")


# ---- practice sets ---------------------------------------------------------------------------


@router.get("/practice", response_class=HTMLResponse)
def practice_sets(request: Request, teacher: CurrentTeacher, db: Db):
    """Every practice set not retired, with what pupils get from it and any lines skipped."""
    rows = [
        (v, exercises.parse_version(v))
        for v in exercises.sets(db, teacher.school_id, status=None)
        if v.status != "retired"
    ]
    pool = exercises.pool(db, teacher.school_id)
    return _page(
        request,
        "practice_sets.html",
        teacher,
        rows=rows,
        words=len(pool.words),
        letters=len(pool.letters),
    )


@router.post("/practice/new")
def practice_new(
    teacher: CurrentTeacher,
    db: Db,
    practice: Annotated[str, Form()],
    title: Annotated[str, Form()],
    title_en: Annotated[str, Form()] = "",
):
    if practice not in exercises.PRACTICE_KINDS or not title.strip():
        raise HTTPException(400, "A word or letter set needs a title")
    v = exercises.new_set(db, wf.Actor.of(teacher), practice, title.strip(), title_en.strip())
    db.commit()
    return _go(f"/teacher/content/{v.id}")


# ---- elders' stories ------------------------------------------------------------------------


def _data_dir(request: Request):
    return request.app.state.settings.data_dir


def _elder(db: Session, teacher: Teacher, story_id: int):
    story = elders.get(db, teacher.school_id, story_id)
    if story is None:
        raise HTTPException(404, "Story not found")
    return story


def _go(url: str) -> RedirectResponse:
    # Only ever a path on this hub, never another site.
    if not url.startswith("/") or url.startswith("//") or "\\" in url:
        raise HTTPException(400, "Bad redirect")
    return RedirectResponse(url, status_code=303)


@router.get("/elders", response_class=HTMLResponse)
def elder_list(request: Request, teacher: CurrentTeacher, db: Db):
    return _page(request, "elders.html", teacher, stories=elders.for_school(db, teacher.school_id))


@router.get("/elders/new", response_class=HTMLResponse)
def elder_new(request: Request, teacher: CurrentTeacher, db: Db, error: str = ""):
    return _page(
        request,
        "elder_new.html",
        teacher,
        error=error,
        pupils=elders.pupils_with_consent(db, teacher),
        types=sorted(elders.AUDIO_TYPES),
    )


@router.post("/elders/new")
async def elder_add(
    request: Request,
    teacher: CurrentTeacher,
    db: Db,
    audio: Annotated[UploadFile, File()],
    title: Annotated[str, Form()] = "",
    title_en: Annotated[str, Form()] = "",
    village: Annotated[str, Form()] = "",
    speaker_name: Annotated[str, Form()] = "",
    show_speaker_name: Annotated[bool, Form()] = False,
    recorded_on: Annotated[str, Form()] = "",
    recorded_by_pupil_id: Annotated[str, Form()] = "",
    consent_method: Annotated[str, Form()] = "",
    consent_witness: Annotated[str, Form()] = "",
):
    data = await audio.read(elders.MAX_BYTES + 1)
    try:
        story = elders.add(
            db,
            _data_dir(request),
            teacher,
            title=title,
            audio=data,
            filename=audio.filename or "",
            consent_method=consent_method,
            consent_witness=consent_witness,
            speaker_name=speaker_name,
            show_speaker_name=show_speaker_name,
            village=village,
            title_en=title_en,
            recorded_on=recorded_on,
            recorded_by_pupil_id=int(recorded_by_pupil_id) if recorded_by_pupil_id else None,
        )
    except elders.ElderError as exc:
        return _go(f"/library/teacher/elders/new?error={quote(str(exc))}")
    db.commit()
    return _go(f"/library/teacher/elders/{story.id}")


@router.get("/elders/{story_id}", response_class=HTMLResponse)
def elder_show(request: Request, story_id: int, teacher: CurrentTeacher, db: Db, error: str = ""):
    story = _elder(db, teacher, story_id)
    events = elders.history(db, story)
    names = {t.id: t.name for t in teacher.school.teachers}
    return _page(
        request,
        "elder.html",
        teacher,
        story=story,
        events=events,
        names=names,
        error=error,
        pupil=db.get(Pupil, story.recorded_by_pupil_id) if story.recorded_by_pupil_id else None,
    )


@router.get("/elders/{story_id}/audio")
def elder_audio_teacher(request: Request, story_id: int, teacher: CurrentTeacher, db: Db):
    story = _elder(db, teacher, story_id)
    path = elders.audio_path(_data_dir(request), story)
    if path is None:
        raise HTTPException(404)
    return FileResponse(
        path, media_type=story.audio_type, headers={"Cache-Control": "private, no-store"}
    )


@router.post("/elders/{story_id}/share")
def elder_share(story_id: int, teacher: CurrentTeacher, db: Db, share: Annotated[int, Form()]):
    story = _elder(db, teacher, story_id)
    try:
        elders.share_with_school(db, story, teacher, bool(share))
    except elders.ElderError as exc:
        return _go(f"/library/teacher/elders/{story_id}?error={quote(str(exc))}")
    db.commit()
    return _go(f"/library/teacher/elders/{story_id}")


@router.post("/elders/{story_id}/publish")
def elder_publish(
    story_id: int,
    teacher: CurrentTeacher,
    db: Db,
    council_agreed_on: Annotated[str, Form()] = "",
    speaker_agreed: Annotated[bool, Form()] = False,
    note: Annotated[str, Form()] = "",
):
    story = _elder(db, teacher, story_id)
    try:
        elders.agree_publication(
            db,
            story,
            teacher,
            speaker_agreed=speaker_agreed,
            council_agreed_on=council_agreed_on,
            note=note,
        )
    except elders.ElderError as exc:
        return _go(f"/library/teacher/elders/{story_id}?error={quote(str(exc))}")
    db.commit()
    return _go(f"/library/teacher/elders/{story_id}")


@router.post("/elders/{story_id}/withdraw")
def elder_withdraw(
    request: Request,
    story_id: int,
    teacher: CurrentTeacher,
    db: Db,
    confirm: Annotated[bool, Form()] = False,
    note: Annotated[str, Form()] = "",
):
    story = _elder(db, teacher, story_id)
    if not confirm:
        return _go(f"/library/teacher/elders/{story_id}?error=" + quote("tick the box to confirm"))
    elders.withdraw(db, _data_dir(request), story, teacher, note)
    db.commit()
    return _go(f"/library/teacher/elders/{story_id}")
