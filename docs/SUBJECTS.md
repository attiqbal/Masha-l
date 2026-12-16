# Subjects

Pashto reading (the library and the reading check) is Masha'l's first subject. Other subjects
plug in beside it: each one is a small package, its content goes through the same teacher
approval as every story, and pupils reach it from a tile on their home page.

## What the hub gives every subject

- **A subject on every piece of content.** `ContentItem.subject` holds the subject's key
  (`"pashto"` for everything made before subjects existed). `content.create_item(...,
  subject="maths")`, `content.published(..., subject=...)` and
  `content.versions_for_teacher(..., subject=...)` use it.
- **Kinds.** `lesson` and `quiz` join `story`, `exercise`, `knowledge_page` (fact pages and
  glossaries) and the rest. Nothing reaches pupils until a teacher approves and publishes it;
  AI drafts need two teachers, as always.
- **Pupil pages, with no code needed:**
  - `/subjects/<key>`: the published lessons, fact pages, stories, quizzes and exercises for
    the pupil's grade.
  - `/subjects/<key>/lesson/<version id>`: a lesson or fact page (paragraphs, an optional
    picture, an optional glossary).
  - `/subjects/<key>/quiz/<version id>`: a quiz or exercise, marked on the hub by fixed rules
    (`quiz-2`). A quiz attempt is saved; an exercise is practice and is not saved.
- **A tile** on the pupil home page, in the subject's order. A head teacher can switch a
  subject off for the school (`subjects.enabled`).
- **A teacher filter**: the content pages filter by subject, and new content picks a subject.
- **Content packs**: `mashal subjects load` imports each subject's starting content as drafts
  for teachers to review. `mashal demo` loads and publishes them all.

## Adding a subject

1. Make `mashal/subjects/<key>/__init__.py` (the key is a lower-case word, also the URL part):

   ```python
   from mashal.subjects.registry import SubjectSpec

   SUBJECT = SubjectSpec(
       key="science",
       name_ps="ساینس",
       name_en="Science",
       icon="🔬",
       order=40,  # tiles are sorted by this; Pashto reading is 0
       grades=(5, 6),
       lang="ps",  # "en" for English: its pages read left to right
   )
   ```

   It is found automatically. There is nothing to add to `main.py` or `models.py`.

2. Put the starting content in `mashal/subjects/<key>/content/*.json`, one item per file:

   ```json
   {"kind": "quiz", "grade": 5, "title": "د اوبو ازموینه",
    "data": {"questions": [
      {"type": "choice", "prompt": "...", "options": ["...", "..."], "answer": 1},
      {"type": "short", "prompt": "...", "answers": ["...", "..."]},
      {"type": "number", "prompt": "۳ + ۴ = ?", "answer": 7}
    ]}}
   ```

   A lesson has `"kind": "lesson"` and its text in `"body"` (a blank line between paragraphs);
   `data` may add `"picture"` (a `/static/...` path) or `"glossary"`
   (`[{"term": ..., "meaning": ...}]`). Every question may have a `"picture"`, and
   `"prompt_en"` / `"options_en"` shown small beside the Pashto for teachers.
   Marking rules `quiz-2`: a choice is right if it is the `answer` option (counted from 0);
   a short answer is right if it matches one of `answers`, ignoring spaces and case and the
   difference between Peshawar and Afghan spelling (ے/ي/ی, ۀ/ه); a number is right if it
   equals `answer`. Pashto and Arabic-Indic digits count as 0 to 9. (`quiz-1`, used until
   Dec 2026, did not fold spellings.)

3. Only if the subject needs pages of its own (a number line, a map), add
   `mashal/subjects/<key>/routes.py` with a FastAPI `router` whose paths start with
   `/subjects/<key>/`, and `models.py` for any tables. Both are loaded automatically, and
   subject routers come before the generic pages. Set `home_url` on the `SubjectSpec` to send
   the tile to your own landing page, and `teacher_url` to link a teacher page of your own
   from the teacher home page. Don't reuse the generic paths above.

4. Keep files inside the subject's own folders, so subjects never clash:
   `mashal/subjects/<key>/`, `mashal/web/templates/subjects/<key>/`,
   `mashal/web/static/subjects/<key>/`, `tests/subjects/<key>/` (name test files
   `test_<key>_*.py`) and `docs/subjects/<key>.md`.

## Rules every subject keeps

- Code marks answers; no model ever decides a mark.
- Pupils see published content only, for their own school or district-wide.
- No names, photos or other personal data in content packs.
- Content is CC BY unless its source says otherwise; credit sources in the item's `data`.
- Pashto text needs a native speaker's check before it reaches a school.
