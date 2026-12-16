# Contributing to Masha'l

Thank you for helping. Masha'l is for children and teachers in village schools, so a few rules
matter more here than in most projects. Please read them before opening a pull request.

## Ways to help

- **Check Pashto.** Every sample story, letter and interface string is marked "not yet checked"
  until a native speaker and a teacher have reviewed it. Teachers can do this in the hub itself
  (Library → Pashto checks), or open an issue quoting the text and the correction.
- **Write stories and money stories** for Grades 5-6, under CC BY 4.0. Never copy textbook text
  without permission.
- **Test on real devices**: low-cost Android tablets, e-paper readers, old browsers.
- **Code**: see the issues, or the "Still to decide" list in [docs/PLAN.md](docs/PLAN.md).

## Rules the code keeps

These are tested; a change that breaks one will not be merged.

1. **AI never approves content and never scores, ranks or labels a child.** Reading checks are
   scored by fixed, versioned code (`mashal/reading_check/scoring.py`); the version is stored
   with every result.
2. **Teachers decide what children see.** Only published content reaches pupils. A teacher never
   approves their own writing; AI drafts need two different teachers.
3. **Every AI feature is off by default** and works only after passing its release test. With
   AI off or failing, every page still works from human-written text.
4. **No pupil data leaves the hub.** The district receives only anonymised class totals. No
   analytics, no third-party scripts, fonts or CDNs: the hub must work with no internet.
5. **Children's recordings are never published or used for training.** Recording needs
   recorded guardian consent.
6. **Right to left first.** Pupil pages are Pashto and `dir="rtl"`; use logical CSS properties.

Never put a real child's name, photo, recording or result in an issue, test or screenshot.
Use the demo school (`mashal.core.demo`), whose names and results are invented.

## Set up

You need [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer.

```
uv sync
uv run mashal demo            # the demo hub at http://localhost:8000, PIN 1234
uv run ruff check . && uv run ruff format --check .
uv run pytest                 # unit and page tests
```

Browser tests drive the demo walkthrough in Chromium:

```
uv sync --group e2e
uv run playwright install chromium
uv run pytest tests_e2e
MASHAL_SCREENSHOTS=docs/screenshots uv run pytest tests_e2e   # refresh README screenshots
```

## Code layout

One package per area, each owning its own tables and pages; see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). A new area adds `mashal/<area>/routes.py` and
`mashal/<area>/models.py` and needs no change to `main.py`. Other areas use `core` through its
services (`mashal.core.content`, `mashal.core.auth`, `mashal.core.consent`), not its tables.

Keep it simple enough for one local operator to run: no new services, no Docker, no Node build
on the hub, one SQLite file.

## Pull requests

- Small and focused, with tests. CI runs lint, the test suite on Python 3.11 and 3.13, and the
  browser tests.
- Say what you checked by hand, and include a screenshot for page changes.
- By contributing you agree that code is licensed under Apache 2.0 and content and documents
  under CC BY 4.0.

## Reporting a security or privacy problem

Please don't open a public issue. Contact the maintainer privately (see README) with the
details, and we will reply and fix it first.
