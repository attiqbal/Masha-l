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

- `/reading-check/`: classes
- `/reading-check/classes/{id}`: each pupil's latest result, change since first check, band
  counts, median WCPM (also by girls and boys)
- `/reading-check/pupils/{id}`: progress chart, history, start a check
- `/reading-check/run?pupil_id=&passage_id=`: the teacher screen (timer, tap to mark)
- JSON: `POST /reading-check/api/score` (preview, stores nothing),
  `GET /reading-check/api/pupils/{id}/results`, `GET /reading-check/api/classes/{id}/summary`

## Temporary stand-ins

Classes, pupils and passages are read only through [`roster.py`](roster.py), from the
`rc_stub_*` tables, until the core models and content approval land. Then `roster.py`
switches to them and `pupil_id` / `class_id` become foreign keys.

Try it with made-up data:

```
MASHAL_DATA_DIR=./demo uv run python -m mashal.reading_check.sample
MASHAL_DATA_DIR=./demo uv run mashal serve    # open http://localhost:8000/reading-check/
```

## Recording (off, for later)

[`recording.py`](recording.py) is a hook only; no page uses it. If a later feature needs
the audio of a check, it gets it for the length of one `with` block in a private folder,
then the file is overwritten and deleted, even on error. Leftovers from a power cut are
purged at start-up. Audio is never stored in the database, published, or used for training.
