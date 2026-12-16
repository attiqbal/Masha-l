"""District sync: carry anonymised, class-level results from a school hub to the district hub
on a USB stick. No pupil names, ids or single results ever leave the school.

At the school:
    mashal-ops sync export [--to USB] [--from 2027-09-01] [--until 2028-03-31]
        writes mashal-sync-<hub>-<date>.json, signed with this hub's own key
    mashal-ops sync key
        prints this hub's public key; the district registers it once

At the district hub:
    mashal-ops sync import FILE... [--trust-new]
        checks each file's signature against registered school hubs, keeps the newest per hub
    mashal-ops sync report --out district.csv
        one row per school and class

What a file holds, per class: pupils on roll by sex; how many were checked; band counts and
median words correct per minute (first and latest check in the period, and latest by sex);
reading-device minutes by sex (to check equal access for girls and boys); practice answers.
Per school: how much content is published, and how many AI drafts were made and published.

Small numbers can point to a child, so every count from 1 to 4 is written as "<5", and a
median is left out when fewer than 5 pupils are behind it.
"""

from __future__ import annotations

import json
import os
import socket
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from statistics import median
from typing import Any

from mashal.security import csvsafe

from . import ed25519
from .config import OpsError, Paths, now

FORMAT = 1
KIND = "mashal-district-sync"
MIN_CELL = 5
SEXES = ("girl", "boy", "unrecorded")


# --- keys ------------------------------------------------------------------------------------


def _sync_dir(p: Paths) -> Path:
    return p.home / "sync"


def hub_key(p: Paths) -> tuple[bytes, bytes]:
    """This hub's signing key for sync files, made on first use. (secret, public)"""
    d = _sync_dir(p)
    key = d / "hub.key"
    if not key.exists():
        d.mkdir(parents=True, exist_ok=True)
        secret = ed25519.generate_secret()
        fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secret.hex() + "\n")
        (d / "hub.pub").write_text(ed25519.public_key(secret).hex() + "\n")
    secret = bytes.fromhex(key.read_text().strip())
    return secret, ed25519.public_key(secret)


def short_fingerprint(public: bytes) -> str:
    import hashlib

    h = hashlib.sha256(public).hexdigest().upper()[:16]
    return " ".join(h[i : i + 4] for i in range(0, 16, 4))


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


# --- small-number protection -------------------------------------------------------------------


def cell(n: int) -> int | str:
    return n if n == 0 or n >= MIN_CELL else f"<{MIN_CELL}"


def safe_median(values: list[float]) -> float | None:
    return round(float(median(values)), 1) if len(values) >= MIN_CELL else None


# --- export (school hub) ----------------------------------------------------------------------


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return (
        datetime.combine(start, time.min, tzinfo=UTC),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC),
    )


def _naive(t: datetime) -> datetime:
    return t.astimezone(UTC).replace(tzinfo=None)


