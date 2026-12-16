"""Term reports and the baseline/endline evaluation view.

Everything here is descriptive arithmetic on saved results (counts, medians, changes).
Nothing ranks or labels a child beyond the fixed band each check already has.

Two kinds of export:

- School exports include pupil names. They stay on the school hub.
- District exports leave out names and pupil ids. Groups of fewer than ``MIN_CELL`` pupils
  have their medians left blank, so a small group cannot be picked out.
- The evaluation export for assessors uses a pseudonymous pupil code instead of a name.
"""

from __future__ import annotations

import hashlib
import hmac
import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from mashal.core.models import Pupil, School, SchoolClass
from mashal.security import csvsafe

from . import roster
from .models import EvaluationRound, ReadingCheckResult, ReadingTerm
from .results import median
from .scoring import BAND_FRUSTRATION, BAND_INDEPENDENT, BAND_INSTRUCTIONAL, BANDS

MIN_CELL = 5
SEXES = ("girl", "boy")
SCORED_BANDS = (BAND_INDEPENDENT, BAND_INSTRUCTIONAL, BAND_FRUSTRATION)

# The plan's testing windows (docs/PLAN.md, quarters Q2 to Q4 of year one).
PLAN_ROUNDS = (
    ("baseline", "Baseline (Sep-Nov 2027)", date(2027, 9, 1), date(2027, 11, 30)),
    ("midline", "Mid-point (Dec 2027-Feb 2028)", date(2027, 12, 1), date(2028, 2, 29)),
    ("endline", "Endline (Mar-May 2028)", date(2028, 3, 1), date(2028, 5, 31)),
)


def check_date(r: ReadingCheckResult) -> date:
    """The day of a check, in UTC (SQLite returns naive datetimes, stored as UTC)."""
    dt = r.checked_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).date()


def _results_for_class(db: Session, cls: SchoolClass) -> dict[int, list[ReadingCheckResult]]:
    """Results of the class's current pupils, oldest first, keyed by pupil id."""
    pupil_ids = [p.id for p in roster.list_pupils(db, cls)]
    out: dict[int, list[ReadingCheckResult]] = {pid: [] for pid in pupil_ids}
    if not pupil_ids:
        return out
    stmt = (
        select(ReadingCheckResult)
        .where(ReadingCheckResult.pupil_id.in_(pupil_ids))
        .order_by(ReadingCheckResult.checked_at, ReadingCheckResult.id)
    )
    for r in db.scalars(stmt):
        out[r.pupil_id].append(r)
    return out


# --- term reports ---------------------------------------------------------------------


@dataclass
class PupilTerm:
    pupil: Pupil
    checks: int = 0
    first: ReadingCheckResult | None = None
    latest: ReadingCheckResult | None = None

    @property
    def change(self) -> int | None:
        if self.checks < 2 or self.first is None or self.latest is None:
            return None
        return self.latest.wcpm - self.first.wcpm


@dataclass
class GroupStats:
    pupils: int = 0
    checked: int = 0
    median_first: float | None = None
    median_latest: float | None = None
    with_change: int = 0
    median_change: float | None = None
    band_counts: dict[str, int] = field(default_factory=lambda: {b: 0 for b in BANDS})


def group_stats(rows: list[PupilTerm]) -> GroupStats:
    s = GroupStats(pupils=len(rows))
    checked = [r for r in rows if r.latest is not None]
    s.checked = len(checked)
    s.median_first = median([r.first.wcpm for r in checked if r.first])
    s.median_latest = median([r.latest.wcpm for r in checked if r.latest])
    changes = [r.change for r in checked if r.change is not None]
    s.with_change = len(changes)
    s.median_change = median(changes)
    for r in checked:
        if r.latest:
            s.band_counts[r.latest.band] += 1
    return s


@dataclass
class ClassTerm:
    cls: SchoolClass
    rows: list[PupilTerm]
    stats: GroupStats
    by_sex: dict[str, GroupStats]


def class_term(db: Session, cls: SchoolClass, term: ReadingTerm) -> ClassTerm:
    by_pupil = _results_for_class(db, cls)
    rows = []
    for p in roster.list_pupils(db, cls):
        rs = [r for r in by_pupil[p.id] if term.starts_on <= check_date(r) <= term.ends_on]
        rows.append(PupilTerm(p, len(rs), rs[0] if rs else None, rs[-1] if rs else None))
    by_sex = {sex: group_stats([r for r in rows if r.pupil.sex == sex]) for sex in SEXES}
    return ClassTerm(cls, rows, group_stats(rows), by_sex)


