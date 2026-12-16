# One-year Pashto reading catch-up: scope and sequence

**Status: draft for the teacher co-design workshop (Q1, June to August 2027).** Teachers change
this plan; nothing here is final until the co-design group has agreed it. The curriculum
mapping in section 7 has **not** yet been checked against the official Khyber Pakhtunkhwa
Pashto curriculum document (see "What we could not check").

## 1. Who it is for

Grade 5 and Grade 6 pupils (about ages 10 to 12) in Khyber district who cannot yet read a
simple story in Pashto with understanding. The problem is real and large: ASER found that
about 61% of Class 5 children in rural Khyber Pakhtunkhwa could not read a Class 2 story in
Urdu or Pashto in 2013 [S1], and nationally only 50% of Class 5 children could read a Class 2
story in Urdu or Sindhi in 2023 [S2]. Pashto is a compulsory school subject in the province
[S3, S4], so these pupils already sit in Pashto lessons that assume they can read.

Masha'l does not replace the Pashto lesson. It adds a daily **30-minute catch-up session**
where pupils are grouped by what they can read, not by grade, an approach that has raised
reading in many randomised evaluations when teachers have dedicated time for it [S5]. The same
evidence also shows it fails when teachers must keep teaching the regular syllabus in that
time, so the session needs its own slot on the timetable.

## 2. The five levels

Pupils are placed and moved by the teacher-marked reading check that is already in the hub
(`mashal/reading_check`, scoring rules `orf-1`). The accuracy bands are the ones the code uses:
**independent** at 95% or more, **instructional** 90% to under 95%, **frustration** under 90%.

| Level | Name | A pupil at this level is learning to... | Text they practise on | Moves up when, on that level's check passage |
| --- | --- | --- | --- | --- |
| 1 | Letters and sounds | name and sound all Pashto letters, including the ones Urdu does not have (ټ ډ ړ ږ ښ ځ څ ګ ڼ ې ۍ ئ), and recognise each letter's joined shapes | Letter chart, single words, 25 to 30-word passages | reads the Level 1 passage at 95% or more |
| 2 | Words and sentences | blend letters into words, read short sentences, know about 150 common words on sight | 40 to 50-word passages, short sentences, practice words | Level 2 passage at 95% or more |
| 3 | Paragraphs | read a paragraph smoothly, use full stops and commas, answer "who, what, where" questions | 60 to 70-word passages; money stories about buying and change | Level 3 passage at 95% or more and 2 of 2 questions right |
| 4 | Short stories | read a story with several paragraphs, retell it in order, explain "why" | 85 to 100-word stories; money stories about saving | Level 4 passage at 95% or more and 2 of 3 questions right |
| 5 | Grade-level text | read Grade 5 to 6 textbook-like text, find the main idea, give an opinion, read information and numbers in text | 110 to 130-word stories and information texts; money stories about planning and trust | Level 5 passage at 95% or more: the pupil leaves catch-up and stays in the library for free reading |

Words-correct-per-minute (WCPM) is recorded with every check, but **there is no published
Pashto fluency standard for Grade 5 to 6** that we could find. For reference only, Khyber
Pakhtunkhwa's standard for Grade 2 Urdu is 60 or more correct words per minute [S6]. Masha'l
will use accuracy for placement in year one and publish the WCPM it observes, so a Pashto
benchmark can be set later from real data. Teachers should not use WCPM to rank pupils.

## 3. The school year

