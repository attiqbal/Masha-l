# Masha'l: code layout

Python 3.11+, FastAPI, SQLAlchemy 2 on one SQLite file, and plain server-rendered pages
(Jinja2), right-to-left first. No Node build, no Docker, no database server.

```
mashal/
  main.py          app factory; includes each feature's router automatically
  config.py        settings from MASHAL_* environment variables (AI off by default)
  db.py            SQLAlchemy Base, engine (SQLite with foreign keys and WAL)
  models.py        registry of every feature's models module
  web/             shared base template, CSS and the Jinja2 environment
  core/            schools, classes, pupils, teachers, sign-in, content approval workflow
  library/         pupil library and practice, RTL reader
  reading_check/   teacher-marked reading checks and fixed scoring
  ops/             backup, restore, signed updates, health page
  ai/              local model runner and release tests (off by default)
  security/        request checks, headers, sign-in throttle, encrypted backups
                   (see docs/security/)
  tablet/          web app manifest, hub identity and display test page for tablets
  subjects/        subject registry, generic lesson and quiz pages, content packs
                   (one package per subject; see docs/SUBJECTS.md)
tests/
tablet/android/    Android kiosk app for pupils' tablets (Java, Gradle; see tablet/README.md)
```

## Adding a feature area

A feature package needs no edit to `main.py`:

- `mashal/<feature>/routes.py` defines `router = APIRouter(...)`. It is included if it exists. An optional `setup(app)` in the same module can add exception handlers.
- `mashal/<feature>/models.py` defines tables on `mashal.db.Base`. It is imported if it exists.
- Use `mashal.db.get_db` (also exported as `mashal.main.get_db`) as the session dependency and `mashal.web.templates` for pages
  (templates extend `base.html`).

## Rules the code keeps

- AI never approves content and never scores, ranks or labels a child.
- Content a teacher wrote needs approval from a different teacher; AI drafts need two
  teachers. In a school with one class teacher, the head teacher approves that teacher's
  work (a teacher can never approve their own writing).
- Every AI feature is off unless `MASHAL_AI_ENABLED` is set and its release test passed.
- With AI off or failing, every page still works from human-written text.
- No pupil data leaves the hub.

## Running

```
uv sync
uv run mashal serve          # http://localhost:8000
uv run pytest
```

## Core services other features use

- `mashal.core.auth.current_pupil` / `current_teacher`: FastAPI dependencies for pupil and
  teacher pages. Unauthenticated requests are redirected to the right sign-in page.
- `mashal.core.content.published(db, school_id=..., kind=..., grade=...)` and
  `get_published(db, version_id)`: the only content pupils and adults may see.
- `mashal.core.content.create_item(db, Actor.ai(requested_by=teacher), ...)`: how an AI
  feature hands over a draft. It goes to teachers for review and needs two teachers'
  approval. `Actor.ai()` and `Actor.system()` can never review, approve, publish or retire;
  the database also refuses it.
- `mashal.core.consent.has_consent(db, pupil_id, kind)`: check before recording a pupil.

## Moving content in and out

`mashal kolibri export|import` (`mashal/core/kolibri.py`) writes published content as a
Kolibri-compatible CSV channel of HTML5 apps, and imports such channels as drafts for teachers
to review. See [KOLIBRI.md](KOLIBRI.md).
