"""Health and life skills for Grades 5-6: hygiene, clean water, food, road and home safety,
first aid, floods and heat, online safety, and kindness.

Lessons and quizzes are a content pack (``content/*.json``) loaded as system drafts; teachers
check and approve them like any other content. Every health fact names a WHO or UNICEF source
in ``sources.json``, and ``mashal.subjects.health.pack`` refuses a pack where one does not.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="health",
    name_ps="روغتیا او د ژوند مهارتونه",
    name_en="Health and life skills",
    icon="🧼",
    order=60,
    grades=(5, 6),
    lang="ps",
    teacher_url="/subjects/health/teacher/sources",
)
