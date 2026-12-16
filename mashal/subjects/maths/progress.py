"""Progress per pupil and per class, by fixed rules: "maths-mastery-1". No AI.

For each skill, look at the pupil's most recent answers on it (practice and diagnostic
quizzes together, at most LAST answers):

- no answers: ``not_started``
- fewer than MIN_ANSWERS answers: ``started``
- otherwise, with c right out of n:  ``secure`` if c/n >= 80%, ``developing`` if c/n >= 50%,
  else ``needs_help``. Compared in whole numbers (10*c >= 8*n), so there is no rounding.

The levels describe the pupil's recent work on one skill. They are for the teacher's
planning; they are never shown as a ranking of children.
"""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.subjects.maths import curriculum
from mashal.subjects.maths.models import MathsAnswer, MathsDiagnostic

RULES = "maths-mastery-1"
LAST = 10
MIN_ANSWERS = 5
LEVELS = ("not_started", "started", "needs_help", "developing", "secure")


def level(results: list[bool]) -> str:
    """The level for a skill from the pupil's answers on it, most recent last."""
    recent = results[-LAST:]
    n, c = len(recent), sum(recent)
    if n == 0:
        return "not_started"
    if n < MIN_ANSWERS:
        return "started"
    if 10 * c >= 8 * n:
        return "secure"
    if 10 * c >= 5 * n:
        return "developing"
    return "needs_help"


@dataclass(frozen=True)
class SkillProgress:
    skill: curriculum.Skill
    level: str
    right: int
    answered: int


def _answers(db: Session, pupil_ids: list[int]) -> dict[int, dict[str, list[bool]]]:
    out: dict[int, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    if not pupil_ids:
        return out
    rows = db.execute(
        select(MathsAnswer.pupil_id, MathsAnswer.skill, MathsAnswer.correct)
        .where(MathsAnswer.pupil_id.in_(pupil_ids))
        .order_by(MathsAnswer.id)
    )
    for pid, skill, ok in rows:
        out[pid][skill].append(bool(ok))
    return out


def for_pupil(db: Session, pupil_id: int, grade: int) -> list[SkillProgress]:
    answers = _answers(db, [pupil_id]).get(pupil_id, {})
    out = []
    for s in curriculum.skills_for(grade):
        res = answers.get(s.key, [])
        recent = res[-LAST:]
        out.append(SkillProgress(s, level(res), sum(recent), len(recent)))
    return out


def for_class(db: Session, pupil_ids: list[int], grade: int) -> dict[int, dict[str, str]]:
    """pupil id -> skill key -> level, for every skill of the grade."""
    answers = _answers(db, pupil_ids)
    return {
        pid: {
            s.key: level(answers.get(pid, {}).get(s.key, [])) for s in curriculum.skills_for(grade)
        }
        for pid in pupil_ids
    }


def strand_summary(levels: dict[str, str], grade: int) -> dict[str, tuple[int, int]]:
    """strand -> (skills secure, skills in the strand) for one pupil."""
    out = {}
    for strand in curriculum.strands_for(grade):
        keys = [s.key for s in curriculum.skills_for(grade, strand)]
        out[strand] = (sum(levels.get(k) == "secure" for k in keys), len(keys))
    return out


def latest_diagnostic(db: Session, pupil_id: int) -> MathsDiagnostic | None:
    return db.scalars(
        select(MathsDiagnostic)
        .where(MathsDiagnostic.pupil_id == pupil_id)
        .order_by(MathsDiagnostic.id.desc())
        .limit(1)
    ).first()
