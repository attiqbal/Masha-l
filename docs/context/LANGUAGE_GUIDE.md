# Dialect and language guide: Pashto in Khyber

For anyone writing, checking or building Pashto for Masha'l. Read it with
[the content style guide](../teachers/CONTENT_STYLE_GUIDE.md), section 4. Sources in
[SOURCES.md](SOURCES.md).

**Who wrote this.** A developer, from published linguistics and orthography sources, not a
native speaker. Every Pashto word in this file needs a native Khyber speaker's check. Where
this guide and a Khyber teacher disagree, the teacher wins and this file is corrected.

## 1. Where Khyber sits among Pashto dialects

Pashto dialects are usually split by how four letters are said: ښ ږ څ ځ. The two big
groups are a "soft" southern group (Kandahar) and a "hard" northern group (Peshawar,
Yusufzai) [C26].

| Letter | Kandahar (south) | Yusufzai (north) | Peshawar | **Afridi (Khyber)** | Shinwari / Upper Mohmand |
| --- | --- | --- | --- | --- | --- |
| ښ | [ʂ] "sh"-like | [x] "kh" | [x] "kh" | **[x] "kh"** | [x] |
| ږ | [ʐ] "zh"-like | [ɡ] "g" | [ɡ] | **[ɡ] "g"** | [ɡ] |
| څ | [t͡s] "ts" | [s] | [s] | **[t͡s] or [s]** | [t͡s] or [s] |
| ځ | [d͡z] "dz" | [z] | [z] | **[d͡z] or [z]** | [d͡z] or [z] |

Table from [C26]; the Afridi row agrees with [C27] (Hallberg 1992). So pupils in Khyber say
the language's name as *Pakhto*, not *Pashto*, and ږ as *g*.

### What makes Afridi Pashto distinctive

- **Vowels.** The long vowel *ā* is pronounced rounded, close to [ɒ] or [o] [C27]. A study of
  100 speakers found Afridi speakers use /o/ where Yusufzai speakers use /a/ in the middle and
  at the end of words, and do not make the Yusufzai long-vowel distinctions [C28]. Afridi is
  counted among the Karlani dialects, which shift vowels; the strongest shifts are further
  south in Waziristan and Bannu [C26].
- **Intelligibility.** Afridi shares about 80-90% of its vocabulary with other northern
  dialects and 75-80% with southern ones [C27]. Pupils will understand standard written Pashto,
  but some everyday words differ.
- **Inside the district.** Bara and Tirah are Afridi; Landi Kotal and Mula Gori include
  Shinwari, Mullagori and Shilmani families, whose speech is close to the Shinwari/Mohmand
  varieties across the border [C2][C26]. Do not assume one "Khyber Pashto".

### What this means for reading

Spelling is the same across dialects: everyone writes ښ, ږ, څ, ځ and the same vowels. What
differs is how a child **sounds out** a written word. A Khyber child reads ښ as *kh* and ږ as
*g*; that is correct reading, not an error.

**Rules for Masha'l:**

1. **The reading check never counts dialect pronunciation as an error.** A teacher marks a
   word wrong only if the pupil reads a different word or skips it. Reading ږ as *g*, ښ as
   *kh*, *ā* as *o*, or څ as *s* is correct in Khyber. This rule must be in the teacher's
   marking guide and in any future speech-model test (the "Reading assist" gate): a model
   trained mostly on Afghan or Kandahari speech will flag Khyber children unfairly.
2. **Recordings are made by local teachers**, so read-along audio sounds like the pupils'
   own speech.
3. **Letter teaching names the local sound.** The starter deck and letter cards should teach ښ
   with a Khyber key word whose sound is *kh* locally, and say in the teacher note that in
   Kandahar it sounds "sh".
4. **When a word differs** (not just its sound), the co-design group picks one word for the
   text and lists the other in the dialect word list ([DIALECT_WORDLIST.csv](DIALECT_WORDLIST.csv)).
   The practice rules can accept both spellings as correct answers.

## 2. Writing system: Peshawar or Kabul spelling?

There are two written standards. The **Peshawar** orthography comes from the Pashto Academy
in Peshawar; the **Afghan** one from the Academy of Sciences of Afghanistan. They were almost
the same until Afghan reforms in the 1970s and 80s; today the Afghan standard dominates online
and most writers mix the two [C30].

| Point | Peshawar (Pakistan) | Afghan | What Masha'l does today |
| --- | --- | --- | --- |
| Word-final *-ay* (masculine, e.g. "man") | **ے** (سړے) | ی (سړی) | Peshawar by default; `MASHAL_ORTHOGRAPHY=afghan` refuses ے |
| Word-final *-ə* | **ۀ** | ه | Not handled; treated as a different letter from ه |
| g | **ګ** | گ preferred | Requires ګ (matches Pakistan) |
| Joining compounds | parts kept separate (ZWNJ or final forms) | joined | Words split on spaces only |
| Full stop | often ۔ | . | Keeps ، . : attached |

Sources: [C29][C30].

**This is the most important language finding.** The hub's letter check was written to the
Afghan convention for the ye letters. If KP textbooks use the Peshawar spelling (ے and ۀ),
then a teacher who types exactly what the textbook prints will be refused, and pupils will
see one spelling in their book and another on the tablet. **Before any content is approved:**

