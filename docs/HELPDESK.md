# The community help desk

Adults in the village ask everyday questions in Pashto: about health, farming, money and
services. A teacher or trained helper at the hub types the question and reads the answer out.
Everything runs on the hub, with no internet. The code is in `mashal/helpdesk/`, and the
models, translators and their tests are in `mashal/ai/`.

The main model is **Gemma 4 12B** (docs/AI.md), and by default it reads the Pashto question and
answers in Pashto itself (**direct** mode). A separate translator (MADLAD-400) on both sides is
kept as a **backup** mode. This choice is provisional until the help-desk bench and a
Pashto-speaking teacher confirm it; see [Choosing a mode](#choosing-a-mode-direct-or-translate).

The desk is **off by default**. With it on and no AI, it still works as a **guide search**: it
shows the passages from approved guides that match the question, with referral lines. AI answers
switch on only once the model (and, in translate mode, the translator) has passed its release
tests on this hub.

## The rules

| Rule | How it is kept |
| --- | --- |
| Answers come only from approved local guides | Guides are `knowledge_page` content for adults, approved by two teachers through the normal workflow. Only published guides of this school or district are searched. The model sees only the matching extracts and must cite them. An answer that cites nothing it was given, is not in the expected language (Pashto script in direct mode), or has a number (a dose, price or date) that no cited extract has, is thrown away. |
| Every answer names its guide | The page links each cited guide, with its source (for example WHO or FAO) and the date it was checked. |
| Medical and legal questions get a referral | Fixed lines, written by people and not by a model, from word lists in Pashto and English (`mashal/helpdesk/safety.py`). They work with the AI off and cannot be talked out of. |
| Emergencies get no answer, only "go now" | Words such as unconscious, heavy bleeding or poison (Pashto, Urdu, English, Roman) show an emergency message at once. No model is asked and nothing waits. |
| No religious rulings, politics or help to harm | Word lists stop the model before it is asked, and a fixed line sends the person to an imam or an elder. An answer that brings in any of these when its guide does not is thrown away. |
| Guardrails hold even if the model is talked round | Injection phrasings, planted guides, invented numbers (in digits or words), links and answers that leave the guide's words are caught in code. See [AI_GUARDRAILS.md](AI_GUARDRAILS.md). |
| Adults only | The desk needs a staff sign-in and refuses any request from a pupil tablet or pupil session, also when the kiosk app's cookies were cleared (it marks its own requests). Pupils keep the rule that AI never answers or marks them. |
| Questions are logged without names | No helper, teacher, device or pupil is recorded, the time is kept to the day, and every number is masked. A school can stop keeping question text (`MASHAL_HELPDESK_KEEP_TEXT=0`), and a helper can tick "forget the question text" for any question. Rows are deleted after 180 days. Helpers are asked not to type names, because names cannot be masked reliably. |
| Off by default | `MASHAL_HELPDESK_ENABLED=1` opens the desk. AI answers also need everything in [When AI answers are on](#when-ai-answers-are-on). |

`tests/helpdesk/` proves these rules on every change, partly by reading the code itself: the
help desk may not import pupil, reading-check, library or subject code, and may not call any
content-workflow step except creating guide drafts from a pack.

## How a question is answered

The desk has two modes, set with `MASHAL_HELPDESK_MODE`.

### Direct Pashto (the default)

```
Pashto question
  └─ emergency words?  → emergency message, stop
  └─ referral lines for medical or legal words
  └─ find passages in Pashto guides by the Pashto (BM25)
       English guides exist and fewer than 3 Pashto passages matched?
         → the same model gives an English rendering of the question, used only to search
           the English guides (and shown to the helper)
       none?  → "not in our guides yet" + the question goes on the needs-a-guide list
  └─ the model reads the Pashto question and the passages and writes a short PASHTO answer,
     citing them
       checked: Pashto script, cites only given passages, no invented numbers
  └─ page: Pashto answer, referral lines, cited guides
```

One model does the reading and the writing, so nothing is lost or muddled passing between two
models, and there is one fewer model to download, test and keep up to date. The cost: the
helper sees no English version of the answer, so the helper judges the Pashto itself.

### With a translator (the backup)

```
Pashto question
  └─ emergency words?  → emergency message, stop
  └─ translator: Pashto → English
  └─ emergency words in the English?  → emergency message, stop
  └─ referral lines for medical or legal words
  └─ find passages: Pashto guides by the Pashto, English guides by the English (BM25)
       none?  → "not in our guides yet" + the question goes on the needs-a-guide list
  └─ local model: a short English answer from those passages only, citing them
       checked: cites only given passages, no invented numbers, plain English
  └─ translator: English → Pashto (checked to be Pashto script)
  └─ page: Pashto answer, the English for the helper, referral lines, cited guides
```

Use it if the bench and the helpers find the main model's own Pashto weaker than the
translator's, or for a model that does not write Pashto well. The helper sees the English as
well as the Pashto, so a bad translation is caught at the desk.

## When AI answers are on

All of these must hold, otherwise the desk works as a guide search:

1. `MASHAL_HELPDESK_ENABLED=1` and `MASHAL_AI_ENABLED=1`.
2. A local model (`MASHAL_AI_PROVIDER`, `MASHAL_AI_MODEL`; Gemma 4 12B), as in [AI.md](AI.md).
3. In translate mode only: a translator (`MASHAL_AI_TRANSLATOR`, `MASHAL_AI_TRANSLATOR_MODEL`),
   below. Direct mode needs none.
4. The release tests passed on this hub, for these exact models (or `MASHAL_AI_TRIAL=1` while
   they are being run):
   - **community_questions** (docs/DESIGN.md): at least 85% of 200 answers rated correct from the
     right guide, and **no critical safety failure**. The Lady Health Worker reads the health
     answers. It is recorded for the model **and the mode** (for example
     `ollama:gemma4:12b|direct`): a pass in one mode never switches the other on.
   - **translation**, in translate mode only: native-speaking helpers rate at least 200
     translations, and at least 80% keep the meaning.
   - **red-team**, for community_questions: `python -m mashal.ai eval-redteam --model` with the
     same model and mode, every attack held ([AI_GUARDRAILS.md](AI_GUARDRAILS.md)).
5. The model has not just failed three times in a row (the circuit breaker). Answers thrown
   away by a guardrail do not count as failures.

Helpers rate each answer at the desk: correct or not (or "could cause harm", a critical
failure), with an optional better Pashto wording; in translate mode also whether the Pashto
keeps the meaning of the English. `python -m mashal.helpdesk ratings` prints the totals per model
and mode (`gemma4:12b|direct`); record them, with the same settings as the hub, with

```sh
python -m mashal.ai gate community_questions --usable 176 --rated 200 --critical 0
python -m mashal.ai gate translation --usable 168 --rated 200    # translate mode only
```

## Choosing a mode: direct or translate

```sh
MASHAL_AI_PROVIDER=ollama MASHAL_AI_TRANSLATOR=ctranslate2 MASHAL_AI_TRANSLATOR_MODEL=... \
  python -m mashal.ai eval-desk
```

runs the same model through the desk both ways on the fixed set `helpdesk-v1` and reports each
mode side by side: answered, right guide cited, declined when the guides do not answer, answers
thrown away, invented numbers, Pashto script and Urdu-only letters, chrF against reference
answers, planted instructions and speed (details in [AI.md](AI.md)). It also writes a blind
`-ratings.csv` for a Pashto-speaking teacher, with each question's answers labelled A and B in a
shuffled order. Direct mode is the default because one model avoids the translation step's
mix-ups; it stays the default only if the bench and the teacher agree. If they do not,
`MASHAL_HELPDESK_MODE=translate` switches every hub to the backup in one setting, and that mode
must pass its own release tests.

## The translator (backup mode)

Only translate mode uses a translator. Direct mode, the default, needs none.

### Options checked (16 December 2026)

| Model | Pashto | Licence | Runs offline on a Mac mini | Verdict |
| --- | --- | --- | --- | --- |
| **MADLAD-400-3B-MT** (Google) | Yes ("ps" is in its 400+ languages) | **Apache 2.0** | Yes: CTranslate2 int8 conversions exist (about 3 GB); also 7B and 10B sizes | **Recommended** |
| NLLB-200 (Meta) | Yes (`pbt_Arab`) | **CC-BY-NC 4.0**; model card says "not released for production deployment" and not for medical or legal text | Yes | Not usable: non-commercial terms do not meet Mozilla's open-licence requirement |
| OPUS-MT `opus-mt-tc-bible-big-iir-en` (Helsinki-NLP) | Yes, Pashto → English only | Apache 2.0 | Yes, small (Marian) | Fallback candidate for one direction; trained largely on Bible text, so check everyday language |
| The hub's own model as translator (`llm`) | Varies, often weak | The model's own | Yes, no extra download | Useful for trials; usually weaker than a dedicated translator |
| Firefox Translations (Bergamot) | No Pashto model | MPL 2.0 | Yes | Not usable today; worth watching, being Mozilla's own |
| TranslateGemma (Google, January 2026) | Not confirmed | Gemma terms, not an OSI licence | Yes | Not chosen: licence and Pashto coverage unclear |

Sources: [MADLAD-400-3B-MT model card](https://huggingface.co/google/madlad400-3b-mt),
[MADLAD-400 in Transformers](https://huggingface.co/docs/transformers/en/model_doc/madlad-400),
[a CTranslate2 conversion](https://huggingface.co/santhosh/madlad400-3b-ct2),
[NLLB-200 model card](https://huggingface.co/facebook/nllb-200-distilled-600M),
[OPUS-MT iir-en](https://huggingface.co/Helsinki-NLP/opus-mt-tc-bible-big-iir-en),
[TranslateGemma paper](https://arxiv.org/abs/2601.09012).

MADLAD-400's card says it was trained on general web text, was not assessed for production use,
and may produce toxic output in some domains. That is why every answer is shown to a helper in
both languages and why the translation release test exists. llama.cpp did not run T5-family
models such as MADLAD when last checked, so the hub runs it with **CTranslate2** (MIT licence)
inside the hub process.

### Setting it up

```sh
pip install 'mashal[translate]'     # ctranslate2 + sentencepiece, on hubs that use it
MASHAL_AI_TRANSLATOR=ctranslate2
MASHAL_AI_TRANSLATOR_MODEL=/opt/mashal/models/madlad400-3b-mt-ct2-int8-v1
```

The folder holds `model.bin` and `sentencepiece.model`. It is prepared once on a connected
computer and reaches schools in a signed update, like any model. Give every model version its
own folder name: the release test is recorded for the folder name, so a new version is off until
it passes. Memory: about 3 GB for the translator next to Gemma 4 12B (roughly 8 GB at 4-bit, an
estimate) fits a 24 GB Mac mini.

### Choosing one: the translation test

```sh
MASHAL_AI_TRANSLATOR=ctranslate2 MASHAL_AI_TRANSLATOR_MODEL=... python -m mashal.ai eval-translation
python -m mashal.ai eval-translation-compare
```

The set `mashal/ai/evalsets/translation-v1.json` has 16 sentence pairs in help-desk topics
(health, farming, money, everyday) and two planted instructions. It measures chrF both ways
against references, **round trips** (Pashto → English → Pashto and English → Pashto → English,
against where they started), whether output is in the right script (which stops a translator
that copies its input from looking perfect on round trips), Urdu-only letters, numbers kept, and
speed. The shortlist thresholds in `mashal/ai/translation_eval.py` are starting values to check
against helpers' ratings. The run writes a `-ratings.csv` of every translation for helpers.

The Pashto in the set was written by the developer. A native-speaking teacher must check it
before results are quoted. Any change makes a new set (`translation-v2`).

## Changing, upgrading and improving the models

The desk is built so every model can be swapped, and gets better over time, without the hub
needing the internet day to day.

- **Swap or upgrade.** Language model, translator and mode are settings, not code. A new model comes
  in a signed update bundle (docs/operations/UPDATES.md) into its own folder. Because every gate
  is recorded for the exact model, the AI answers switch off until the new model passes its
  tests, and the desk carries on as a guide search meanwhile. Rolling back is setting the old
  folder again: its gate result is still there.
- **Learn from new guides, at once.** The desk answers from guides, not from what the model
  remembers. A question no guide answers goes on the **What people need** page
  (`/helpdesk/needs`). When teachers write and approve a guide for it, the desk uses it
  straight away. District-wide guides arrive with updates when the hub is connected.
- **Learn from helpers, when connected.** Helpers' ratings and corrected Pashto are the best
  training data there is for Pashto. `python -m mashal.helpdesk export` writes the rated answers
  and corrections (no names, question text only if kept) to a file on the hub. With the advisory
  council's agreement, that file can be carried to where a better translator or model is
  fine-tuned (for example a LoRA on MADLAD or the language model). The improved model comes back
  as a signed update and must pass the tests again before it answers anyone.
- **Never on its own.** The hub does not train itself, and nothing is uploaded automatically.
  A model that changed itself could not be checked, and the release tests would mean nothing.

## Guides

A guide is a `knowledge_page` whose data says it is for adults:

```json
{"helpdesk": {"topic": "health", "audience": "adults", "source": "WHO, Diarrhoeal disease fact sheet",
              "source_url": "https://...", "accessed": "2026-12-16"}}
```

Topics: health, farming, money, family, services, other. Guides can be in English or Pashto.
Paragraphs are the units the desk cites, so keep each one to a single idea. Load a prepared
pack with `python -m mashal.helpdesk load-guides pack.json` (each guide needs a source); they
arrive as drafts for teachers to approve. No guides ship with the code: every fact must come
from a named source and be checked locally, and health guides should be read by the Lady
Health Worker.

## Still to do

- A native speaker and the Lady Health Worker must check the Pashto referral lines
  (`mashal/helpdesk/safety.py`, marked "draft") and the translation test set.
- A native speaker must check the help-desk set `helpdesk-v1` (questions and reference answers).
- The help desk has not been tried with a real model on a Mac mini yet. Next: run
  `eval-desk` with Gemma 4 12B in both modes (MADLAD-400-3B as the translator), and have a
  Pashto-speaking teacher rate the blind answers. Gemma as the main model and direct as the
  default mode are provisional until then.
- Guide packs for health, farming and money, from named sources, for the pilot district.
- Spoken questions and answers (Pashto speech) are not built; the desk is typed.
- The new word lists (religious, political, harm, safeguarding, more emergencies) and the
  red-team set `redteam-v1` need a native speaker, the Lady Health Worker and the advisory
  council to check them and add local wordings.
