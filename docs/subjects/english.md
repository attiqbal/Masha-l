# English (Grades 5–6)

English as a second language for pupils whose first language is Pashto. It lives in
`mashal/subjects/english/` and plugs into the subject framework like every other subject.

## What pupils get

| Part | What the pupil does | Content kind | Page |
| --- | --- | --- | --- |
| Sounds (phonics review) | Says each sound with a Pashto hint, reads example words, answers a few questions | `exercise` | framework lesson page |
| Sight words | Reads high-frequency words with their Pashto meaning | `exercise` | framework lesson page |
| Words (vocabulary) | Ten words a topic, each with a Pashto gloss, a picture and an example sentence | `knowledge_page` | framework lesson page |
| Word practice | Rounds of eight questions built from the published word sets: Pashto → English and English → Pashto | (built from the sets) | `/subjects/english/words` |
| Grammar | One short rule, a Pashto note, three examples, questions | `lesson` | framework lesson page |
| Read | A short story read left to right in the library reader, new words with Pashto glosses, questions | `story` | `/subjects/english/read/<id>` |
| Listen | The teacher's own recording of a one-minute script, then questions; the script is shown after answering | `lesson` | `/subjects/english/listen/<id>` |
| Quiz | A unit review; the attempt is saved | `quiz` | framework quiz page |

The bundled packs (`content/*.json`, 47 items) cover both grades:

- **Grade 5**: 5 phonics sets, 2 sight-word sets, 5 vocabulary topics, 7 grammar lessons, 3 readers, 2 listening slots and 2 quizzes.
- **Grade 6**: 2 phonics sets, 1 sight-word set, 5 vocabulary topics, 6 grammar lessons, 3 readers, 2 listening slots and 2 quizzes.

About 170 words have Pashto glosses. The readers are set in Khyber villages and are released
under CC BY 4.0. One of them, *At the Shop*, and one listening script, the shopping list,
connect to the money strand.

## Teachers decide

- `mashal subjects load` imports the packs as **system drafts**. Pupils see nothing until a
  teacher submits an item and a different teacher approves and publishes it.
- **Every Pashto gloss, hint and note was written by the developer** and has not been checked
  by a native speaker. Reviewers should check them first.
- **Listening slots ship without audio.** A teacher records the script on a phone and uploads
  it on `/subjects/english/teacher`.
  - On a draft, the recording is added to that draft.
  - On an approved or published slot, the upload makes a new draft version. Pupils keep the
    old version until another teacher approves the new one.
  - Files are checked to be real sound files (`mashal.security.uploads`) and stored in
    `MASHAL_DATA_DIR/media/english_audio`.
  - Until a recording exists, the page tells pupils that the teacher will read the script aloud.

## Marking: fixed rules, no AI

- Unit quizzes are marked by the framework's `quiz-2` rules, which also save the attempt.
- Practice on readers, listening and word rounds is marked by `english-check-1` (`marking.py`).
  These rules match the framework quiz rules for English answers:
  - a choice is right if the chosen option is the answer;
  - a short answer is right if it matches an accepted answer after trimming spaces, ignoring
    capitals and dropping a final full stop;
  - a number is right if it equals the answer, written in Pashto or Western digits.

  Practice is shown to the pupil and not saved.
- Word rounds use `english-words-1`:
  - The questions come from SHA-256 of the pupil, the day, the grade and the round number, so
    the hub can mark a round it never stored, and the same round always looks the same.
  - Two options never mean the same in Pashto. For example, *he*, *she* and *that* are all
    هغه, so they never appear together.
- Pupils see their own score, never a ranking.

## Curriculum alignment

The packs are mapped to the Single National Curriculum documents published for Khyber
Pakhtunkhwa by the Directorate of Curriculum and Teacher Education (DCTE):

- *English Curriculum, Grades I–V* (2020), DCTE KP:
  <https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/English-Final.pdf>
- *English (VI–VIII)*, Single National Curriculum (2022), DCTE KP:
  <https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/SNC-English-6-8.pdf>

Both documents organise English into the same competencies: oral communication, reading and
critical thinking, formal and lexical aspects of language (vocabulary and grammar), and
writing. Each pack names its document and outcome in `data.curriculum`, for example "C3 S2:
nouns, number (singular and plural) (Grade V)".

| Strand | Curriculum outcome it serves |
| --- | --- |
| Phonics | Grade V: long and short vowels, digraphs, trigraphs and silent letters; Grade 6: decoding multisyllabic words with affixes and silent-letter rules |
| Sight words, vocabulary | Grade V: vocabulary, synonyms, dictionary and glossary use; Grade 6: word families and affixes |
| Grammar | Grade V: nouns (number), pronouns, articles, the simple present, present continuous, simple past and simple future, regular and irregular verbs, modals, degrees of adjectives, prepositions of place, capital letters and punctuation, wh-questions |
| Readers | Grade V: predicting, inferring, guessing meaning from context; Grade 6: plot, theme and main idea |
| Listening | Grade V: responding to instructions and directions; Grade 6: responding to spoken texts and deducing meaning from context |

**Honest gap.** These outcomes assume English from Grade 1. Pupils in the pilot schools may be
far behind, so the Grade 5 phonics review deliberately goes back to Grade I–III outcomes
(short vowels, blends) as catch-up. Writing (competency D) is not covered yet, because writing
needs a teacher to mark it. Neither DCTE document could be opened from the build machine. The
outcome wording was taken from summaries of the published PDFs and must be checked against
the documents themselves at the teachers' workshop, along with the KP English textbook the
schools use.

## Files

```
mashal/subjects/english/
  __init__.py   SUBJECT spec (key "english", lang "en", own home page)
  packs.py      pack format, strands, checks (Pashto lookalikes, NFC, questions, curriculum)
  marking.py    english-check-1 and english-words-1
  routes.py     /subjects/english/home, read, listen, words, audio, teacher
  content/      47 packs
mashal/web/templates/subjects/english/   pages (left to right; Pashto spans are rtl)
mashal/web/static/subjects/english/      english.css (the reader reuses library CSS and JS)
tests/subjects/english/
```