The teaching calendar follows the evaluation rounds already set in the hub (`rc-reports`):
baseline September to November 2027, midline December 2027 to February 2028, endline March to
May 2028. **The school calendar (checked 16 December 2026).** KP government primary and middle
schools now run two semesters in two climate zones. In the summer zone the year starts on
1 September (semesters 1 September to 31 December and 16 January to 31 May); in the winter
zone it starts on 1 March [S10]. Private schools still run April to March [S10]. For a
summer-zone school the baseline, midline and endline all fall in one school year, so Grade 5
pupils stay in Grade 5 for the whole pilot. **Confirm each pilot school's zone with the SDEO**:
upland Tirah may be winter zone, where the year would change in March, between midline and
endline. (An earlier draft said KP starts in April [S7]; that was the 2014 pattern.) Context
in [the region profile](../context/REGION_PROFILE.md#the-school-year).

The year is ten three-week **cycles**. Every cycle ends with a reading check for any pupil the
teacher thinks is ready, and the groups are changed.

| Weeks | Cycle | What happens |
| --- | --- | --- |
| 1 to 2 | Start | Baseline checks for every pupil (independent assessors, then the teacher). Pupils placed in Levels 1 to 5. Routines taught: how to sign in on a tablet, how to listen, how to practise. |
| 3 to 5 | 1 | Level 1 and 2 groups: letters that look alike (ب پ ت ټ ث), joined shapes. Level 3 to 5: reading aloud in pairs, punctuation. Money: naming notes and coins. |
| 6 to 8 | 2 | Level 1: Pashto-only letters (ټ ډ ړ ږ ښ ځ څ ګ ڼ). Level 2: two- and three-letter words. Level 3 to 5: who, what, where questions. Money: counting rupees. |
| 9 to 11 | 3 | All levels: the ye letters (ی ي ې ۍ ئ) and word endings. Level 3 to 5: retelling a story in order. Money: buying, adding prices. Regroup. |
| 12 to 14 | 4 | Midline checks. Level 1 to 2: sentences with common words. Level 3 to 5: "why" questions. Money: change (taking away). |
| 15 to 17 | 5 | Level 2 to 3: reading with expression, dialogue. Level 4 to 5: main idea. Elders' stories start: listening, then talking about them. Money: saving a little each day. |
| 18 to 20 | 6 | Level 3 to 5: information texts (water, weather, farming). Money: saving towards a goal; how long it takes. Regroup. |
| 21 to 23 | 7 | Level 4 to 5: opinion ("Do you agree? Why?"). Money: needs and wants. |
| 24 to 26 | 8 | All levels: reading longer texts; library free reading. Money: group savings and trust (the *committee*). |
| 27 to 29 | 9 | Endline checks begin. Consolidation for each group. Money: planning a small budget. |
| 30 | 10 | Endline checks finish; pupils choose and read a favourite story to the class. |

### A daily 30-minute session

| Minutes | Level 1 to 2 groups | Level 3 to 5 groups |
| --- | --- | --- |
| 0 to 5 | Teacher-led letter or word game | Teacher reads a short text aloud (model reading) |
| 5 to 15 | Letter and word practice on the tablet (fixed-rule practice, headsets) | Read the day's story with the recording, then read it again alone |
| 15 to 25 | Teacher works with this group: reading aloud, one by one | Pairs: read to each other, answer the questions |
| 25 to 30 | Re-read a sentence or word list together | Talk about the story; one money question |

With eight tablets per class, half the class uses tablets while the teacher works with the
other half; the two halves swap the next day. The hub logs device time so equal time for
girls and boys can be checked.

## 4. The money strand

Money stories carry the early financial-literacy goal. Each one is a reading text first; the
sums in it are small and are always worked out in the text or a question.

| Cycle | Idea | Example passage or story |
| --- | --- | --- |
| 1 to 2 | Notes, coins, counting | `g6-l2-market-day` (30 rupees in all) |
| 3 to 4 | Buying, adding prices, change | `g5-l3-fruit-shop` (500 rupees, 200 change), `ahmad-at-the-market` |
| 5 to 6 | Saving a little each day | `savings-box` |
| 7 | Needs and wants | to write at the workshop |
| 8 | Saving together, trust | `g6-l4-savings-group` |
| 9 | Earning, spending, keeping some back | `g6-l5-my-uncles-bees` |

Interest and borrowing are left out in year one; the village advisory council should be
asked before they are added.

## 5. The levelled passages in the hub

Ten **draft** reading-check passages, one per level for each grade, are in
`mashal/library/content/passages/`. `python -m mashal.library.samples` imports them as
drafts (with the sample stories). They need a native-speaker check and a teacher's approval
before use (see [the style guide](CONTENT_STYLE_GUIDE.md)). They are reading-check texts, so
they never appear on the pupils' library shelf; a passage pupils have practised on is no
longer a fair check.

| Id | Grade | Level | Words | Theme |
| --- | --- | --- | ---: | --- |
| `g5-l1-my-cat` | 5 | 1 | 25 | everyday life |
| `g5-l2-rain` | 5 | 2 | 46 | everyday life |
| `g5-l3-fruit-shop` | 5 | 3 | 64 | money |
| `g5-l4-our-tree` | 5 | 4 | 97 | everyday life |
| `g5-l5-grandmothers-story` | 5 | 5 | 124 | everyday life (a fable) |
| `g6-l1-our-hen` | 6 | 1 | 26 | everyday life |
| `g6-l2-market-day` | 6 | 2 | 48 | money |
| `g6-l3-the-flood` | 6 | 3 | 67 | everyday life |
| `g6-l4-savings-group` | 6 | 4 | 86 | money |
| `g6-l5-my-uncles-bees` | 6 | 5 | 117 | money |

Each passage's level also matches the reading check's fixed difficulty rules (`level-1`:
word length, sentence length, rare letters and long words; branch `rc-comprehension`), so
the hub's suggested level and this table agree. Those rules are starting values to check with
teachers at the workshop. Money questions are `short` questions with accepted answers (marked
by the fixed `comp-1` rules); the others are `open`, marked by the teacher.

The two sets are written to be similar in length and difficulty at each level, but they are
**not equated**. Before they are used to compare one pupil's baseline and endline, teachers
should try both sets on a few pupils and check that the same pupil gets about the same
accuracy on each. The independent assessors' baseline and endline passages must be kept
separate from anything pupils practise on.

## 6. What teachers write during the year

- About 40 more practice stories across the levels (PLAN.md: "200 practice items and 40
  recorded stories" by 31 August 2027).
- The money story for "needs and wants".
- A second set of check passages per level, so a pupil can be re-checked without reading the
  same text twice.

## 7. Mapping to the Grade 5 to 6 Pashto curriculum

**To confirm at the workshop.** The official curriculum is published by the Directorate of
Curriculum and Teacher Education (DCTE) [S8] and the textbooks by the Khyber Pakhtunkhwa
Textbook Board; we could not open the DCTE curriculum page when this was written (its
security certificate failed). The strands below are the ones Pakistani school language
curricula commonly use; the right-hand column is for teachers to fill in from the current
Grade 5 and Grade 6 Pashto textbooks they bring to the workshop.

| Strand | What the catch-up covers | Levels | Textbook lessons it supports (teachers fill in) |
| --- | --- | --- | --- |
| Letters and sounds | All Pashto letters and joined shapes; letters that look alike | 1 to 2 | |
| Reading aloud | Accuracy, pace, expression, punctuation | 2 to 5 | |
| Reading for meaning | Literal and "why" questions, retelling, main idea, opinion | 3 to 5 | |
| Vocabulary | Common words on sight; new words from stories and information texts | 2 to 5 | |
| Listening and speaking | Model reading, recordings, talking about stories, elders' stories | all | |
| Writing | Out of scope in year one, except copying a sentence at Levels 1 to 2 | 1 to 2 | |
| Numbers in text (with maths) | Reading prices and sums in money stories | 3 to 5 | |

## What we could not check

- The current official Pashto curriculum for Grades 5 to 6 and its learning outcomes (DCTE
  page unreachable; no copy found elsewhere).
- Whether Grade 5 Pashto is examined (it was not in the 2016 Grade 5 provincial exams [S9]).
- A Pashto oral reading fluency standard for any grade.
- The current school calendar.

## Sources

- [S1] *60% fifth graders unable to read second grade English, Urdu or Pashto*, The Express
  Tribune, 2 May 2014 (ASER 2013). <https://tribune.com.pk/story/702890/entertainment>
- [S2] ASER Pakistan 2023 National Report (provisional, 8 March 2024).
  <https://aserpakistan.org/document/2024/aser_national_2023.pdf>
- [S3] *Teaching of five mother languages in Khyber Pakhtunkhwa schools*, Lok Sujag, 17
  February 2025. <https://loksujag.com/story/mother_tongue_kp-eng>
- [S4] *Pashto declared compulsory subject up to intermediate level in KP*, APP, January 2026.
  <https://www.app.com.pk/domestic/pashto-declared-compulsory-subject-up-to-intermediate-level-in-kp/>
- [S5] J-PAL, *Tailoring instruction to students' learning levels to increase learning*
  (policy insight). <https://povertyactionlab.org/policy-insight/tailoring-instruction-students-learning-levels-increase-learning>
- [S6] NORC for USAID, *Pakistan Reading Project 2020 Early Grade Reading Endline Assessment,
  Khyber Pakhtunkhwa*, 2021. <https://docs.aiddata.org/ad4/pdfs/usaid-archive/txt/PA00Z7MW.txt>
- [S7] *Regional language programme at govt schools comes to a halt*, Dawn, 9 August 2014.
  <https://www.dawn.com/news/1124259/regional-language-programme-at-govt-schools-comes-to-a-halt>
- [S8] DCTE Khyber Pakhtunkhwa, official curriculum link (as listed by BISE Mardan, 2025).
  <https://web.bisemdn.edu.pk/detail.php?item=423>
- [S9] *Grade-5 exams: Educationists demand Pashto language paper for 5th graders*, The Express
  Tribune, January 2016. <https://tribune.com.pk/story/1028740/entertainment>
- [S10] *Technical glitch surfaces over disparity in academic calendar of govt, private schools
  in KP*, Dawn, 27 April 2026, <https://www.dawn.com/news/1995431>; and KP E&SED, *Semester
  System Policy 2025*, <https://kpese.gov.pk/semester-system-policy-2025/>. Read 16 December 2026.
- RTI International, *Early Grade Reading Assessment (EGRA) Toolkit, Second Edition*, 2016,
  for reading-check design. <https://shared.rti.org/node/257>
