# Health and life skills (Grades 5-6)

Ten short Pashto lessons, each with a five-question quiz, for pupils in Grades 5 and 6.
Every health fact comes from a WHO or UNICEF page and names it. Like all Masha'l content,
they arrive as **drafts**: nothing reaches a pupil until teachers have checked and approved it.

| Grade | Lesson | Topic | Main sources |
| --- | --- | --- | --- |
| 5 | لاسونه مینځل (Washing our hands) | hygiene | UNICEF |
| 5 | پاکې اوبه (Clean water) | clean water | WHO |
| 5 | روغ خواړه (Healthy food) | nutrition | WHO |
| 5 | په سړک خوندي (Safe on the road) | road safety | WHO, UNICEF |
| 5 | مهرباني او ځورونه (Kindness and bullying) | kindness, anti-bullying | UNICEF |
| 6 | اسهال او او-آر-اېس (Diarrhoea and ORS) | hygiene, first aid | WHO |
| 6 | په کور کې خوندیتوب او سوځېدنه (Safety at home and burns) | home safety, first aid | WHO |
| 6 | سېلاب او خوندیتوب (Floods and staying safe) | climate, floods | UNICEF, WHO |
| 6 | ونې، ګرمي او زموږ چاپېریال (Trees, heat and our environment) | climate, trees | WHO |
| 6 | په انټرنېټ کې خوندیتوب (Staying safe online) | digital safety | UNICEF |

## Where things are

- `mashal/subjects/health/content/*.json`: the content pack, one lesson or quiz per file.
  Lessons keep their facts in `data.facts` (Pashto, English, source id) and a note for the
  teacher in `data.teacher_notes_en`. Quizzes use the shared question format
  (`choice` and `number` questions), marked by the subjects framework's fixed rules.
- `mashal/subjects/health/sources.json`: the WHO and UNICEF pages, with the date they were
  last read.
- `mashal/subjects/health/pack.py`: checks the pack. A fact or question without a known
  source, a wrong answer index, a quiz without its lesson, or an Arabic or Urdu look-alike
  letter makes the tests fail.
- `/subjects/health/teacher/sources`: a teacher page that sets each fact beside its source and
  links to the lesson in the approval workflow.

Load the pack with `mashal subjects load` (or `packs.load(db, "health")`), then review it under
Content. Quizzes are marked by the framework's fixed rules "quiz-2"; Pashto digits count.

## Before a teacher approves a lesson

1. A native Pashto-speaking teacher checks the spelling, grammar, dialect and level. The
   developer wrote these texts; they have not been checked.
2. A teacher or health worker reads each fact on the sources page against its WHO or UNICEF
   page. These organisations update their pages; check again each school year.
3. A second teacher approves it, as for any content.

## Choices made for Khyber Pakhtunkhwa

- Examples come from village life: the family phone, the school tap, the mosque loudspeaker
  for flood warnings, the Lady Health Worker for ORS and zinc, lentils and seasonal vegetables.
- Pupils are told to call an adult. They do not light fires, boil water or mix ORS
  themselves, so the ORS lesson gives no mixing amounts on purpose.
- The floods lesson cites the 2022 floods. Some pupils may have lost homes or family, so the
  teacher note asks teachers to prepare and let pupils share only if they want to.
- The burns lesson says kindly that WHO advises cool running water instead of traditional
  pastes, butter or toothpaste.
- Rescue 1122 is named only in the teacher note, to confirm for each district.
- The bullying lesson uses invented names. Teachers never name a real pupil.

## Still to confirm at the teachers' workshop

- Whether the Pashto and the reading level suit each grade (see docs/teachers/).
- How these lessons sit beside the KP primary curriculum for General Science and Islamiyat.
- Which trusted adults at school pupils should go to, for the bullying and online-safety lessons.
