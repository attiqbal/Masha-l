# General Science (Grades 5 and 6)

Code: `mashal/subjects/science/`. Pictures: `mashal/web/static/subjects/science/`. Pages:
`mashal/web/templates/subjects/science/`. Tests: `tests/subjects/science/`.

## What is in the pack

Twelve lessons, six per grade, each with:

- three or four short sections in Pashto, with English beside them for teachers;
- one simple picture (SVG, no text in it, so it reads the same in any language);
- an experiment that uses things a village school or home has (beans, a wet cloth, ice,
  cups and string, a magnet, sand and salt, two bottles, a torch and a ball), with a safety
  line. Anything hot, sharp or electric is done by the teacher, never with mains power;
- the new science words, linked to the glossary;
- a quiz of five questions (choice, true/false, short answer or number).

The glossary has 80 Pashto–English science words with a one-line meaning in each language.

| Grade | Lesson | National curriculum unit |
| --- | --- | --- |
| 5 | Living and non-living things | Classification of living things |
| 5 | Plants, flowers and seeds | Flowers and seeds |
| 5 | Changes of matter | Changes of matter |
| 5 | Light and sound | Light; Sound |
| 5 | Forces, magnets and electricity | Electricity and magnetism (with forces) |
| 5 | The Earth and weather | Structure of the Earth (with weather and the water cycle) |
| 6 | Cells: the building blocks of life | Cellular organisation |
| 6 | Our body: digestion | Human digestive system |
| 6 | A balanced diet | Balanced diet |
| 6 | Particles and mixtures | Matter as particles; Mixtures |
| 6 | Energy | Energy |
| 6 | The solar system | Solar system |

## Curriculum alignment

Khyber Pakhtunkhwa teaches General Science to the National Curriculum of Pakistan (the
Single National Curriculum 2020, carried into the 2022–23 National Curriculum). The KP
Directorate of Curriculum and Teacher Education publishes the curriculum documents:
[General Science, Grades 4–5](https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/General-Science-Final.pdf)
and [General Science, Grades 6–8](https://dcte.kpese.gov.pk/wp-content/uploads/2022/12/SNC-General-Science-6-8.pdf).

We could not open the DCTE site from the build machine, so the unit names above come from
two textbook teaching guides mapped to that curriculum:
[New Amazing Science, Teaching Guide 5](https://oup.com.pk/media/teaching-guides/New%20Amazing%20Science%20SNC/New%20Amazing%20Science%20TG%205.pdf)
and [Teaching Guide 6](https://oup.com.pk/media/teaching-guides/New%20Amazing%20Science%20SNC/New%20Amazing%20Science%20TG%206.pdf)
(Oxford University Press Pakistan, "based on Single National Curriculum 2020"). The
mapping is to confirm against the DCTE documents and the KP Textbook Board books at the
teacher workshop.

Not covered yet, though in the curriculum: microorganisms, environmental pollution and
technology in everyday life (Grade 5); plant reproduction, elements and compounds (Grade 6).
These are good next lessons.

## How it reaches pupils

1. `mashal subjects load` imports the pack as system drafts (once; it skips what is
   already there).
2. A teacher reads each lesson and quiz, fixes the Pashto, and submits it. A different
   teacher approves and publishes it (the core workflow; the database refuses anything else).
3. Pupils see published lessons for their grade at `/subjects/science/home`, read one at
   `/subjects/science/topic/<id>`, look words up at `/subjects/science/words`, and take the
   quiz on the shared quiz page, which marks answers by fixed rules. No AI marks anything.
4. Teachers see the plan, what is approved and the experiment materials list at
   `/subjects/science/teacher`.

## Pashto review

All Pashto in the pack was written by a developer, not a native speaker. Every item carries
`data.language_review.status = "needed"`, and pupil pages say "not yet checked by a native
Pashto speaker" until a teacher publishes a corrected version with that status set to
`checked`. Science words especially need a teacher's eye: textbook Pashto, Urdu loanwords and
the words children use at home often differ (for example ګوشته for the Earth's mantle, or
اوبه‌وچه‌ژوي for amphibian), and the class should use the words its textbook uses.

## Checking the pack

`content.check_pack()` lists any problem in the bundled files: a quiz answer that is not one
of its options, a missing picture, a lesson word not in the glossary, an experiment without
a safety line. The tests fail if it finds any.
