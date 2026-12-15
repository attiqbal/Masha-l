# The AI layer

Masha'l works fully without AI. The AI layer (`mashal/ai/`) is optional, runs only on the hub,
and in year one does one job: it **drafts practice questions** about a passage, for teachers to
check. Everything else in the design's AI table (reading assist, teacher questions, community
questions) is not built yet and reports itself as `not_built`.

## What it can and cannot do

| The AI can | The AI cannot |
| --- | --- |
| Read a passage or story a teacher picks | Read pupil records, reading checks or recordings |
| Save one **draft** exercise through `create_item(db, Actor.ai(requested_by=teacher), ...)` | Submit, approve, publish or retire anything |
| Be asked by a signed-in teacher | Score, rank or label a child |
| Talk to a model server on `127.0.0.1` | Send anything off the hub, or through a proxy |

An AI draft needs approval from two different teachers before a pupil sees it; the content
workflow and the database enforce that. The model's answer is treated as untrusted text: only
questions, answers and choices in Pashto script that pass the checks in
`mashal/ai/drafting.py` are kept. Any other field the model sends (a status, a score, an
instruction) is dropped.

`tests/ai/test_ai_release.py` proves these rules on every change, partly by reading the AI
code itself: it fails if that code calls a teacher-only workflow step, creates content as
anyone but the AI, sets a status, imports pupil or reading-check code, or names anything
"score", "rank" or "assess".

## When it is on

All of these must hold, otherwise teachers see "Please write the practice by hand":

1. `MASHAL_AI_ENABLED=1` in `mashal.env`.
2. A local model is configured (`MASHAL_AI_PROVIDER`, `MASHAL_AI_MODEL`).
3. The feature's **release test passed on this hub with this model** (or `MASHAL_AI_TRIAL=1`
   while the test is being run). Changing the model switches it off until the new model passes.
4. The model has not just failed three times in a row. If it has, the AI pauses for five
   minutes (the circuit breaker) and the health page shows it.

## Setting up a local model

Any of these, started on the hub and listening on 127.0.0.1:

- **llamafile** (Mozilla) or **llama.cpp's `llama-server`**: `MASHAL_AI_PROVIDER=llamacpp`,
  `MASHAL_AI_URL=http://127.0.0.1:8080`. Answers are held to a JSON schema.
- **Ollama**: `MASHAL_AI_PROVIDER=ollama`, `MASHAL_AI_URL=http://127.0.0.1:11434`,
  `MASHAL_AI_MODEL=<model name>`.
- **stub**: no model, a fixed answer. For trying the flow and for tests.

`MASHAL_AI_TIMEOUT` (seconds, default 60) caps how long a teacher waits. No commercial service
is supported or needed. The model files come to schools with signed updates
(`docs/operations/UPDATES.md`).

## Running the release test (practice drafting)

The published threshold: teachers rate at least 100 drafts, and at least 70% are usable after
light edits.

1. Set `MASHAL_AI_ENABLED=1`, the provider and model, and `MASHAL_AI_TRIAL=1`. Restart.
2. Teachers draft practice at `/ai/practice` and rate each draft usable or not.
3. Record the result for this hub and model:
   `python -m mashal.ai gate practice_drafting --usable 74 --rated 100 --note "Khyber pilot"`.
4. If it passed, remove `MASHAL_AI_TRIAL` and restart. `python -m mashal.ai status` (or
   `/ai/status`) shows what is on and why. Publish the result, failures included.

## What is logged

`ai_calls` keeps, per request: feature, model, outcome, error type, time taken, how many
questions were kept or dropped, the teacher who asked and the draft made. Never a prompt, a
passage, an answer or anything about a pupil. Rows are deleted after 180 days.
