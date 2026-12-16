# Recommendations: what the Khyber context changes in Masha'l

Each recommendation points to the evidence in the other files of `docs/context/`. "Applied"
means done on branch `context/khyber-region`; everything else is listed for a decision or a
later build, roughly in priority order.

## Applied on this branch (documents only, no code)

| # | Change | Where |
| --- | --- | --- |
| A1 | Region profile, dialect and language guide, cultural design guide, stakeholders map, glossary, sources | `docs/context/` |
| A2 | Teachers told that Khyber pronunciation (ښ as *kh*, ږ as *g*, rounded *ā*) is correct reading in the reading check | `docs/teachers/QUICK_START.md`, step 4 |
| A3 | Style guide: Peshawar-or-Afghan spelling recorded as an open decision (since decided: Peshawar, see R1); dialect rule; links to dated prices; Rs10/Rs20 as coins | `docs/teachers/CONTENT_STYLE_GUIDE.md` sections 2-4 |
| A4 | Style guide example name changed from Malalai to Gulalai (avoid a name tied to a famous, divisive figure) | same |
| A5 | School year corrected: KP summer-zone government schools start 1 September, so the pilot cohort stays in one grade; confirm each school's zone | `docs/teachers/SCOPE_AND_SEQUENCE.md` section 3, `docs/PLAN.md` |
| A6 | Workshop session now checks the textbook's spelling and fills a dialect word list per tehsil | `docs/teachers/CODESIGN_WORKSHOP.md`, `docs/context/DIALECT_WORDLIST.csv` |

## To build or decide

### R1. House spelling setting (high, before any content is approved)

**Done 16 Dec 2026** (Peshawar by default; see LANGUAGE_GUIDE §2). Left: check the KP
textbook at the workshop and have a native speaker go through
[PESHAWAR_SPELLING_REVIEW.md](PESHAWAR_SPELLING_REVIEW.md).

The hub refuses ے as an "Urdu look-alike", but ے is the Pakistani (Peshawar) spelling of the
masculine ending *-ay*, and ۀ is the Peshawar ending *-ə* [LANGUAGE_GUIDE §2]. If KP textbooks
use them, teachers will be refused for typing what the textbook prints.

- Add a hub setting `orthography = "afghan" | "peshawar"`, chosen once per deployment after
  the workshop. With `peshawar`, allow ے and ۀ in `mashal/library/content.py` and the subject
  pack checks.
- Whatever the setting, make search and practice matching fold ے→ی, ۀ→ه, ي↔ی (inside words)
  and drop U+200C, so a pupil's answer is never marked wrong for a spelling convention. This
  changes marking, so it needs new rule versions (`practice-rules-v3`, `starter-rules-v2`,
  `quiz-2`), not a silent edit.
- Font already supports both (checked) [LANGUAGE_GUIDE §4].

### R2. Dialect awareness in the reading check and AI gates (high)

- Put the dialect rule (A2) on the reading-check screen itself, as a one-line reminder under
  the passage, in Pashto.
- In `mashal/ai` eval harness, record each test speaker's area (Bara/Tirah, Landi Kotal/Mula
  Gori, Jamrud, other) and require the reading-assist and translation gates to pass for
  Khyber speakers, not just overall. A model trained on Afghan or Common Voice speech may flag
  Khyber children's correct reading [LANGUAGE_GUIDE §6].
- Speech-model false-error rate should be reported separately for ښ, ږ, څ, ځ words.

### R3. A school dialect profile (medium)

A per-school setting (`dialect_area`) that: picks which teacher recordings to prefer when
several exist; shows the local column of the dialect word list to teachers; and is stored with
reading results so district reports can compare like with like. No pupil-level dialect label.

### R4. Fix out-of-date prices in money content (medium; needs a native speaker for the Pashto)

Roti cost Rs30 in Peshawar in October 2026 [C45].