def school_term(db: Session, teacher, term: ReadingTerm) -> list[ClassTerm]:
    return [class_term(db, c, term) for c in roster.list_classes(db, teacher)]


def _fmt(v: float | None) -> str:
    return "" if v is None else f"{v:g}"


def school_csv(school: School, term: ReadingTerm, classes: list[ClassTerm]) -> str:
    """One row per pupil, with names. For use in the school only."""
    buf = io.StringIO()
    w = csvsafe.writer(buf)
    w.writerow(
        [
            "school",
            "term",
            "class",
            "grade",
            "pupil",
            "sex",
            "checks_in_term",
            "first_date",
            "first_wcpm",
            "latest_date",
            "latest_wcpm",
            "change_wcpm",
            "latest_accuracy_pct",
            "latest_band",
            "rules_version",
        ]
    )
    for ct in classes:
        for r in ct.rows:
            w.writerow(
                [
                    school.name,
                    term.name,
                    ct.cls.name,
                    ct.cls.grade,
                    r.pupil.display_name,
                    r.pupil.sex,
                    r.checks,
                    check_date(r.first).isoformat() if r.first else "",
                    r.first.wcpm if r.first else "",
                    check_date(r.latest).isoformat() if r.latest else "",
                    r.latest.wcpm if r.latest else "",
                    "" if r.change is None else r.change,
                    "" if not r.latest or r.latest.accuracy_pct is None else r.latest.accuracy_pct,
                    r.latest.band if r.latest else "",
                    r.latest.rules_version if r.latest else "",
                ]
            )
    return buf.getvalue()


def _suppress(v: float | None, n: int) -> str:
    return _fmt(v) if n >= MIN_CELL else ""


def district_csv(school: School, term: ReadingTerm, classes: list[ClassTerm]) -> str:
    """One row per class and group (all, girls, boys). No names or ids.

    Medians are left blank where fewer than MIN_CELL pupils were checked.
    """
    buf = io.StringIO()
    w = csvsafe.writer(buf)
    w.writerow(
        [
            "district",
            "school",
            "term",
            "term_start",
            "term_end",
            "class",
            "grade",
            "group",
            "pupils",
            "checked",
            "median_first_wcpm",
            "median_latest_wcpm",
            "pupils_with_change",
            "median_change_wcpm",
            *[f"latest_{b}" for b in SCORED_BANDS],
            "min_cell",
        ]
    )
    for ct in classes:
        groups = [("all", ct.stats)] + [(sex, ct.by_sex[sex]) for sex in SEXES]
        for name, s in groups:
            w.writerow(
                [
                    school.district,
                    school.name,
                    term.name,
                    term.starts_on.isoformat(),
                    term.ends_on.isoformat(),
                    ct.cls.name,
                    ct.cls.grade,
                    name,
                    s.pupils,
                    s.checked,
                    _suppress(s.median_first, s.checked),
                    _suppress(s.median_latest, s.checked),
                    s.with_change,
                    _suppress(s.median_change, s.with_change),
                    *[s.band_counts[b] for b in SCORED_BANDS],
                    MIN_CELL,
                ]
            )
    return buf.getvalue()


# --- evaluation (baseline / mid-point / endline) ----------------------------------------


def open_rounds(db: Session, school_id: int, on: date) -> list[EvaluationRound]:
    stmt = (
        select(EvaluationRound)
        .where(
            EvaluationRound.school_id == school_id,
            EvaluationRound.starts_on <= on,
            EvaluationRound.ends_on >= on,
        )
        .order_by(EvaluationRound.starts_on)
    )
    return list(db.scalars(stmt))


def rounds(db: Session, school_id: int, kind: str | None = None) -> list[EvaluationRound]:
    stmt = select(EvaluationRound).where(EvaluationRound.school_id == school_id)
    if kind:
        stmt = stmt.where(EvaluationRound.kind == kind)
    return list(db.scalars(stmt.order_by(EvaluationRound.starts_on)))


def add_plan_rounds(db: Session, school_id: int) -> int:
    """Add the plan's three windows, skipping any kind the school already has."""
    have = {r.kind for r in rounds(db, school_id)}
    added = 0
    for kind, name, start, end in PLAN_ROUNDS:
        if kind not in have:
            db.add(
                EvaluationRound(
                    school_id=school_id, kind=kind, name=name, starts_on=start, ends_on=end
                )
            )
            added += 1
    db.commit()
    return added


