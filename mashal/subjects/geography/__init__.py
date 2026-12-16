"""Geography and social studies for Grades 5 and 6 (KP curriculum), with offline tap-to-learn maps.

Lessons and quizzes live in ``content/`` and enter as drafts that teachers approve. Maps are
SVG files under ``mashal/web/static/subjects/geography/maps``; every word shown on a map comes
from an approved lesson. See docs/subjects/geography.md.
"""

from mashal.subjects.registry import SubjectSpec

SUBJECT = SubjectSpec(
    key="geography",
    name_ps="جغرافیه او ټولنیز علوم",
    name_en="Geography and social studies",
    icon="🗺️",
    order=50,
    grades=(5, 6),
    lang="ps",
    home_url="/subjects/geography/maps",
    teacher_url="/subjects/geography/teacher",
)
