"""The district dashboard: what the signed USB sync files from school hubs add up to.

The district hub keeps the newest file from each registered school hub in its sync inbox
(see sync.py and docs/operations/DISTRICT_SYNC.md). This module reads that inbox, checks every
file's signature again, and turns the files into the numbers the district page shows.

Every number here comes from class-level totals that the schools already protected: counts from
1 to 4 arrive as "<5", and small-group medians arrive blank. Adding cells up must not undo that,
so a total that includes a "<5" cell is shown as a range ("12 to 18"), never as one number.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

from . import sync
from .config import OpsError, Paths, now

STALE_DAYS = 120  # about one school term
EQUAL_ACCESS_RATIO = 0.8  # girls' minutes per girl below 80% of boys' per boy is flagged


# --- ranges for totals that include "<5" cells -----------------------------------------------


@dataclass(frozen=True)
class Span:
    low: int = 0
    high: int = 0

    def __add__(self, other: Span) -> Span:
        return Span(self.low + other.low, self.high + other.high)

    @classmethod
    def of(cls, value: Any) -> Span:
        if isinstance(value, int) and not isinstance(value, bool):
            return cls(value, value)
        if value == f"<{sync.MIN_CELL}":
            return cls(1, sync.MIN_CELL - 1)
        return cls()

    @property
    def exact(self) -> bool:
        return self.low == self.high

    def __str__(self) -> str:
        return str(self.low) if self.exact else f"{self.low} to {self.high}"


def _num(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


# --- one school file --------------------------------------------------------------------------


@dataclass
class ClassRow:
    hub: str
    school: str
    name: str
    grade: int
    girls: Any
    boys: Any
    checked: Any
    first: float | None
    latest: float | None
    latest_girls: float | None
    latest_boys: float | None
    minutes_girls: float | None
    minutes_boys: float | None
    answers: Any
    share_correct: float | None
    bands: dict[str, Any]

    @property
    def gain(self) -> float | None:
        if self.first is None or self.latest is None:
            return None
        return round(self.latest - self.first, 1)

    @property
    def access_gap(self) -> bool | None:
        """True when girls get clearly fewer device minutes per pupil than boys.

        Only judged when both groups are big enough that the school sent their minutes."""
        g, b = _num(self.girls), _num(self.boys)
        if self.minutes_girls is None or self.minutes_boys is None or not g or not b:
            return None
        per_boy = self.minutes_boys / b
        if per_boy == 0:
            return False
        return (self.minutes_girls / g) < EQUAL_ACCESS_RATIO * per_boy


@dataclass
class SchoolFile:
    hub: str
    school: str
    district: str
    period_from: str
    period_until: str
    generated: str
    classes: list[ClassRow]
    content: dict[str, Any]
    problem: str = ""

    @property
    def age_days(self) -> int | None:
        try:
            return (now().date() - date.fromisoformat(self.period_until)).days
        except ValueError:
            return None

    @property
    def stale(self) -> bool:
        return self.age_days is None or self.age_days > STALE_DAYS


def _class_row(hub: str, school: str, c: dict) -> ClassRow:
    rc = c.get("reading_checks", {})
    by_sex = rc.get("median_wcpm_latest_by_sex", {})
    minutes = c.get("device_minutes", {})
    practice = c.get("practice", {})
    return ClassRow(
        hub=hub,
        school=school,
        name=str(c.get("class", "")),
        grade=int(c.get("grade", 0)),
        girls=c.get("on_roll", {}).get("girl", 0),
        boys=c.get("on_roll", {}).get("boy", 0),
        checked=rc.get("pupils_checked", 0),
        first=_num(rc.get("median_wcpm_first")),
        latest=_num(rc.get("median_wcpm_latest")),
        latest_girls=_num(by_sex.get("girl")),
        latest_boys=_num(by_sex.get("boy")),
        minutes_girls=_num(minutes.get("girl")),
        minutes_boys=_num(minutes.get("boy")),
        answers=practice.get("answers", 0),
        share_correct=_num(practice.get("share_correct")),
        bands=dict(rc.get("bands_latest", {})),
    )


def load(p: Paths) -> list[SchoolFile]:
    """Every school file in the district inbox, signature checked again.

    A file that fails the check is listed with its problem and no numbers, so a changed file
    on the district hub is noticed rather than counted."""
    inbox = sync._inbox(p)
    out: list[SchoolFile] = []
    for f in sorted(inbox.glob("*.json")) if inbox.is_dir() else []:
        try:
            payload = sync.read_file(p, f, trust_new=False)
        except OpsError as exc:
            out.append(SchoolFile(f.stem, "", "", "", "", "", [], {}, problem=str(exc)))
            continue
        hub = str(payload["hub"])
        school = payload.get("school", {})
        name = str(school.get("name", ""))
        out.append(
            SchoolFile(
                hub=hub,
                school=name,
                district=str(school.get("district", "")),
                period_from=str(payload["period"]["from"]),
                period_until=str(payload["period"]["until"]),
                generated=str(payload.get("generated", "")),
                classes=[_class_row(hub, name, c) for c in payload.get("classes", [])],
                content=payload.get("content", {}),
            )
        )
    return out


# --- district totals ---------------------------------------------------------------------------


@dataclass
class GradeTotal:
    grade: int
    classes: int = 0
    girls: Span = field(default_factory=Span)
    boys: Span = field(default_factory=Span)
    checked: Span = field(default_factory=Span)
    bands: dict[str, Span] = field(default_factory=dict)
    class_medians_first: list[float] = field(default_factory=list)
    class_medians_latest: list[float] = field(default_factory=list)
    access_gaps: int = 0
    access_judged: int = 0

    @property
    def median_of_class_first(self) -> float | None:
        v = self.class_medians_first
        return round(float(median(v)), 1) if v else None

    @property
    def median_of_class_latest(self) -> float | None:
        v = self.class_medians_latest
        return round(float(median(v)), 1) if v else None


def grade_totals(files: list[SchoolFile]) -> list[GradeTotal]:
    totals: dict[int, GradeTotal] = {}
    for sf in files:
        for c in sf.classes:
            t = totals.setdefault(c.grade, GradeTotal(c.grade))
            t.classes += 1
            t.girls += Span.of(c.girls)
            t.boys += Span.of(c.boys)
            t.checked += Span.of(c.checked)
            for band, n in c.bands.items():
                t.bands[band] = t.bands.get(band, Span()) + Span.of(n)
            if c.first is not None:
                t.class_medians_first.append(c.first)
            if c.latest is not None:
                t.class_medians_latest.append(c.latest)
            gap = c.access_gap
            if gap is not None:
                t.access_judged += 1
                t.access_gaps += int(gap)
    return [totals[g] for g in sorted(totals)]


def summary(p: Paths) -> dict[str, Any]:
    files = load(p)
    good = [f for f in files if not f.problem]
    bands = sorted({b for f in good for c in f.classes for b in c.bands})
    return {
        "at": now().isoformat(timespec="minutes"),
        "files": files,
        "schools": good,
        "problems": [f for f in files if f.problem],
        "stale": [f for f in good if f.stale],
        "grades": grade_totals(good),
        "bands": bands,
        "rows": sorted(
            (c for f in good for c in f.classes), key=lambda c: (c.grade, c.school, c.name)
        ),
        "trusted": len(sync.trusted_hubs(p)),
    }


# --- what is on a USB stick ---------------------------------------------------------------------


@dataclass
class StickFile:
    path: Path
    hub: str = ""
    period_until: str = ""
    status: str = ""  # "new-data", "already-held", "older", "unregistered", "bad"
    message: str = ""


def scan_sticks(p: Paths, sticks: list[Path]) -> list[StickFile]:
    """Sync files on the plugged-in sticks, each checked without importing anything."""
    held: dict[str, tuple[str, str]] = {}
    inbox = sync._inbox(p)
    for f in sorted(inbox.glob("*.json")) if inbox.is_dir() else []:
        try:
            pl = json.loads(f.read_text())["payload"]
            held[str(pl["hub"])] = (str(pl["period"]["until"]), str(pl["generated"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    found: list[StickFile] = []
    for stick in sticks:
        for f in sorted(stick.glob("mashal-sync-*.json")):
            sf = StickFile(f)
            try:
                payload = sync.read_file(p, f, trust_new=False)
            except OpsError as exc:
                sf.status = "unregistered" if "not registered" in str(exc) else "bad"
                sf.message = str(exc)
                found.append(sf)
                continue
            sf.hub = str(payload["hub"])
            sf.period_until = str(payload["period"]["until"])
            mine = (sf.period_until, str(payload["generated"]))
            if sf.hub not in held:
                sf.status = "new-data"
            elif mine > held[sf.hub]:
                sf.status = "new-data"
            elif mine == held[sf.hub]:
                sf.status = "already-held"
            else:
                sf.status = "older"
            found.append(sf)
    return found


def import_from_sticks(p: Paths, sticks: list[Path]) -> list[dict]:
    """Import every file from registered hubs that is newer than what the district holds.

    Files from hubs that are not registered yet are never imported here: their key has to be
    checked with the school first, at the command line with --trust-new."""
    files = [s.path for s in scan_sticks(p, sticks) if s.status == "new-data"]
    return sync.import_files(p, files, trust_new=False)
