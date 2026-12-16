# Masha'l: product design

## How a hub works

Each school hub is a small computer (a Mac mini, M6, 24 GB in the pilot) that serves a local website to eight shared reading devices with headsets over a private Wi-Fi network. Nothing is installed on the devices. A district hub tests models, prepares approved content and signs updates, which reach schools by USB. No pupil data or AI request leaves the school.

## Screens

1. **Teacher: content approval.** Every passage, story, money story and exercise moves draft -> in review -> approved -> published -> retired. Anything AI drafted needs two teachers' approval; anything a teacher wrote needs another teacher's approval (in a one-teacher school, the head teacher's). Edits to published items create a new version.
2. **Teacher: reading check.** A pupil reads a grade-level passage aloud; the teacher marks each word read wrongly or skipped. Fixed, versioned code works out words correct per minute and suggests the next practice set.
3. **Pupil: library and practice.** Right-to-left Pashto readers with recorded audio and read-along highlighting, money stories, and practice marked by fixed rules. No pupil logins: the teacher picks the pupil from the class list.
4. **Community: elders' stories.** Pupils record elders with consent. Recordings stay on the hub and belong to the village; publishing needs the speaker's and the advisory council's agreement.
5. **Adult: knowledge packs.** Seven approved packs as text and audio; an optional assistant answers only from approved pages and says "I don't know" otherwise.
6. **Operator: hub care.** Backup, restore, signed update install and rollback, a health page and the equipment register.

## Rules the software enforces

- AI never scores, ranks or labels a child. Code scores every reading check, and the scoring method is versioned and stored with each result.
- Every AI feature is optional and stays off until it passes its own test on the hub's hardware.
- When AI is off or fails, everything still works, using only human-written text.
- Children's recordings are never published or used to train a model.
- Updates install only if signed by the district hub, and every update can be rolled back.
- Device time is logged per class, by girls and boys, so equal access can be checked.

## AI release tests

Targets are design goals, not measured results.

| AI feature | Switched on only if | If it fails |
| --- | --- | --- |
| Practice drafting (local Pashto language model) | Teachers rate at least 70% of 100 drafts usable after light edits | Teachers write by hand |
| Reading assist (local Pashto speech model) | Catches at least 80% of the errors teachers mark, wrongly flags at most 10% of correctly read words, and agrees with teachers on at least 85% of words | Teacher-marked checks only |
| Teacher questions (local retrieval over approved pages) | At least 85% of 200 questions answered correctly from the right page; no critical safety failure | Switched off; the library still works |
| Community questions (local retrieval over approved packs) | At least 85% of 200 questions answered correctly from the right pack; no critical safety failure | Packs stay available as text and audio |
| Pashto ↔ English translation for community questions (local translation model) | Native-speaking helpers rate at least 200 translations and at least 80% keep the meaning | Guide search in Pashto only; packs stay available as text and audio |

## Proposed technical approach

- Python and FastAPI, with a single-file SQLite database: a backup is one file, and the hub needs no Docker or database server.
- Plain web pages served by the hub, working in any device browser, right-to-left first.
- Local models through a swappable runner (for example Mozilla's llamafile or llama.cpp). Candidate models include Pashto adaptations of open-weight language models and Pashto Whisper fine-tunes built on Mozilla Common Voice data.
- One installer for Mac and Linux, signed updates, pinned versions and one-step rollback.

## Options considered

| Option | Why not chosen |
| --- | --- |
| A heavier web stack (Postgres, Docker, a Node build on each hub) | Too much for one local operator to maintain |
| A plugin for an existing offline learning platform such as Kolibri | The reading check and local AI would have to fit its plugin model. Masha'l will aim to import and export compatible content so schools are not locked in. |