def collect(db: Any, start: date, end: date) -> dict[str, Any]:
    """The anonymised summary for one school hub. `db` is a SQLAlchemy session."""
    from sqlalchemy import func, select

    from mashal.core.content_models import ContentItem, ContentVersion
    from mashal.core.models import Pupil, School, SchoolClass
    from mashal.library.models import PracticeAnswer, ReadingEvent
    from mashal.reading_check.models import ReadingCheckResult

    lo, hi = _bounds(start, end)
    schools = list(db.scalars(select(School).order_by(School.id)))
    if len(schools) != 1:
        raise OpsError(f"A school hub should hold one school; this one holds {len(schools)}.")
    school = schools[0]

    classes_out = []
    for cls in db.scalars(
        select(SchoolClass)
        .where(SchoolClass.school_id == school.id, SchoolClass.is_active.is_(True))
        .order_by(SchoolClass.grade, SchoolClass.name)
    ):
        pupils = list(
            db.scalars(select(Pupil).where(Pupil.class_id == cls.id, Pupil.is_active.is_(True)))
        )
        sex_of = {p.id: (p.sex if p.sex in SEXES else "unrecorded") for p in pupils}
        on_roll = {s: sum(1 for v in sex_of.values() if v == s) for s in SEXES}

        checks = list(
            db.scalars(
                select(ReadingCheckResult)
                .where(
                    ReadingCheckResult.class_id == cls.id,
                    ReadingCheckResult.checked_at >= _naive(lo),
                    ReadingCheckResult.checked_at < _naive(hi),
                )
                .order_by(ReadingCheckResult.checked_at, ReadingCheckResult.id)
            )
        )
        first: dict[int, Any] = {}
        last: dict[int, Any] = {}
        for r in checks:
            first.setdefault(r.pupil_id, r)
            last[r.pupil_id] = r
        bands: dict[str, int] = {}
        for r in last.values():
            bands[r.band] = bands.get(r.band, 0) + 1
        latest_by_sex = {
            s: safe_median([r.wcpm for pid, r in last.items() if sex_of.get(pid) == s])
            for s in ("girl", "boy")
        }

        minutes = {s: 0.0 for s in SEXES}
        if pupils:
            rows = db.execute(
                select(ReadingEvent.pupil_id, func.sum(ReadingEvent.seconds))
                .where(
                    ReadingEvent.pupil_id.in_(list(sex_of)),
                    ReadingEvent.received_at >= _naive(lo),
                    ReadingEvent.received_at < _naive(hi),
                )
                .group_by(ReadingEvent.pupil_id)
            )
            for pid, secs in rows:
                minutes[sex_of[pid]] += float(secs or 0) / 60
        answers = correct = 0
        if pupils:
            answers, correct = db.execute(
                select(func.count(), func.coalesce(func.sum(PracticeAnswer.correct), 0)).where(
                    PracticeAnswer.pupil_id.in_(list(sex_of)),
                    PracticeAnswer.received_at >= _naive(lo),
                    PracticeAnswer.received_at < _naive(hi),
                )
            ).one()

        classes_out.append(
            {
                "class": cls.name,
                "grade": cls.grade,
                "on_roll": {s: cell(n) for s, n in on_roll.items()},
                "reading_checks": {
                    "pupils_checked": cell(len(last)),
                    "checks": cell(len(checks)),
                    "rules_versions": sorted({r.rules_version for r in checks}),
                    "bands_latest": {b: cell(n) for b, n in sorted(bands.items())},
                    "median_wcpm_first": safe_median([r.wcpm for r in first.values()]),
                    "median_wcpm_latest": safe_median([r.wcpm for r in last.values()]),
                    "median_wcpm_latest_by_sex": latest_by_sex,
                },
                # Minutes only where the group is big enough not to point at one child.
                "device_minutes": {
                    s: round(minutes[s]) if on_roll[s] >= MIN_CELL else None for s in SEXES
                },
                "practice": {
                    "answers": cell(int(answers)),
                    "share_correct": round(int(correct) / int(answers), 2)
                    if int(answers) >= MIN_CELL
                    else None,
                },
            }
        )

    published = dict(
        db.execute(
            select(ContentItem.kind, func.count())
            .join(ContentVersion)
            .where(ContentVersion.status == "published")
            .group_by(ContentItem.kind)
        ).all()
    )
    ai_made = db.scalar(select(func.count()).where(ContentVersion.ai_drafted.is_(True)))
    ai_pub = db.scalar(
        select(func.count()).where(
            ContentVersion.ai_drafted.is_(True), ContentVersion.status == "published"
        )
    )
    return {
        "school": {"name": school.name, "district": school.district},
        "classes": classes_out,
        "content": {
            "published_by_kind": {k: int(v) for k, v in sorted(published.items())},
            "ai_drafts_made": int(ai_made or 0),
            "ai_drafts_published": int(ai_pub or 0),
        },
    }


def export(p: Paths, db: Any, dest: Path, start: date, end: date, hub: str | None = None) -> Path:
    if start > end:
        raise OpsError("The start date is after the end date.")
    secret, public = hub_key(p)
    hub = hub or socket.gethostname().split(".")[0]
    payload = {
        "format": FORMAT,
        "kind": KIND,
        "hub": hub,
        "period": {"from": start.isoformat(), "until": end.isoformat()},
        "generated": now().isoformat(timespec="seconds"),
        "min_cell": MIN_CELL,
        **collect(db, start, end),
    }
    envelope = {
        "payload": payload,
        "signature": {"key": public.hex(), "sig": ed25519.sign(secret, _canonical(payload)).hex()},
    }
    dest = Path(dest)
    if not dest.is_dir():
        raise OpsError(f"{dest} is not a folder. Is the USB stick plugged in?")
    out = dest / f"mashal-sync-{hub}-{end.isoformat()}.json"
    tmp = out.with_name(out.name + ".part")
    tmp.write_text(json.dumps(envelope, indent=2, ensure_ascii=False))
    tmp.replace(out)
    return out


# --- import and report (district hub) -------------------------------------------------------


def _hubs_dir(p: Paths) -> Path:
    return _sync_dir(p) / "hubs"


def _inbox(p: Paths) -> Path:
    return p.data / "sync" / "inbox"


def trusted_hubs(p: Paths) -> dict[str, str]:
    d = _hubs_dir(p)
    if not d.is_dir():
        return {}
    return {f.read_text().strip(): f.stem for f in sorted(d.glob("*.pub"))}


