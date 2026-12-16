# One-minute oral reading check

A pupil reads a grade-level Pashto passage aloud for up to one minute. The teacher taps
each word read wrongly or skipped, then taps the last word reached. Fixed code, never AI,
works out the score. The rules and their version (`orf-1`) are written out at the top of
[`scoring.py`](scoring.py), and every saved result keeps that version and all its inputs.

| Measure | Rule (orf-1) |
| --- | --- |
| Words | Whitespace-separated tokens; punctuation-only tokens are not words |
| Words correct per minute | (words attempted − errors) × 60 ÷ seconds, nearest whole number, halves up |
| Accuracy | words correct ÷ words attempted, one decimal, halves up |
| Band | independent ≥ 95%, instructional 90% to under 95%, frustration < 90% (exact, not rounded) |

## Pages

Every page needs a signed-in teacher, who sees only their own school.

- `/reading-check/`: classes
- `/reading-check/classes/{id}`: each pupil's latest result, change since first check, band
  counts, median WCPM (also by girls and boys; unrecorded sex is left out of that split)
- `/reading-check/pupils/{id}`: progress chart, history, start a check
- `/reading-check/run?pupil_id=&passage_id=`: the teacher screen (timer, tap to mark)
- JSON: `POST /reading-check/api/score` (preview, stores nothing),
  `GET /reading-check/api/pupils/{id}/results`, `GET /reading-check/api/classes/{id}/summary`

## Term reports and evaluation

- **Terms and rounds** (`/reading-check/setup`): the head teacher adds school terms and the
  evaluation rounds. One button adds the plan's windows: baseline Sep-Nov 2027, mid-point
  Dec 2027-Feb 2028, endline Mar-May 2028 (docs/PLAN.md, Q2-Q4).
- **Term reports** (`/reading-check/reports`): per class, each pupil's first and latest
  check in the term, median change, band counts, girls and boys checked. Pages print
  cleanly, so "Print or save as PDF" in the browser gives the PDF with Pashto shaped
  correctly and no extra dependency.
  - School CSV: one row per pupil, with names. Stays in the school.
  - District CSV: one row per class and group (all, girls, boys). No names or ids, and
    medians are blank for groups smaller than 5.
- **Evaluation** (`/reading-check/evaluation`): while a round is open, the teacher screen
  offers it as the check's purpose. Only checks saved for a round count; a pupil's latest
  check in a round is used. Per class: pupils with baseline, endline and both, median
  baseline and endline WCPM, median and mean change, girls and boys, and a band-to-band
  table. This is descriptive only; the pilot's cluster analysis against comparison schools
  is done outside the hub. The assessor CSV uses pseudonymous pupil codes (an HMAC with the
  hub's secret), never names.

## Languages

Every teacher-page string goes through `t()` and lives in [`locales/`](locales/):
`en.json` (the source strings) and `ps.json` (Pashto). The pages switch with the link in
the header and remember the choice in a cookie; Pashto pages are right-to-left. All Pashto
strings are **drafts** (`"status": "draft"`) until a Pashto-speaking teacher checks them
and changes the status to `"reviewed"`. `/reading-check/translations` lists them side by
side. Tests fail if a page uses a string that is missing from either file.

## Where the data comes from

Classes and pupils are the core models (`mashal/core/models.py`). Passages are published
content versions of kind `passage` for the class's grade (`mashal.core.content.published`),
so only teacher-approved text is ever used. A result points at the exact version read, so
it still shows the right words after the passage is edited or retired. The teacher is the
signed-in teacher, never a form field.

## Recording (off, for later)

[`recording.py`](recording.py) is a hook only; no page uses it. If a later feature needs
the audio of a check, it gets it for the length of one `with` block in a private folder,
then the file is overwritten and deleted, even on error. It refuses to run without the
pupil's `reading_recording` guardian consent. Leftovers from a power cut are
purged at start-up. Audio is never stored in the database, published, or used for training.
