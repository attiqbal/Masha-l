"""Maths for Grades 5 and 6: short Pashto lessons, generated practice, check-up quizzes.

- ``curriculum``: the skills, mapped to Pakistan's national curriculum.
- ``generators``: numbers and answers made by code, from a seed.
- ``marking``: fixed marking rules "maths-mark-1".
- ``practice``: practice sets (approved wording + a generator).
- ``diagnostic``: fixed check-up quizzes, per skill.
- ``progress``: levels per skill by fixed rules "maths-mastery-1".

All text pupils see is content that teachers approve. See docs/subjects/maths.md.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="maths",
    name_ps="ریاضی",
    name_en="Maths",
    icon="🔢",
    order=20,
    grades=(5, 6),
    lang="ps",
    home_url="/subjects/maths/home",
    teacher_url="/subjects/maths/teacher",
)
