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
tests/
```

## Adding a feature area

A feature package needs no edit to `main.py`:

- `mashal/<feature>/routes.py` defines `router = APIRouter(...)`. It is included if it exists. An optional `setup(app)` in the same module can add exception handlers.
- `mashal/<feature>/models.py` defines tables on `mashal.db.Base`. It is imported if it exists.
- Use `mashal.db.get_db` (also exported as `mashal.main.get_db`) as the session dependency and `mashal.web.templates` for pages
  (templates extend `base.html`).

## Rules the code keeps

- AI never approves content and never scores, ranks or labels a child.
- Every AI feature is off unless `MASHAL_AI_ENABLED` is set and its release test passed.
- With AI off or failing, every page still works from human-written text.
- No pupil data leaves the hub.

## Running

```
uv sync
uv run mashal serve          # http://localhost:8000
uv run pytest
```