def read_file(p: Paths, file: Path, trust_new: bool = False) -> dict:
    try:
        raw = Path(file).read_bytes()
    except OSError as exc:
        raise OpsError(f"{Path(file).name} is not a sync file.") from exc
    return check_bytes(p, Path(file).name, raw, trust_new)


def check_bytes(p: Paths, shown: str, raw: bytes, trust_new: bool = False) -> dict:
    """Check one sync file's bytes. The caller stores these same bytes, never a second read of
    the file, so a stick cannot show one file to the check and hand over another."""
    file = Path(shown)
    try:
        env = json.loads(raw)
        payload, sig = env["payload"], env["signature"]
        key = bytes.fromhex(sig["key"])
        signature = bytes.fromhex(sig["sig"])
        if not isinstance(payload, dict):
            raise TypeError("payload")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise OpsError(f"{Path(file).name} is not a sync file.") from exc
    if payload.get("kind") != KIND or payload.get("format") != FORMAT:
        raise OpsError(f"{Path(file).name} is not a Masha'l sync file of format {FORMAT}.")
    if not ed25519.verify(key, _canonical(payload), signature):
        raise OpsError(f"{Path(file).name}: the signature is wrong. It was changed after export.")
    hubs = trusted_hubs(p)
    name = str(payload.get("hub", ""))
    if sig["key"] not in hubs:
        if not trust_new:
            raise OpsError(
                f"{Path(file).name} comes from hub {name!r}, which is not registered "
                f"(key {short_fingerprint(key)}). Check that key with the school, then import "
                "again with --trust-new."
            )
        if not name.replace("-", "").replace("_", "").isalnum():
            raise OpsError(f"Bad hub name {name!r}.")
        _hubs_dir(p).mkdir(parents=True, exist_ok=True)
        (_hubs_dir(p) / f"{name}.pub").write_text(sig["key"] + "\n")
    elif hubs[sig["key"]] != name:
        raise OpsError(
            f"{Path(file).name} says it is from {name!r}, but its key is registered "
            f"to {hubs[sig['key']]!r}."
        )
    return payload


def import_files(p: Paths, files: list[Path], trust_new: bool = False) -> list[dict]:
    inbox = _inbox(p)
    inbox.mkdir(parents=True, exist_ok=True)
    done = []
    for f in files:
        try:
            raw = Path(f).read_bytes()
        except OSError as exc:
            raise OpsError(f"{Path(f).name} is not a sync file.") from exc
        payload = check_bytes(p, Path(f).name, raw, trust_new)
        target = inbox / f"{payload['hub']}.json"
        if target.exists():
            old = json.loads(target.read_text())["payload"]
            if (old["period"]["until"], old["generated"]) > (
                payload["period"]["until"],
                payload["generated"],
            ):
                continue  # an older file than the one already held
        target.write_bytes(raw)
        done.append(payload)
    return done


REPORT_FIELDS = [
    "hub",
    "school",
    "district",
    "period_from",
    "period_until",
    "class",
    "grade",
    "girls_on_roll",
    "boys_on_roll",
    "pupils_checked",
    "median_wcpm_first",
    "median_wcpm_latest",
    "median_wcpm_latest_girls",
    "median_wcpm_latest_boys",
    "device_minutes_girls",
    "device_minutes_boys",
    "practice_answers",
    "practice_share_correct",
]


def report(p: Paths, out: Path) -> int:
    rows = []
    for f in sorted(_inbox(p).glob("*.json")):
        payload = json.loads(f.read_text())["payload"]
        for c in payload["classes"]:
            rc = c["reading_checks"]
            rows.append(
                {
                    "hub": payload["hub"],
                    "school": payload["school"]["name"],
                    "district": payload["school"]["district"],
                    "period_from": payload["period"]["from"],
                    "period_until": payload["period"]["until"],
                    "class": c["class"],
                    "grade": c["grade"],
                    "girls_on_roll": c["on_roll"]["girl"],
                    "boys_on_roll": c["on_roll"]["boy"],
                    "pupils_checked": rc["pupils_checked"],
                    "median_wcpm_first": rc["median_wcpm_first"],
                    "median_wcpm_latest": rc["median_wcpm_latest"],
                    "median_wcpm_latest_girls": rc["median_wcpm_latest_by_sex"].get("girl"),
                    "median_wcpm_latest_boys": rc["median_wcpm_latest_by_sex"].get("boy"),
                    "device_minutes_girls": c["device_minutes"].get("girl"),
                    "device_minutes_boys": c["device_minutes"].get("boy"),
                    "practice_answers": c["practice"]["answers"],
                    "practice_share_correct": c["practice"]["share_correct"],
                }
            )
    with Path(out).open("w", newline="", encoding="utf-8") as fh:
        w = csvsafe.DictWriter(fh, fieldnames=REPORT_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if v is None else v for k, v in r.items()})
    return len(rows)
