# Content style guide: stories, money stories and reading passages

For teachers and contributors who write, adapt or review Pashto reading content for Masha'l.
It covers how to write at each level, how to keep Pashto text clean for the hub, how to credit
work under CC BY 4.0, and how elders' recordings are credited. It is a draft for the teacher
co-design workshop; teachers will change it.

## 1. Three kinds of text

| Kind (in the hub) | What it is for | Where pupils see it |
| --- | --- | --- |
| `story` | Reading for pleasure and practice, with a recording and questions | Library shelf |
| `money_story` | A story that teaches one money idea (counting, change, saving, planning) | Library shelf |
| `passage` | A reading-check text for one level, read aloud to the teacher for one minute | Never on the shelf; only in a reading check |

Keep check passages away from practice. A passage pupils have already read is no longer a
fair check.

## 2. Writing at each level

Levels are described in the [scope and sequence](SCOPE_AND_SEQUENCE.md).

| Level | Words in the text | Sentences | Words to use |
| --- | ---: | --- | --- |
| 1 | 25 to 30 | 3 to 6 words (about 4 on average); one idea each; repeat words | Very common words a 7-year-old knows when spoken |
| 2 | 40 to 50 | about 6 to 9 words on average; simple joins with او (and) | Common words; one or two new words |
| 3 | 60 to 70 | about 8 to 10 words on average; چې, خو, کله چې allowed | A few new words, explained by the story |
| 4 | 85 to 100 | about 16 words on average; short dialogue | New words a Grade 4 to 5 textbook uses |
| 5 | 110 to 130 | about 20 or more on average; dialogue; information sentences | Grade 5 to 6 textbook words, numbers in text |

For reading-check passages, the hub's fixed difficulty rules (`level-1`) also suggest a level
from word length, sentence length, long words and the rarer letters (ث ح ذ ص ض ط ظ ع غ ق ژ).
Aim for the passage to land on the level you wrote it for; if it does not, shorten or join
sentences rather than change the story. Note that a colon or comma does not end a sentence
for these rules.

Every text:

- is about life the pupils know: the village, school, home, fields, animals, weather, the
  market, the family, the seasons;
