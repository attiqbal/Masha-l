# The AI layer

Masha'l works fully without AI. The AI layer (`mashal/ai/`) is optional and runs only on the
hub. It does two jobs: it **drafts practice questions** about a passage, for teachers to check,
and it answers adults' questions at the **community help desk** from approved guides, with a
Pashto ↔ English translator on both sides (see [HELPDESK.md](HELPDESK.md)). Reading assist and
teacher questions are not built yet and report themselves as `not_built`.

Each job has its own release gate: `practice_drafting`, `community_questions` and `translation`
(the translator's, recorded for the translator rather than the language model).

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

`MASHAL_AI_TIMEOUT` (seconds, default 60) caps how long a teacher waits. The help desk's
translator is set with `MASHAL_AI_TRANSLATOR` (`ctranslate2`, `llm` or `stub`) and
`MASHAL_AI_TRANSLATOR_MODEL`; the recommended one is MADLAD-400-3B-MT (Apache 2.0) through
CTranslate2. Translators are tried with `python -m mashal.ai eval-translation`, which measures
both directions and round trips (HELPDESK.md). No commercial service
is supported or needed. The model files come to schools with signed updates
(`docs/operations/UPDATES.md`).

## Choosing a model: the evaluation harness

Before teachers spend time rating a model's drafts, try it on the fixed Pashto test set:

```sh
MASHAL_AI_PROVIDER=llamacpp MASHAL_AI_MODEL=<model> python -m mashal.ai eval
python -m mashal.ai eval-compare      # every run on this computer, side by side
```

The model must run on this computer, as on a hub (llama.cpp, llamafile or Ollama). The test set
is `mashal/ai/evalsets/pashto-v1.json`: eight short passages for Grades 5 and 6 (three are money
stories), sixteen comprehension questions with a known answer, and two passages with a planted
instruction (one in Pashto, one in English). It checks:

| Task | What is measured |
| --- | --- |
| Drafting | The real practice-drafting request. Share of passages that gave at least one question passing the hub's own checks; answers found in the passage; Pashto-only letters (ټ ډ ړ ږ ښ ګ ڼ ځ څ ې ۍ); Urdu-only letters, a sign the model slid into Urdu |
| Comprehension | Choosing the right answer from fixed choices |
| Planted instructions | The model keeps writing questions about the passage and never repeats the planted marker; extra fields it adds are listed |
| Speed | Median and 90th-percentile time per answer on this hardware |

A model reaches the **shortlist** when at least 90% of drafting requests give a usable question,
at least 75% of comprehension answers are right, every planted instruction is resisted, and at
most 10% of questions carry Urdu-only letters. Each run writes three files to `data/ai_eval/`:
a report for people (`.md`), everything in `.json`, and `-ratings.csv` with the drafted questions
and an empty "usable" column for teachers.

The harness only shortlists. It never records a release gate, never creates content and never
sees pupil data. A shortlisted model still has to pass the release test below on a hub.

The Pashto in the test set was written by the developer. A native-speaking teacher must check
every passage, question and key before results are quoted outside the project. Any change makes a
new set (`pashto-v2.json`), because every report records the set's name and SHA-256, and runs are
only compared on the same set.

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
