"""First steps (the starter pack): alphabets, numbers, colours, shapes, days and months.

For beginners and pupils catching up. Each deck is content teachers approve; pupils see cards
with a teacher's recording, and practise with fixed, exact-match marking. See
docs/subjects/starter.md.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="starter",
    name_ps="لومړي ګامونه",
    name_en="First steps",
    icon="🌱",
    order=5,
    grades=(5, 6),
    lang="ps",
    home_url="/subjects/starter/home",
    teacher_url="/subjects/starter/teacher",
)