| File | Now | Suggest |
| --- | --- | --- |
| `mashal/library/content/stories/ahmad-at-the-market.json` | Bread Rs20, milk Rs50, from Rs100 | Two rotis Rs60, an egg or small item; keep change sum right; date the prices |
| `mashal/subjects/english/content/g5-reader-at-the-shop.json` | Bread Rs10, egg Rs8, from Rs20 | Roti Rs30, from Rs50 (change Rs20), or state "prices in the story are made up" |
| `mashal/library/content/stories/savings-box.json` | "ten rupees a day" | Fine, but draw a Rs10 **coin** [C44] |
| All money stories | No price year in review note | Add "prices from Peshawar, October 2026" |

### R5. Khyber money stories (medium; new content for teachers to write)

Add, through the normal draft and review flow:
1. **When work stops**: the border is closed, Father's trucking stops, the family uses savings
   and cuts spending (topic `planning`) [C37][C38].
2. **Money by phone**: an uncle in the Gulf sends money; Grandmother collects it at the shop
   with her code; nobody else is told the code (extends `the-secret-number`, topic
   `keeping-safe`) [C42][C43].
3. **The full amount**: a stipend should arrive in full; the family counts it in front of the
   agent and asks for a receipt (topic `records`) [C43].
4. **Orchard income**: lemons or guavas twice a year; save from the good season for the lean
   one (topic `earning`) [C40].
The existing `g6-l4-savings-group` (committee) already fits Khyber well.

### R6. Pupils who leave and return (medium)

Displacement and closures will take pupils away for months [REGION_PROFILE §2]. Class lists
should mark a pupil "away" (not deleted), keep their history, and reports should state how many
pupils were away at each round. The evaluation plan needs a written rule for attrition.

### R7. Girls'-school-first pilot and women-led delivery (decision for Atif)

Grades 5-6 are where girls leave school in Khyber; government secondary enrolment is about 30%
girls [C4]. Recommend at least half of pilot hubs in girls' schools, a woman trainer, and women
recording women's audio [CULTURAL_DESIGN_GUIDE §4]. This also strengthens the fellowship case.

### R8. One-teacher, temporary-teacher mode (medium)

Many girls' schools have one or two permanent teachers and temporary PTC hires [C5]. The
two-teacher approval rule needs a documented path for such schools (it has one: the head
teacher; check that a PTC teacher can be given a PIN and removed at session end without losing
their approvals' history).

### R9. Device custody you can see (medium)

After 13,221 KP teacher tablets went missing [C12], add per-session tablet sign-out and a
"devices not seen for 7 days" warning on the operator page, and say this plainly in the
proposal.

### R10. Hub placement and backups for floods and closures (low effort)

Hardware guide: hub off the floor, in a lockable cupboard, on a UPS; monthly backup copy kept
outside the building (with the head teacher or the DEO office), encrypted as already designed
[REGION_PROFILE §6].

### R11. Typing Pashto (low effort)

- One-page teacher sheet: set up a Pashto keyboard (Gboard has Pashto) [C59].
- On teacher forms, an on-screen row of Pashto-only letters (ټ ډ ړ ږ ښ ځ څ ګ ڼ ې ۍ ئ).
- When the hub refuses a look-alike, offer a one-tap "replace with the Pashto letter" fix.

### R12. Sensitive-content lint for drafts (low effort)

Warn (not block) a reviewer when a draft contains words from a short list (weapons, drones,
army, police, party names, sects, drugs, interest) [CULTURAL_DESIGN_GUIDE §3]. A teacher
decides; the warning only makes sure someone looked.

### R13. Health content partners (decision)

Ask the district LHW coordinator to review health lessons and the help desk's referral lines;
avoid running vaccine content in a way that competes with or contradicts the polio programme
[C47][C48].

### R14. Present Masha'l as the offline piece of KP's digital push (proposal wording)

KP's government launched virtual classes in Khyber and a digital roadmap in 2026 [C13][C14].
Describe Masha'l as the offline, Pashto, teacher-controlled complement that works when the
signal and power do not, and offer its CC BY content to the province.

### R15. Calendar zone per school (decision at school selection)

Ask the SDEO which zone each candidate school uses; prefer summer-zone schools for year one so
the baseline-to-endline cohort stays in one grade [REGION_PROFILE §3].
