# First steps (the starter pack)

For beginners and for Grade 5-6 pupils catching up: the cards a child needs before reading
stories. Pupils reach it from the 🌱 **لومړي ګامونه** tile; teachers manage it at
`/subjects/starter/teacher`.

## What is in it

| Deck | Cards | What a card shows |
| --- | --- | --- |
| Pashto alphabet and letter sounds | 44 | letter, its name, an example word (from the library letter chart), a teacher's recording of name and sound |
| English alphabet and phonics | 26 | `A a`, its sound, an example word with a picture and its Pashto meaning |
| Numbers 1 to 100 | 100 | Pashto digits (۴۷), the Pashto word, Western digits (47) |
| Colours | 11 | a colour swatch, the Pashto and English names |
| Shapes | 7 | the shape (drawn by the hub, no image files), the names |
| Days of the week | 7 | the Pashto name, other names in use, English |
| Months of the year | 12 | the Pashto name of the month, its number, English |

Each deck is one content item (kind `exercise`, subject `starter`, `data.starter` = deck type),
so it goes through the normal approval workflow: `mashal subjects load` adds the bundled decks
as drafts; a teacher checks one, another approves and publishes it. Editing a published deck
makes a new version; pupils keep the old one until the new one is published.

A deck's text is one card per line, columns split by `|` (the teacher page lists the columns for
each deck type). A line that does not fit is skipped and shown to teachers as a problem, never
guessed at. Fixed checks: Pashto cells may not contain Arabic or Urdu look-alike letters; a
number's Pashto digits must match it; colours are `#rrggbb`; shapes come from a fixed list.

## Pupil pages

- `/subjects/starter/home`: the published decks.
- `/subjects/starter/deck/<id>`: all the cards, with a speaker button on each recorded card.
  The Pashto alphabet links to the library letter chart, which shows each letter's joined shapes.
- `/subjects/starter/deck/<id>/practice`: rounds of ten items, built by the library practice
  engine (`picture` and `match`) plus `next` (what comes after this?), `first` (which letter does
  this word start with?) and `listen` (hear a card and pick it, only for recorded cards). Marked
  on the hub by fixed rules `starter-rules-v2` (exact match once Peshawar and Afghan spellings are folded). Answers are not stored: practice is
  a study aid and never a score for a child. Works without JavaScript.

## Audio slots

Tablets have no Pashto voice, so every sound is a teacher's recording, made at
`/subjects/starter/teacher/deck/<id>/audio` (in the browser over the hub's HTTPS address, or
uploaded from a phone). A recording belongs to the card (deck type and card key), so it survives
edits that do not change what the card says; if the wording changes, it stops playing until it
is recorded again. Files are checked to be real sound files and kept under
`data/media/starter_audio`. These are adults' recordings; no child is recorded.

## Still to check

- **All Pashto is developer-written** and every deck is marked `native_speaker_checked: false`:
  letter names and sound hints, number words (especially 21 to 99, where spoken forms vary),
  colour, shape, day and month names. Day names differ by area: the deck lists other names in
  use; teachers should put first the name pupils hear at home.
- Sound hints follow Peshawar and Yusufzai speech (ښ as kh, ږ as g) and note the southern
  sounds; schools should say which they teach.
- The months are the Gregorian names used in Pakistan's schools.
