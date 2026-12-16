# Pupil library (`mashal/library`)

The pupil side of the hub: a right-to-left Pashto library with teacher-recorded audio and
read-along highlighting, a letter chart, and letter and word practice. Plain pages, a little
vanilla JavaScript, no build step. Made for cheap tablets on the school's own Wi-Fi.

## Pages

| Path | Who | What |
| --- | --- | --- |
| `/library/` | pupil | Shelf: published stories and money stories, the pupil's grade first |
| `/library/read/<version>` | pupil | Reader: tap a word to hear it from there; text size buttons; questions |
| `/library/letters` | pupil | Letter chart: tap a letter to see its four shapes and an example word |
| `/library/money` | pupil | Money path: eight steps of everyday money, each with its money stories, next step marked |
| `/library/practice` | pupil | Practice: pick the word for a picture, the first letter, build a word |
| `/library/timing/<version>` | teacher | Tap along with a recording to make the read-along word timings |
| `/library/teacher/money` | teacher | Money path: put published money stories on steps; class pages count girls and boys per step |
| `/library/teacher/voices` | teacher | Talking buttons: record (HTTPS) or upload each screen label |
| `/library/teacher/practice` | teacher | Practice word and letter sets: what pupils get, skipped lines, start a new set |
| `/library/teacher/language` | teacher | Pashto checks: a native speaker clears or flags each piece of text |
| `/library/teacher/classes/<id>` | teacher | Class use: per pupil counts, equal access for girls and boys, hard words |
| `/library/teacher/pupils/<id>` | teacher | One pupil: reading, listening, practice by kind, items still being learned |
| `/library/teacher/elders` | teacher | Elders' stories: add (upload, or record over HTTPS), share, record publication agreement, withdraw |
| `/library/elders/<id>` | pupil | Listen to an elder's story a teacher shared with the school |

Pupils sign in by picking their name on a device a teacher opened for the class
(`mashal.core.auth`). Only versions teachers have **published** are shown
(`mashal.core.content.published`), for the pupil's own school or district-wide.

## Rules it keeps

- Practice is marked by a fixed rule (exact match once Peshawar and Afghan spellings are folded, `practice-rules-v3`), never by AI, and it
  is a study aid: it is not a reading score and never ranks a child.
- Review times follow a fixed five-box schedule (`leitner-v1`). Both versions are stored with
  every answer and state, so any result can be explained later.
- Reading time (open, listen, finish) and practice time are logged per pupil, so device time
  can be compared for girls and boys. Teachers see counts per pupil, listed by name and never
  ranked; "learned" means an item reached box 4.
- Nothing leaves the hub. Children's voices are never recorded here.

## Reading comfort (accessibility)

For children who struggle to read the screen (`mashal/library/comfort.py`):

- **Text size**: normal, large (125%) or larger (150%), for the whole page, not just the
  story. Every size in the library styles is in rem so everything grows together.
- **High contrast**: black on white, thick borders, underlined links (7:1 or better). The
  normal colours meet WCAG AA (4.5:1); a test checks both.
- **Talking buttons**: a speaker next to each screen label plays a teacher's recording of
  it, and practice reads every question aloud (and "well done"). Cheap tablets have no Pashto
  text-to-speech, so teachers record the labels at `/library/teacher/voices` (in the browser
  over HTTPS, or by uploading a file). A recording is tied to the label's text; if the label
  changes it stops playing until re-recorded. Labels with no recording get no speaker.
- Nav links carry pictures (📚 🪙 ✏️ 🔤) as well as words; focus is always visible.

The pupil sets these from the "Aa" button on every page; a teacher can set them on the
pupil's page. They are kept on the hub (`library_pupil_prefs`) so they follow the child to
any tablet; a change made with no Wi-Fi shows at once and is sent with the next page.

## Money path (financial inclusion)

`content/money_track.json` (`money-track-v1`) sets eight steps: needs and wants, prices and
change, saving, earning, planning, keeping records, borrowing (an interest-free loan between
neighbours, written down) and keeping money safe (never share a secret number). Each step is
taught by the published money stories on it: a sample story's `data.money_topic`, or a
teacher's choice at `/library/teacher/money` (stored per school in `library_money_topic`, so
it needs no new story version). Pupils see the steps that have a story, with the next one
marked; a step is done once they finish one of its stories. Nothing is locked or scored. The
stories feature girls earning, keeping the shop book and protecting the family's money.

## Offline

The hub is on the school Wi-Fi, but the Wi-Fi drops. So:

- Practice answers and reading events go into an **outbox** in the tablet's localStorage, each
  with its own key, and are sent in batches to `/library/api/sync`. A resend is stored once.
  Entries leave the outbox only when the hub has answered for them. A closed device keeps its
  outbox until a teacher opens it again; entries from earlier pupils on the same device are
  accepted if they are in that class.
