"""The money path: a track of money stories for financial inclusion, in a fixed order.

Each step is one everyday money idea (content/money_track.json): needs and wants, prices and
change, saving, earning, planning, keeping records, borrowing, keeping money safe. A step is
taught by the published money stories with that topic. Bundled sample stories carry their
topic (``data.money_topic``); a teacher can put any published money story on a step, or take
it off, at /library/teacher/money. That choice is a teaching decision, not a change to the
story, so it needs no new version.

A pupil has done a step when they have finished one of its stories (a "finish" reading
event on any version of it). Nothing is locked: the path suggests an order, pupils may read
in any order, and nothing here is a score or ranks a child.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.content_models import ContentItem, ContentVersion
from mashal.core.models import Pupil, SchoolClass, Teacher
from mashal.library import content, language
from mashal.library.models import MoneyTopic, ReadingEvent

SEXES = ("girl", "boy", "unrecorded")


@dataclass(frozen=True)
class Step:
    number: int
    topic: str
    title: str
    title_en: str
    skill_en: str


def track_version() -> str:
    return content.money_track()["version"]


def steps() -> list[Step]:
    return [
        Step(i, s["topic"], s["title"], s["title_en"], s["skill_en"])
        for i, s in enumerate(content.money_track()["steps"], 1)
    ]


def topics() -> set[str]:
    return {s.topic for s in steps()}


def published_money(db: Session, school_id: int) -> list[ContentVersion]:
    """Published money stories for the school, minus any a Pashto checker said need a fix."""
    versions = wf.published(db, school_id=school_id, kind="money_story")
    states = language.version_states(db, versions)
    return [v for v in versions if states[v.id] != "needs_fix"]


def topic_overrides(db: Session, school_id: int) -> dict[int, str | None]:
    rows = db.scalars(select(MoneyTopic).where(MoneyTopic.school_id == school_id))
    return {r.item_id: r.topic for r in rows}


def topic_of(v: ContentVersion, overrides: dict[int, str | None]) -> str | None:
    if v.item_id in overrides:
        return overrides[v.item_id]
    t = (v.data or {}).get("money_topic")
    return t if t in topics() else None


@dataclass
class PathStep:
    step: Step
    stories: list[ContentVersion] = field(default_factory=list)
    done: bool = False
    is_next: bool = False


def finished_items(db: Session, pupil_ids: list[int]) -> dict[int, set[int]]:
    """Content item ids each pupil has finished reading (any version)."""
    out: dict[int, set[int]] = defaultdict(set)
    if not pupil_ids:
        return out
    rows = db.execute(
        select(ReadingEvent.pupil_id, ContentVersion.item_id)
        .join(ContentVersion, ContentVersion.id == ReadingEvent.version_id)
        .where(ReadingEvent.pupil_id.in_(pupil_ids), ReadingEvent.kind == "finish")
    )
    for pupil_id, item_id in rows:
        out[pupil_id].add(item_id)
    return out


def path(db: Session, school_id: int, pupil: Pupil | None = None) -> list[PathStep]:
    """The steps that have at least one published story, in order. With a pupil, which steps
    they have done and which is next (the first not done)."""
    overrides = topic_overrides(db, school_id)
    by_topic: dict[str, list[ContentVersion]] = defaultdict(list)
    for v in published_money(db, school_id):
        if (t := topic_of(v, overrides)) is not None:
            by_topic[t].append(v)
    grade = pupil.school_class.grade if pupil is not None else None
    out = []
    for s in steps():
        stories = sorted(by_topic.get(s.topic, []), key=lambda v: (v.item.grade != grade, v.id))
        if stories:
            out.append(PathStep(s, stories))
    if pupil is not None:
        done = finished_items(db, [pupil.id])[pupil.id]
        for ps in out:
            ps.done = any(v.item_id in done for v in ps.stories)
        nxt = next((ps for ps in out if not ps.done), None)
        if nxt is not None:
            nxt.is_next = True
    return out


def step_of(db: Session, school_id: int, v: ContentVersion) -> Step | None:
    """The step a money story is on, for the reader's "money path" link."""
    if v.item.kind != "money_story":
        return None
    t = topic_of(v, topic_overrides(db, school_id))
    return next((s for s in steps() if s.topic == t), None)


def set_topic(db: Session, teacher: Teacher, item: ContentItem, topic: str | None) -> None:
    """Put a money story on a step (or None: take it off the path) for the teacher's school."""
    if item.kind != "money_story":
        raise ValueError("only money stories go on the money path")
    if item.school_id not in (None, teacher.school_id):
        raise PermissionError("this story belongs to another school")
    if topic is not None and topic not in topics():
        raise ValueError(f"unknown step {topic!r}")
    row = db.get(MoneyTopic, (teacher.school_id, item.id))
    if row is None:
        row = MoneyTopic(school_id=teacher.school_id, item_id=item.id)
        db.add(row)
    row.topic = topic
    row.set_by_teacher_id = teacher.id
    row.set_at = datetime.now(UTC).replace(tzinfo=None)
    db.flush()


@dataclass
class StepUse:
    step: Step
    done: dict[str, int]  # per sex: pupils who finished a story on this step
    of: dict[str, int]  # per sex: pupils in the class


def class_steps(db: Session, cls: SchoolClass) -> list[StepUse]:
    """For a class: how many girls and boys have done each step. Counts only, no names."""
    pupils = [p for p in cls.pupils if p.is_active]
    finished = finished_items(db, [p.id for p in pupils])
    of = {sex: sum(1 for p in pupils if p.sex == sex) for sex in SEXES}
    out = []
    for ps in path(db, cls.school_id):
        items = {v.item_id for v in ps.stories}
        done = {
            sex: sum(1 for p in pupils if p.sex == sex and finished[p.id] & items) for sex in SEXES
        }
        out.append(StepUse(ps.step, done, of))
    return out
