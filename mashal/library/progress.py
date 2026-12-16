"""What teachers see of library use: reading, listening and practice, per pupil and per class.

These are counts of what each child did, never a score. Pupils are listed by name, not
ranked, and no child is labelled. The class view adds device time for girls and boys, so
the school can check equal access (docs/DESIGN.md), and the words the class finds hard, so
the teacher knows what to go over together.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library import exercises, practice
from mashal.library.models import PracticeAnswer, PracticeState, ReadingEvent

LEARNED_BOX = 4  # right four times in a row, the last after a week's wait
SEXES = ("girl", "boy", "unrecorded")


def classes_for(teacher: Teacher) -> list[SchoolClass]:
    """Classes this teacher may see: their own, or every class for the head teacher."""
    classes = teacher.school.classes if teacher.role == "head" else teacher.classes
    return sorted((c for c in classes if c.is_active), key=lambda c: (c.grade, c.name))


def may_see(teacher: Teacher, cls: SchoolClass) -> bool:
    return cls.school_id == teacher.school_id and (teacher.role == "head" or cls in teacher.classes)


@dataclass
class PupilUse:
    pupil: Pupil
    reading_seconds: float = 0
    listening_seconds: float = 0
    practice_seconds: float = 0
    stories_opened: set[int] = field(default_factory=set)
    stories_finished: set[int] = field(default_factory=set)
    answers: int = 0
    answers_right: int = 0
    answers_week: int = 0
    items_practised: int = 0
    words_learned: int = 0
    letters_learned: int = 0
    last_active: datetime | None = None

    @property
    def device_seconds(self) -> float:
        return self.reading_seconds + self.practice_seconds

    def seen(self, at: datetime) -> None:
        if self.last_active is None or at > self.last_active:
            self.last_active = at


@dataclass
class AccessRow:
    sex: str
    pupils: int
    seconds: float

    @property
    def minutes_per_pupil(self) -> float:
        return self.seconds / 60 / self.pupils if self.pupils else 0.0


@dataclass
class ClassUse:
    school_class: SchoolClass
    pupils: list[PupilUse]
    access: list[AccessRow]
    access_week: list[AccessRow]
    hard_words: list[tuple[str, str, int]]  # word, English, misses this term


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def pupil_use(db: Session, pupils: list[Pupil], now: datetime | None = None) -> dict[int, PupilUse]:
    now = now or _now()
    week_ago = now - timedelta(days=7)
    out = {p.id: PupilUse(p) for p in pupils}
    ids = list(out)
    if not ids:
        return out
    for e in db.scalars(select(ReadingEvent).where(ReadingEvent.pupil_id.in_(ids))):
        u = out[e.pupil_id]
        u.seen(e.received_at)
        if e.kind == "open":
            u.reading_seconds += e.seconds
            u.stories_opened.add(e.version_id)
        elif e.kind == "listen":
            u.listening_seconds += e.seconds
        elif e.kind == "finish":
            u.stories_finished.add(e.version_id)
        elif e.kind == "practice":
            u.practice_seconds += e.seconds
    for a in db.scalars(select(PracticeAnswer).where(PracticeAnswer.pupil_id.in_(ids))):
        u = out[a.pupil_id]
        u.seen(a.received_at)
        u.answers += 1
        u.answers_right += a.correct
        u.answers_week += a.received_at >= week_ago
    for s in db.scalars(select(PracticeState).where(PracticeState.pupil_id.in_(ids))):
        u = out[s.pupil_id]
        u.items_practised += 1
        if s.box >= LEARNED_BOX:
            if s.item_id.startswith("shape:"):
                u.letters_learned += 1
            else:
                u.words_learned += 1
    return out


def _access(uses: list[PupilUse], seconds_of) -> list[AccessRow]:
    rows = []
    for sex in SEXES:
        group = [u for u in uses if u.pupil.sex == sex]
        if group or sex != "unrecorded":
            rows.append(AccessRow(sex, len(group), sum(seconds_of(u) for u in group)))
    return rows


def _week_seconds(db: Session, ids: list[int], since: datetime) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    if not ids:
        return out
    rows = db.scalars(
        select(ReadingEvent).where(
            ReadingEvent.pupil_id.in_(ids),
            ReadingEvent.received_at >= since,
            ReadingEvent.kind.in_(("open", "practice")),
        )
    )
    for e in rows:
        out[e.pupil_id] += e.seconds
    return out


def hard_words(
    db: Session, ids: list[int], school_id: int, top: int = 8
) -> list[tuple[str, str, int]]:
    """Practice words this class missed most often (all kinds of item on that word)."""
    if not ids:
        return []
    misses: Counter[str] = Counter()
    rows = db.scalars(
        select(PracticeAnswer).where(
            PracticeAnswer.pupil_id.in_(ids), PracticeAnswer.correct.is_(False)
        )
    )
    for a in rows:
        kind, _, key = a.item_id.partition(":")
        if kind != "shape":
            misses[key] += 1
    words = exercises.pool(db, school_id).words
    return [(words[k].word, words[k].en, n) for k, n in misses.most_common(top) if k in words]


def class_use(db: Session, cls: SchoolClass, now: datetime | None = None) -> ClassUse:
    now = now or _now()
    pupils = sorted((p for p in cls.pupils if p.is_active), key=lambda p: p.display_name)
    uses = pupil_use(db, pupils, now)
    ordered = [uses[p.id] for p in pupils]
    week = _week_seconds(db, list(uses), now - timedelta(days=7))
    return ClassUse(
        school_class=cls,
        pupils=ordered,
        access=_access(ordered, lambda u: u.device_seconds),
        access_week=_access(ordered, lambda u: week[u.pupil.id]),
        hard_words=hard_words(db, list(uses), cls.school_id),
    )


@dataclass
class KindRow:
    kind: str
    answers: int
    right: int


def pupil_detail(db: Session, pupil: Pupil) -> dict:
    use = pupil_use(db, [pupil])[pupil.id]
    answers = list(db.scalars(select(PracticeAnswer).where(PracticeAnswer.pupil_id == pupil.id)))
    by_kind: dict[str, KindRow] = {k: KindRow(k, 0, 0) for k in practice.KINDS}
    for a in answers:
        row = by_kind.get(a.item_id.partition(":")[0])
        if row:
            row.answers += 1
            row.right += a.correct
    states = list(db.scalars(select(PracticeState).where(PracticeState.pupil_id == pupil.id)))
    still_learning = sorted(
        (s for s in states if s.misses and s.box < LEARNED_BOX),
        key=lambda s: -s.misses,
    )[:10]
    words = exercises.pool(db, pupil.school_class.school_id).words

    def label(item_id: str) -> str:
        kind, _, key = item_id.partition(":")
        return key if kind == "shape" else (words[key].word if key in words else key)

    return {
        "use": use,
        "by_kind": [r for r in by_kind.values() if r.answers],
        "still_learning": [
            (label(s.item_id), s.item_id.partition(":")[0], s.misses) for s in still_learning
        ],
    }