- The practice deck is kept on the tablet for 7 days, so practice carries on with no Wi-Fi.
- Static files, the font and recordings are cached with long lifetimes and versioned URLs.
- A **service worker** (`/library/sw.js`, scope `/library/`) adds full offline reading, but
  browsers only allow it on HTTPS (or localhost). Open the hub at `https://<hub>.local:8443/`
  (the hub's optional local HTTPS) to get it; over plain HTTP everything above still works,
  without the service worker. With it:
  - Static files, the font and story recordings are kept (cache-first; recordings answer
    range requests from the cache, so seeking works offline).
  - The signed-in pupil's shelf, practice, letters and story pages are kept per pupil
    (network-first, cache when the Wi-Fi drops). The hub marks these pages with
    `X-Mashal-Pupil` and `Cache-Control: private, no-cache`. Opening the shelf while online
    fetches every story and its recording, so a pupil can read anything on the shelf offline.
  - When another pupil signs in, the previous pupil's pages are deleted. Signing out deletes
    them before the form is sent, and a pupil page that the hub sends back to sign-in deletes
    them too (for sign-outs made outside the library).
  - Never kept: the practice deck and sync API (the deck has its own 7-day copy), teacher
    pages, and elders' recordings, which belong to the village and are served `no-store`.

## Content

- `content/stories/*.json`: eleven **sample stories** (three stories, eight money stories, one
  for each step of the money path), CC BY 4.0. They are not shown directly. `python -m mashal.library.samples` imports them as
  district-wide drafts; teachers then review and publish them through the core workflow like
  anything else.
- `content/passages/*.json`: ten **levelled reading-check passages** (kind `passage`, Levels 1
  to 5 for each of Grades 5 and 6, CC BY 4.0), imported by the same command as drafts. They are
  never on the shelf; teachers use them in the reading check once published, and they appear
  under "Reading-check passages" in the Pashto checks. Levels and word counts are in
  [docs/teachers/SCOPE_AND_SEQUENCE.md](../../docs/teachers/SCOPE_AND_SEQUENCE.md); writing
  rules in [CONTENT_STYLE_GUIDE.md](../../docs/teachers/CONTENT_STYLE_GUIDE.md).
- `content/audio/`: teacher recordings. A story's `data.audio` names the file and gives one
  start time per word (make them with `/library/timing/<version>`). If the text is edited and
  the timings no longer fit, the recording is left out rather than highlighting wrong words.
- `content/letters.json`, `content/words.json`: the letter chart and the 66 practice words,
  grouped into six themed sets. They are not used directly either: the same command imports
  them as **practice sets** (content kind `exercise`, `data.practice` = `words` or `letters`),
  which teachers check and publish like stories (`mashal/library/exercises.py`). Pupils
  practise only with published sets, and the letter chart shows the published letters. A set's
  text is one entry per line, `Pashto word | English | picture` or `letter | example | English`,
  so teachers edit it on the ordinary content page; a line that doesn't fit is skipped and shown
  on `/library/teacher/practice`. A word's id comes from its English name, so a pupil's practice
  history survives edits.
- Font: Noto Naskh Arabic (SIL OFL), cut down to Arabic-script and Pashto letters, in
  `mashal/web/static/fonts/` (47 KB per weight) and linked from `base.html` for every page.

Content checks refuse look-alike letters pasted from Arabic or Urdu keyboards (Arabic kaf,
Persian gaf, Urdu heh) and text that is not NFC-normalised.

## Practice

Six kinds of item: picture to word, word to picture, first letter, missing letter (shown as a
joining stroke so the word stays joined), build the word, and letter shape (a joined shape to
the letter on its own). Wrong choices are mostly look-alike letters. The ye letters (ی ي ې ۍ
ئ) look the same except at the end of a word, so they are never offered against each other
where they would look alike, and their shape items use the end shape.

## Elders' stories

Spoken stories that pupils or teachers record from elders. They belong to the village.

- Nothing is saved without the speaker's consent: a paper form, or spoken consent in front of
  a named witness. If a pupil made the recording, their guardian's `elder_story_recording`
  consent must be on record.
- Recordings live in `MASHAL_DATA_DIR/media/elder_stories/` (so hub backups include them).
  Teachers at the school can hear them; pupils only once a teacher shares a story with the
  school. Audio is sent with `no-store` and there is no download or export route. They are
  never used to train a model.
- "Publication agreed" needs the speaker's agreement and the date the village advisory
  council agreed. It only records the agreement.
- Withdrawal deletes the recording and the speaker's details at once and writes the deletion
  to the ops deletion ledger, so restoring an older backup deletes them again. The history
  stays as proof the request was carried out.
- Teachers can record in the browser only when the hub is opened over HTTPS (browsers block
  the microphone otherwise); over HTTP they upload a file recorded on a phone.

## Pashto checks

Every story version, practice word, letter example and screen label starts "not yet checked".
At `/library/teacher/language` a teacher who is a native speaker reads each one and marks it
"reads correctly" or "needs a fix" with a suggested correction. A check is tied to the exact
text (a hash), so editing the text makes it unchecked again. Nobody checks their own text.

- A story that needs a fix is hidden from pupils until a corrected version is published (core
  content workflow) and checked.
- A practice word or letter that needs a fix leaves practice until a teacher edits its set
  (a new version, approved and published) or a checker marks it ok.
- Suggested fixes to words, letters and labels download as JSON (labels are fixed by the
  developers).

## Needs a native Pashto speaker

Everything in Pashto here was written by the developer and is **unchecked**:

- the eleven sample stories and their questions (spelling, grammar, grade level), including
  the use of ي versus ی in verb endings and names;
- the eight money path step titles in `content/money_track.json`;
- the ten levelled passages in `content/passages/` and their questions;
- the example word for each letter in `letters.json` (some, such as ذره, ظرف and راشئ, are
  weak choices for children), and the use of ی versus ي;
- the 66 practice words, the picture chosen for each, and the six set titles;
- every screen label in `strings.py`.

Each sample is marked `native_speaker_checked: false` and shows "sample · not yet checked"
until a reviewer sets it.

## Not done yet

- Practice words and the letter chart are bundled files, not content items, so they skip
  teacher approval. They should move into the content workflow as `exercise` items.
