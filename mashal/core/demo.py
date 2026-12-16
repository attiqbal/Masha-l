"""A small made-up school for trying the hub and for tests. Names are invented."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import admin
from mashal.core.models import School

DEMO_PIN = "1234"
DEMO_SCHOOL = "Demo Primary School"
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
    school = admin.add_school(db, DEMO_SCHOOL, "Khyber")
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


def is_demo_hub(db: Session) -> bool:
    """True on a hub built by ``mashal demo``: pages then explain sample data calmly."""
    return db.scalar(select(School.id).where(School.name == DEMO_SCHOOL).limit(1)) is not None


# --- the full demo hub ------------------------------------------------------------------
#
# ``mashal demo`` builds a hub that shows every part of Masha'l working together: a school
# with two classes and consent on file, the sample stories taken through teacher approval,
# reading-check passages, a term of reading-check results and one draft waiting for review.
# Every step uses the same services the pages use, so the demo cannot do anything a real
# school could not. Pupils' progress numbers are invented and labelled as such in DEMO.md.

DEMO_NOTE = "Demo data: names and results are invented."


def _approve_and_publish(db: Session, version, submitter, approver) -> None:
    from mashal.core import content as wf

    wf.submit_for_review(db, version, wf.Actor.of(submitter))
    wf.review(db, version, wf.Actor.of(approver), approve=True)
    wf.publish(db, version, wf.Actor.of(approver))


def build_demo_hub(db: Session) -> dict[str, int]:
    """Fill an empty hub with the demo school. Returns counts for the command to print."""
    from datetime import UTC, datetime

    from sqlalchemy import select

    from mashal.core import content as wf
    from mashal.core.consent import record_consent
    from mashal.core.models import Pupil, Teacher
    from mashal.library.exercises import import_sets
    from mashal.library.samples import import_samples
    from mashal.reading_check import results
    from mashal.reading_check.scoring import score_check, split_words

    if db.scalar(select(School.id).limit(1)) is not None:
        raise RuntimeError("This hub already has a school. Use an empty data folder.")

    create_demo_school(db)
    teachers = {t.name: t for t in db.scalars(select(Teacher))}
    head, a, b = teachers["Head Teacher"], teachers["Teacher A"], teachers["Teacher B"]

    # Consent: every family agreed to take part; most also to recordings of reading checks.
    pupils = list(db.scalars(select(Pupil).order_by(Pupil.id)))
    for i, p in enumerate(pupils):
        teacher = a if p.school_class.grade == 5 else b
        record_consent(
            db,
            pupil_id=p.id,
            kind="participation",
            granted=True,
            method="paper_form",
            teacher=teacher,
            guardian_name="(demo)",
            form_version="demo",
            note=DEMO_NOTE,
        )
        if i % 3 != 2:
            record_consent(
                db,
                pupil_id=p.id,
                kind="reading_recording",
                granted=True,
                method="paper_form",
                teacher=teacher,
                guardian_name="(demo)",
                form_version="demo",
                note=DEMO_NOTE,
            )

    # Sample stories: system drafts, submitted by a class teacher, approved by the head.
    stories = import_samples(db)
    for v in stories:
        _approve_and_publish(db, v, a, head)
    # Practice words and the letter chart: the same, so practice works from the start.
    for v in import_sets(db):
        _approve_and_publish(db, v, a, head)

    # Reading-check passages: one per grade, from the sample stories of that grade.
    passages = {}
    for grade in (5, 6):
        source = next((v for v in stories if v.item.grade == grade), stories[0])
        p = wf.create_item(
            db,
            wf.Actor.of(a if grade == 5 else b),
            kind="passage",
            title=f"Reading check, grade {grade}",
            body=source.body,
            grade=grade,
        )
        _approve_and_publish(db, p, a if grade == 5 else b, head)
        passages[grade] = p

    # Every subject's content pack, approved and published, so each subject tile has something.
    from mashal.subjects.packs import load as load_subject_packs

    for v in load_subject_packs(db).drafts:
        _approve_and_publish(db, v, a, head)

    # One teacher-written draft waiting for a colleague's review.
    waiting = wf.create_item(
        db,
        wf.Actor.of(a),
        kind="story",
        grade=5,
        title="زموږ ښوونځے",
        body="زموږ ښوونځے لوے دے. موږ هره ورځ لولو.",
    )
    wf.submit_for_review(db, waiting, wf.Actor.of(a))

    # A term of reading checks for each pupil: September (baseline) and December.
    checks = 0
    for i, p in enumerate(pupils):
        passage = passages[p.school_class.grade]
        n = len(split_words(passage.body))
        teacher = a if p.school_class.grade == 5 else b
        for month, reached, errors in (
            (9, 18 + 3 * (i % 4), 4 - i % 3),
            (12, 26 + 3 * (i % 5), 2 - i % 2),
        ):
            reached = min(reached, n)
            score = score_check(n, reached, list(range(2, 2 + 2 * errors, 2))[:reached])
            results.save(
                db,
                pupil=p,
                passage=passage,
                teacher=teacher,
                score=score,
                note=DEMO_NOTE,
                checked_at=datetime(2027, month, 15, 9, tzinfo=UTC),
            )
            checks += 1

    db.commit()
    return {
        "pupils": len(pupils),
        "stories": len(stories),
        "passages": len(passages),
        "checks": checks,
    }