- has girls and boys, women and men, in active roles, about equally often across the set;
- uses local names (Gul, Zarmina, Ahmad, Gulalai...; more in the
  [cultural design guide](../context/CULTURAL_DESIGN_GUIDE.md#5-names-for-stories)), never a real
  pupil's name;
- has no brand names, no politics, no sectarian content, no violence and nothing that would
  shame a child or a family;
- treats religion with respect but is not religious teaching (the mosque can be part of the
  village; prayers and rulings are not the text's subject);
- is written new, or adapted from something we are allowed to adapt (section 5).

**Questions.** Two questions at Levels 1 to 3, three at Levels 4 to 5: one "who, what,
where" question answered in the text, one "why" or "what do you think" question, and in a
money story one sum. Write each question in Pashto, with an English line for non-Pashto
reviewers. In a reading-check passage, mark each question `"type": "open"` (the teacher
judges the spoken answer) or, for a sum, `"type": "short"` with the accepted answers, in
figures and in words: `"answers": ["300", "درې سوه"]`.

## 3. Money stories

- One money idea per story. The ladder is: notes and coins, counting, buying and adding,
  change, saving a little often, saving towards a goal, needs and wants, saving together,
  earning and keeping some back.
- **Every sum must be right.** Work it out on paper and have the reviewer check it. Put the
  answer in the story or make it a question.
- Use realistic prices and say the year the prices are from in the review note; prices age.
  October 2026 Peshawar prices and Khyber-specific money ideas (committees, border closures,
  phone remittances) are in the
  [cultural design guide](../context/CULTURAL_DESIGN_GUIDE.md#6-money-examples-that-fit-khyber-prices-from-october-2026-peshawar-c45).
  Rs10 and Rs20 notes are being replaced by coins; draw them as coins.
- Show good choices without preaching, and show adults handling money with care.
- No gambling, lotteries or prize schemes. No interest or loans in year one (ask the village
  advisory council before adding them).

## 4. Clean Pashto in the hub

The hub refuses text that would break search and practice (`mashal/library/content.py`):

- **Use Pashto letters, not look-alikes from Arabic or Urdu keyboards**: ک not ك, ګ not
  گ, ه not ہ or ھ, ی not ى, ۀ not ۂ. Use a Pashto keyboard layout.
- **Text must be NFC-normalised.** Most Pashto keyboards produce this already; if the hub
  refuses your text, retype the word it names.
- **The ye letters (Peshawar spelling)**: ی inside words and for the ending *-i* (کوی, د
  کلی, ښوونځی), ے for the masculine ending *-ay* (سړے, کلے, ځاے, دے), ې (feminine and
  plural endings), ۍ (feminine ending), ئ (verb endings such as کېږئ). Do not use ي.
  Choose carefully; they look the same in the middle of a word but not at the end.
- **The ending -ə is ۀ** (زۀ, زړۀ, اوبۀ, پۀ, لۀ, کۀ, نۀ "not"); an ending said *-a* stays ه
  (هغه, ونه, سره, نه "from" in لۀ ... نه, ته "to").
- One space between words; the reader splits words on spaces. Keep punctuation (، . :)
  attached to the word before it.
- One paragraph per line.
- Spelling follows the standard written Pashto taught in Khyber Pakhtunkhwa textbooks.
  When the spoken Khyber form differs, the co-design group decides which to use and writes
  the decision here.
- **House spelling: Peshawar** (decided 16 Dec 2026, to confirm against the KP Grade 5-6
  Pashto textbook at the workshop). Pakistan's Peshawar standard (Pashto Academy) writes the
  masculine ending *-ay* with ے (سړے) and the ending *-ə* with ۀ; the Afghan standard writes
  ی and ه. The hub's `MASHAL_ORTHOGRAPHY` setting is `peshawar` by default; an `afghan` hub
  refuses ے and ۀ. Pupils' answers are never marked wrong for using the other standard. The
  bundled content was converted by `python -m mashal.respell` and every change is a draft for
  a native speaker ([review list](../context/PESHAWAR_SPELLING_REVIEW.md)). Details in the
  [dialect and language guide](../context/LANGUAGE_GUIDE.md#2-writing-system-peshawar-or-kabul-spelling).
- **Dialect.** Spelling is the same in every dialect; only the sound differs (a Khyber child
  reads ښ as *kh* and ږ as *g*). When a *word* differs, record both in
  [the dialect word list](../context/DIALECT_WORDLIST.csv) and use the one the group chose.

## 5. Licences and credit (CC BY 4.0)

All Masha'l reading content is published under the
[Creative Commons Attribution 4.0 licence](https://creativecommons.org/licenses/by/4.0/)
(CC BY 4.0): anyone may copy, share and adapt it if they credit it. Final licences will be
agreed with the funder ([README](../../README.md)).

**When you write something new** you agree that it is published under CC BY 4.0. The credit
is the author's name as they choose (or "Masha'l contributors"), the school if they wish, and
the year. Pupils' names are never used as authors.

**When you adapt or reuse someone else's work**, only use:

- work already under CC BY or CC BY-SA *with care* (CC BY-SA content forces our adaptation to
  be CC BY-SA too, so mark it clearly), or public-domain work, such as old folk tales and
  fables told everywhere;
- never textbook text or pictures, unless the Khyber Pakhtunkhwa Textbook Board has given
  written permission (textbook reuse terms are still to decide, [PLAN.md](../PLAN.md)), and
  never text copied from websites, newspapers or other books.

Credit follows the Creative Commons "TASL" practice
([best practices for attribution](https://wiki.creativecommons.org/wiki/Best_practices_for_attribution)):
**T**itle, **A**uthor, **S**ource (a link or where it came from), **L**icence, and say if you
changed it. In a story's file:

```json
"author": "Masha'l contributors",
"licence": "CC-BY-4.0",
"credit": "Adapted from \"The Fox and the Crow\" (traditional fable, public domain). Pashto text by Masha'l contributors, CC BY 4.0."
```

On a printed page or in a Kolibri export, the same line appears at the foot of the story.
Recordings of a story are credited separately: "Read by a teacher at <school>", or the
teacher's name if they wish.

## 6. Elders' recordings

Elders' stories are different. **They belong to the village, not to Masha'l, and they are
not CC BY.** The hub enforces the rules below (`mashal/library/elders.py`).

1. **Consent first.** Nothing is kept without the speaker's consent: a paper form, or spoken
   consent in front of a named witness. If a pupil makes the recording, their guardian must
   have agreed to elder-story recording.
2. **The speaker chooses their credit.** Record the speaker's name only if they give it, and
   show it only if they ask to be named (the "show the speaker's name" box). Otherwise the
   credit is the village alone. Offer three choices and write down which one they chose:
   - their name and village: "Told by Haji Gul Khan, of <village>, 2028";
   - village only: "Told by an elder of <village>, 2028";
   - no credit at all.
3. **Who recorded it.** A teacher may be named if they wish. A pupil who recorded it is never
   named in public; inside the school the teacher can thank them by name.
4. **Inside the school** the story can be shared with pupils once a teacher shares it.
5. **Outside the school** (printed books, an open release, MozFest) only after the hub shows
   "publication agreed": the speaker has agreed, and the village advisory council has agreed on
   a recorded date. The licence for that publication is decided with the speaker and the
   council at that point; it may be CC BY, or something narrower. Credit as the speaker chose.
6. **Never** used to train or test an AI model, and never sold.
7. **Withdrawal at any time.** If the speaker or their family asks, a teacher presses
   "Withdraw": the recording and the speaker's details are deleted at once, also from older
   backups when they are restored. Tell the family it is done.
8. **Written versions.** A Pashto transcript or a story retold from an elder's recording counts
   as the elder's story: the same consent and credit rules apply to it.

## 7. From writing to pupils

1. Write the text (in the hub under **Review and approve content**, or as a JSON file like
   those in `mashal/library/content/stories/` and `passages/`). Fill in the review note: what
   you are unsure of, prices and their year, sources.
2. A **native Pashto-speaking teacher** who did not write it checks the language at
   **Pashto checks** (`/library/teacher/language`): "reads correctly" or "needs a fix" with a
   correction. Nobody checks their own text.
3. Another teacher approves it (two teachers for anything AI drafted), and it is published.
4. Anything marked "sample · not yet checked" or `native_speaker_checked: false` has not had
   step 2. All bundled samples and the ten levelled passages are in that state today.

## Review checklist

- [ ] Right length and sentence length for the level
- [ ] Spelling, grammar and the ye letters checked by a native speaker
- [ ] Familiar setting; girls and boys both active; no real pupil's name
- [ ] No brands, politics, sectarian content, violence or shaming
- [ ] Money sums worked out and correct; prices dated
- [ ] Questions: one literal, one "why", one sum (money stories)
- [ ] Licence and credit line present; any source is allowed to be adapted
- [ ] Elders' material: consent on record, credit as the speaker chose, not marked CC BY