1. At the co-design workshop, open the current KP Textbook Board Pashto book for Grades 5
   and 6 and record which forms it uses for the word-final *-ay*, *-ə* and *-i* endings.
2. Choose one house spelling for Masha'l, matching the textbook unless teachers decide
   otherwise.
3. If it is Peshawar spelling, the hub must allow ے and ۀ, and search and practice matching
   must treat ے/ی and ۀ/ه as the same letter (see [RECOMMENDATIONS.md](RECOMMENDATIONS.md), R1).

**Decision (16 Dec 2026): Peshawar spelling is the house spelling**, the KP schools'
standard, pending the textbook check in step 1. What the hub does now:

- `mashal/orthography.py`: setting `MASHAL_ORTHOGRAPHY`, `peshawar` (default) or `afghan`.
  A Peshawar hub accepts ے and ۀ; an Afghan hub refuses them in teacher-entered text.
- Matching folds both standards (ے and ي to ی, ۀ to ه, ZWNJ dropped) under new rule
  versions: `practice-rules-v3`, `starter-rules-v2`, `quiz-2`, `comp-2`. Help-desk search and
  safety word lists, and the science glossary search, fold the same way.
- The bundled stories, passages, subject packs and screen labels were re-spelled by
  `python -m mashal.respell` (rules and word lists in that file). Every change is a draft:
  a native speaker checks the [review list](PESHAWAR_SPELLING_REVIEW.md).
- The letter chart and the starter alphabet show ے (سړے, "man") in place of ي.
- If the workshop chooses Afghan spelling instead, set `MASHAL_ORTHOGRAPHY=afghan`; the
  bundled content would then need re-spelling back (not yet written).

## 3. Letters and Unicode traps

The hub already refuses Arabic and Urdu look-alikes (ك ى ہ ھ گ) [C29]. Further points:

- **ي versus ی inside a word.** Sources disagree on which to use in the middle of a word;
  dictionaries differ [C29]. Search and answer-matching should treat them as equal.
- **ئ and آ must be single code points** (U+0626, U+0622), not a letter plus a combining
  mark; NFC normalisation, which the hub already applies, fixes this [C29].
- **Zero-width non-joiner (U+200C)** appears in Peshawar-style compounds; strip it when
  comparing words [C29].
- **Digits.** Pashto text may use Eastern Arabic-Indic digits (۰۱۲۳۴۵۶۷۸۹, U+06F0 to
  U+06F9), Arabic-Indic (٠١٢٣, U+0660), or Western digits (0123). Check which the KP Pashto
  textbook and the banknotes use. Pick one per subject and accept all
  three in answers.

## 4. Keyboards and fonts

- Most teachers' phones have an Urdu keyboard, not a Pashto one; Gboard and several apps
  offer Pashto [C59]. Typing on an Urdu layout produces ے, ہ, ک-without-the-Pashto-ring and
  گ, which is why the hub checks letters. Put a one-page "set up a Pashto keyboard" sheet in
  the teacher pack, and let the hub's own forms offer an on-screen row of the Pashto-only
  letters (ټ ډ ړ ږ ښ ځ څ ګ ڼ ې ۍ ئ).
- The hub ships a subset of Noto Naskh Arabic. Checked on 16 December 2026: the subset
  (`mashal/web/static/fonts/NotoNaskhArabic-Regular.subset.woff2`) has every Pashto letter
  including ے, ۀ, ۍ, ې, ګ and ڼ, both digit sets, ۔ and the zero-width non-joiner, so
  Peshawar spelling would display correctly. Many Pakistani readers expect Nastaliq for
  Urdu, but school Pashto books are printed in Naskh, which is easier for early readers.

## 5. Register and words

- **Use school Pashto that sounds local.** Avoid Afghan administrative words where Khyber uses
  an Urdu loan in daily life (and vice versa). The co-design group decides; the word list
  records it.
- **Loanwords are normal.** Everyday speech in Khyber mixes Urdu and English words (school,
  class, mobile, rupee words). In early levels, use the word children actually say.
- **Day and month names vary** (Islamic, solar and English month names are all in use). The
  starter deck already notes this; show the local form first.
- **Numbers.** Teach Pashto number words and digits together; money stories should show the
  figures as printed on notes.

## 6. Speech and AI models

- Mozilla Common Voice Pashto (v24, December 2025) has about 976 validated hours from 6,654
  speakers, but contributions are concentrated in a few speakers, under 0.1% of speakers are
  over 60, and accent metadata is mostly missing [C56]. Its dialect mix is unknown, so a
  model trained on it cannot be assumed to handle Afridi speech.
- **Masha'l's gates should report results per dialect group.** When the speech or translation
  gates are run, record whether test speakers are Afridi, Shinwari or other, and require the
  gate to pass for Khyber speakers specifically, not just on average.
- Children's recordings stay out of training, as the design already says. If the community
  wants to help Pashto AI, adults can contribute to Common Voice themselves, with their own
  consent and accent labelled as Khyber.

## 7. Checklist for a Pashto text

- [ ] House spelling (Peshawar or Afghan) followed consistently
- [ ] No look-alike letters; NFC; no stray zero-width characters
- [ ] Words a Khyber Grade 5 child says at home, at Levels 1 to 3
- [ ] Any word that differs by area is in the dialect word list
- [ ] Recorded by a local teacher
- [ ] Checked by a native Khyber speaker who did not write it
