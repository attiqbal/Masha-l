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
