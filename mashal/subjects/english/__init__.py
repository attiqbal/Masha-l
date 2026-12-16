"""English as a second language for Grades 5-6, mapped to the KP English curriculum.

Phonics review and sight words, vocabulary with Pashto glosses, simple grammar, short readers
(read left to right with the library reader), listening slots for the teacher's own
recordings, and unit quizzes. Everything is content in the normal approval workflow: the packs
in ``content/`` arrive as drafts and pupils see only what teachers have published. Practice
and quizzes are marked by fixed rules (``marking.py``); no AI marks or ranks anyone.
See docs/subjects/english.md.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="english",
    name_ps="انګرېزی",
    name_en="English",
    icon="🔤",
    order=30,
    grades=(5, 6),
    lang="en",
    home_url="/subjects/english/home",
    teacher_url="/subjects/english/teacher",
)
