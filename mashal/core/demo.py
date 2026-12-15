"""A small made-up school for trying the hub and for tests. Names are invented."""

from sqlalchemy.orm import Session

from mashal.core import admin
from mashal.core.models import School

DEMO_PIN = "1234"
DEMO_PUPILS = [
    ("ملالۍ", "girl"),
    ("زرغونه", "girl"),
    ("پلوشه", "girl"),
    ("نازو", "girl"),
    ("احمد", "boy"),
    ("خوشحال", "boy"),
    ("ایمل", "boy"),
    ("وحید", "boy"),
]


def create_demo_school(db: Session) -> School:
    school = admin.add_school(db, "Demo Primary School", "Khyber")
    head = admin.add_teacher(db, school, "Head Teacher", DEMO_PIN, role="head")
    t1 = admin.add_teacher(db, school, "Teacher A", DEMO_PIN)
    t2 = admin.add_teacher(db, school, "Teacher B", DEMO_PIN)
    c5 = admin.add_class(db, school, "Grade 5", 5, [t1, head])
    c6 = admin.add_class(db, school, "Grade 6", 6, [t2, head])
    for name, sex in DEMO_PUPILS[:4] + DEMO_PUPILS[4:6]:
        admin.add_pupil(db, c5, name, sex)
    for name, sex in DEMO_PUPILS[2:4] + DEMO_PUPILS[6:]:
        admin.add_pupil(db, c6, name, sex)
    db.flush()
    return school
