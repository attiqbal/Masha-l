"""General Science for Grades 5 and 6, aligned to the National Curriculum of Pakistan.

Twelve illustrated lessons in Pashto (with English beside them), a quiz for each, a
simple experiment with things a village school has, and a Pashto-English science glossary.
Everything is a draft until teachers approve it through the core workflow; the Pashto is
developer-written and marked for a native speaker to check. See docs/subjects/science.md.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="science",
    name_ps="ساینس",
    name_en="Science",
    icon="🔬",
    order=40,
    grades=(5, 6),
    lang="ps",
    home_url="/subjects/science/home",
    teacher_url="/subjects/science/teacher",
)
