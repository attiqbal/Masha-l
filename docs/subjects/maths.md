# Maths (Grades 5 and 6)

Short Pashto lessons, practice with numbers made by code, a check-up quiz per grade, and
progress per pupil. Everything pupils read is content that teachers approve. Code marks
every answer by fixed rules; no AI marks, ranks or labels a child.

Package: `mashal/subjects/maths/`. Pages: `/subjects/maths/home` (pupils) and
`/subjects/maths/teacher` (teachers).

## What is in it

| Part | What it is |
| --- | --- |
| 50 skills | 32 for Grade 5 and 18 for Grade 6, in nine strands: number and place value, the four operations, fractions, decimals and percentages, measurement, geometry, data, ratio and algebra, money (`curriculum.py`) |
| 16 lessons | One or two per strand and grade, in Pashto, with an English version for teachers in `data.en` |
| 50 practice sets | One per skill. Each round has 10 questions with new numbers each time |
| 2 check-ups | 20 fixed questions each (Grade 5, Grade 6). The Grade 6 check-up also checks two Grade 5 skills |

All of it loads as drafts with `mashal subjects load` (the demo loads and publishes it).

## How practice works

A practice set is an `exercise` whose `data` names a skill and holds the wording:

```json
{"maths": {"skill": "g5-money-change", "count": 10},
 "prompt_ps": "احمد د {cost} روپیو سودا واخیسته او د {note} روپیو نوټ یې ورکړ. څو روپۍ به بېرته واخلي؟",
 "prompt_en": "Ahmad buys things for Rs {cost} and pays with a Rs {note} note. How much change does he get?",
 "money_topic": "prices-change"}
```

- The generator (`generators.py`) picks the numbers and works out the answer exactly, with
  whole numbers, fractions and decimals, never floating point. It also gives a worked solution
  in numbers only (`237 × 80 = 18,960 ...`), shown when an answer is wrong.
- The teacher owns the wording. A teacher can reword a set in the normal content editor. The
  page `/subjects/maths/teacher/sets` shows three sample questions from each set, in Pashto and
  English, with their answers. It also lists problems, such as a missing `{blank}` or a choice
  with no Pashto word. Check this page before approving.
- A round's questions come from a seed made of the generator version, the set version, the
  pupil and the round number. The hub makes the same questions again to mark them, so the
  answers never go to the tablet. A round sent twice is saved once.
- Generator version: `maths-gen-1`. A change that alters questions must change it.

## Marking rules: `maths-mark-1` (`marking.py`)

- Pashto (۰-۹) and Arabic (٠-٩) digits count the same as 0-9, and ٫ counts as a decimal point.
  Commas, ٬ and spaces between groups of three digits are thousands separators.
- Whole numbers and decimals must have the same value, so 2.50 is right for 2.5. Nothing is
  rounded. A trailing % or ٪ is ignored.
- Fractions may be written as `a/b`, `1 2/3` or a whole number. When the question asks for the
  simplest form, a fraction that is not in lowest terms is wrong.
- Ratios must be in lowest terms (`3:2`). Times are written as `h:mm`. For a choice question,
  the pupil taps an option.
- Every saved answer records what was expected, what was given, and whether it could be read
  as a number at all. The teacher sees all three.

## Progress: `maths-mastery-1` (`progress.py`)

The level for each skill comes from the pupil's last 10 answers on it, from practice and
check-ups together:

- No answers: not started. Fewer than 5 answers: started.
- 80% right or more: secure. 50% or more: developing. Less than 50%: needs help.
- The percentages are compared in whole numbers, so nothing is rounded.

Pupils see their own levels. Teachers see a class grid with the check-up score and the number
of pupils needing help with each skill, which shows what to re-teach to the whole class. A
teacher can open any pupil to see their check-up answers next to the right answers.

## Curriculum alignment

Every skill has a `ref` to its curriculum unit.

- **Grade 5:** `SNC 2020 G5 U1`-`U9` are the units of the Single National Curriculum
  Mathematics Grade 5. They are taken from Oxford University Press Pakistan's
  [SNC Teacher's Manual 5](https://oup.com.pk/media/teaching-guides/SNC%20Teacher's%20Manual/Teachers-Manual-5-new.pdf),
  which lists the student learning outcomes unit by unit:
  - U1 Whole numbers and operations (to 1,000,000)
  - U2 HCF and LCM
  - U3 Fractions
  - U4 Decimals and percentages
  - U5 Distance and time
  - U6 Unitary method
  - U7 Geometry
  - U8 Perimeter and area
  - U9 Data handling (averages, bar graphs)
- **Grade 6:** `NC 2006 G6 <unit>` are the Grade VI units of the
  [National Curriculum for Mathematics Grades I-XII](https://mail.fbise.edu.pk/notifications/ssc/Curriculum%20of%20Mathematics%20I-XII%20along%20with%20SLOs.pdf)
  (Ministry of Education, 2006). These are integers, factors and multiples, simplification,
  ratio and proportion, financial arithmetic, algebra, linear equations, perimeter and area,
  solids, and information handling.
- **Not yet checked against the KP documents.** The KP Directorate of Curriculum and Teacher
  Education publishes the SNC mathematics curriculum for
  [Grades 1-5](https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/Mathematics-Final.pdf) and
  [Grades 6-8](https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/SNC-Mathematics-6-8_2.pdf).
  These could not be opened from the build machine. Treat every `ref` as "to confirm" against
  the KP Textbook Board books at the teacher workshop, as for the Pashto curriculum.
- **Left to the teacher:** skills that need drawing or hands-on work rather than a typed answer.
  These are constructing angles and triangles, nets of solids, symmetry, drawing bar graphs and
  Grade 6 sets. They are better taught with paper, rulers and protractors.

## Money path

The money skills name the step of the library's money path (`money_track.json`) that they
practise:

- Adding prices and working out change: prices and change
- Saving each week: saving
- Profit and loss: earning
- Discount: prices and change
- Keeping a money record: records
- Planning a budget: planning

The two money lessons tell pupils to read them with the matching money stories. Nothing in the
maths touches interest.

## Still to do before a school uses it

- All Pashto (lessons, wording, skill names and level words) was written by the developer.
  `data.review.native_speaker_checked` is `false` on every item until a Pashto-speaking maths
  teacher checks it. Maths terms in particular vary between textbooks and districts.
- Confirm the curriculum refs and the order of topics against the KP textbooks.
- Numbers are shown in Western digits, as in KP maths books. Pupils may type either kind. If
  teachers prefer Pashto digits on screen, that is a display change in `generators.n`.
- Names in word problems (Ahmad, Meena and others) are placeholders for teachers to change to
  local ones.