def round_result(rs: Iterable[ReadingCheckResult], rnd: EvaluationRound | None):
    """The pupil's check for a round: the latest one saved under that round."""
    if rnd is None:
        return None
    picked = [r for r in rs if r.round_id == rnd.id]
    return picked[-1] if picked else None


@dataclass
class EvalRow:
    pupil: Pupil
    baseline: ReadingCheckResult | None
    midline: ReadingCheckResult | None
    endline: ReadingCheckResult | None

    @property
    def change(self) -> int | None:
        if self.baseline is None or self.endline is None:
            return None
        return self.endline.wcpm - self.baseline.wcpm


@dataclass
class EvalStats:
    pupils: int
    with_baseline: int
    with_endline: int
    with_both: int
    median_baseline: float | None
    median_endline: float | None
    median_change: float | None
    mean_change: float | None
    # transitions[baseline_band][endline_band] for pupils with both
    transitions: dict[str, dict[str, int]]


def eval_stats(rows: list[EvalRow]) -> EvalStats:
    both = [r for r in rows if r.change is not None]
    changes = [r.change for r in both if r.change is not None]
    transitions = {a: {b: 0 for b in BANDS} for a in BANDS}
    for r in both:
        if r.baseline and r.endline:
            transitions[r.baseline.band][r.endline.band] += 1
    return EvalStats(
        pupils=len(rows),
        with_baseline=sum(1 for r in rows if r.baseline),
        with_endline=sum(1 for r in rows if r.endline),
        with_both=len(both),
        median_baseline=median([r.baseline.wcpm for r in both if r.baseline]),
        median_endline=median([r.endline.wcpm for r in both if r.endline]),
        median_change=median(changes),
        mean_change=round(sum(changes) / len(changes), 1) if changes else None,
        transitions=transitions,
    )


@dataclass
class ClassEval:
    cls: SchoolClass
    rows: list[EvalRow]
    stats: EvalStats
    by_sex: dict[str, EvalStats]


def class_eval(
    db: Session,
    cls: SchoolClass,
    baseline: EvaluationRound | None,
    midline: EvaluationRound | None,
    endline: EvaluationRound | None,
) -> ClassEval:
    by_pupil = _results_for_class(db, cls)
    rows = [
        EvalRow(
            p,
            round_result(by_pupil[p.id], baseline),
            round_result(by_pupil[p.id], midline),
            round_result(by_pupil[p.id], endline),
        )
        for p in roster.list_pupils(db, cls)
    ]
    by_sex = {sex: eval_stats([r for r in rows if r.pupil.sex == sex]) for sex in SEXES}
    return ClassEval(cls, rows, eval_stats(rows), by_sex)


def pupil_code(secret: bytes, pupil_id: int) -> str:
    """A stable pseudonym for assessors. Only the hub that holds the secret can link it back."""
    digest = hmac.new(secret, f"pupil:{pupil_id}".encode(), hashlib.sha256).hexdigest()
    return "P" + digest[:10].upper()


def evaluation_csv(
    secret: bytes, school: School, classes: list[ClassEval], rounds_: list[EvaluationRound]
) -> str:
    """Long format, one row per pupil and round, with pseudonymous codes and no names."""
    by_id = {r.id: r for r in rounds_}
    buf = io.StringIO()
    w = csvsafe.writer(buf)
    w.writerow(
        [
            "district",
            "school",
            "class",
            "grade",
            "pupil_code",
            "sex",
            "round",
            "date",
            "wcpm",
            "accuracy_pct",
            "band",
            "words_attempted",
            "errors",
            "seconds",
            "passage_version_id",
            "rules_version",
        ]
    )
    for ce in classes:
        for row in ce.rows:
            code = pupil_code(secret, row.pupil.id)
            for r in (row.baseline, row.midline, row.endline):
                if r is None:
                    continue
                w.writerow(
                    [
                        school.district,
                        school.name,
                        ce.cls.name,
                        ce.cls.grade,
                        code,
                        row.pupil.sex,
                        by_id[r.round_id].kind if r.round_id in by_id else "",
                        check_date(r).isoformat(),
                        r.wcpm,
                        "" if r.accuracy_pct is None else r.accuracy_pct,
                        r.band,
                        r.words_attempted,
                        r.errors,
                        r.seconds,
                        r.passage_version_id,
                        r.rules_version,
                    ]
                )
    return buf.getvalue()


def today() -> date:
    return datetime.now(UTC).date()
