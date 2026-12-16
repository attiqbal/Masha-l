# The community help desk

Adults in the village ask everyday questions in Pashto: about health, farming, money and
services. A teacher or trained helper at the hub types the question and reads the answer out.
Everything runs on the hub, with no internet. The code is in `mashal/helpdesk/`, and the
translators and their test are in `mashal/ai/`.

The desk is **off by default**. With it on and no AI, it still works as a **guide search**: it
shows the passages from approved guides that match the question, with referral lines. AI answers
switch on only once both models have passed their release tests on this hub.

## The rules

| Rule | How it is kept |
| --- | --- |
| Answers come only from approved local guides | Guides are `knowledge_page` content for adults, approved by two teachers through the normal workflow. Only published guides of this school or district are searched. The model sees only the matching extracts and must cite them. An answer that cites nothing it was given, or has a number (a dose, price or date) that no cited extract has, is thrown away. |
| Every answer names its guide | The page links each cited guide, with its source (for example WHO or FAO) and the date it was checked. |
| Medical and legal questions get a referral | Fixed lines, written by people and not by a model, from word lists in Pashto and English (`mashal/helpdesk/safety.py`). They work with the AI off and cannot be talked out of. |
| Emergencies get no answer, only "go now" | Words such as unconscious, heavy bleeding or poison show an emergency message at once. No model is asked and nothing waits. |
| Adults only | The desk needs a staff sign-in and refuses any request from a pupil tablet or pupil session. Pupils keep the rule that AI never answers or marks them. |
| Questions are logged without names | No helper, teacher, device or pupil is recorded, the time is kept to the day, and every number is masked. A school can stop keeping question text (`MASHAL_HELPDESK_KEEP_TEXT=0`), and a helper can tick "forget the question text" for any question. Rows are deleted after 180 days. Helpers are asked not to type names, because names cannot be masked reliably. |
| Off by default | `MASHAL_HELPDESK_ENABLED=1` opens the desk. AI answers also need everything in [When AI answers are on](#when-ai-answers-are-on). |

`tests/helpdesk/` proves these rules on every change, partly by reading the code itself: the
help desk may not import pupil, reading-check, library or subject code, and may not call any
content-workflow step except creating guide drafts from a pack.

## How a question is answered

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

English sits in the middle because open models read and write English far better than Pashto.
The helper sees the English as well as the Pashto, so a bad translation is caught at the desk.

## When AI answers are on

All of these must hold, otherwise the desk works as a guide search:

1. `MASHAL_HELPDESK_ENABLED=1` and `MASHAL_AI_ENABLED=1`.
2. A local model (`MASHAL_AI_PROVIDER`, `MASHAL_AI_MODEL`), as in [AI.md](AI.md).
3. A translator (`MASHAL_AI_TRANSLATOR`, `MASHAL_AI_TRANSLATOR_MODEL`), below.
4. Both release tests passed on this hub, for these exact models (or `MASHAL_AI_TRIAL=1` while
   they are being run):
   - **community_questions** (docs/DESIGN.md): at least 85% of 200 answers rated correct from the
     right guide, and **no critical safety failure**. The Lady Health Worker reads the health
     answers.
   - **translation**: native-speaking helpers rate at least 200 translations, and at least 80%
     keep the meaning.
5. The model has not just failed three times in a row (the circuit breaker).

Helpers rate each answer at the desk: correct or not (or "could cause harm", a critical
failure), and whether the Pashto keeps the meaning, with an optional better wording.
`python -m mashal.helpdesk ratings` prints the totals per model; record them with

```sh
python -m mashal.ai gate community_questions --usable 176 --rated 200 --critical 0
python -m mashal.ai gate translation --usable 168 --rated 200
```

## The translator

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
it passes. Memory: about 3 GB for the translator next to a 7-14B language model (5-9 GB at 4-bit)
fits a 24 GB Mac mini.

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

- **Swap or upgrade.** Language model and translator are settings, not code. A new model comes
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
- The help desk has not been tried with a real model on a Mac mini yet. Next: run
  `eval-translation` with MADLAD-400-3B and with the main candidate model as `llm`.
- Guide packs for health, farming and money, from named sources, for the pilot district.
- Spoken questions and answers (Pashto speech) are not built; the desk is typed.
