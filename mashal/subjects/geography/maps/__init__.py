"""The offline maps and the fixed rules that check a lesson's map ("geo-lesson-1") and mark a
pupil's map taps ("geo-map-1").

A map is an SVG file with no words in it. Each tappable feature carries ``data-key``; a lesson
names the features it teaches in ``data["map"]["hotspots"]`` as ``{key: {"name", "fact"}}``, so
every word a pupil sees on a map has been through teacher approval.

Maps marked ``sensitive`` in maps.json show borders (Pakistan, Khyber Pakhtunkhwa). A lesson
that uses one must carry ``"sensitive_border"`` in ``data["review_flags"]`` and at least one
note in ``data["map"]["notes"]``, and must name every key in the map's ``required_keys`` (the
disputed area of Jammu and Kashmir, so it is never shown without its official note).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from mashal.web import STATIC_DIR

LESSON_RULES = "geo-lesson-1"
MAP_RULES = "geo-map-1"
MAPS_DIR = STATIC_DIR / "subjects" / "geography" / "maps"
REGISTRY = Path(__file__).with_name("maps.json")
_KEY = re.compile(r'data-key="([a-z0-9-]+)"')


class MapError(ValueError):
    pass


@dataclass(frozen=True)
class MapSpec:
    id: str
    file: str
    sensitive: bool
    required_keys: tuple[str, ...]
    source: str

    @property
    def url(self) -> str:
        return f"/static/subjects/geography/maps/{self.file}"

    def svg(self) -> str:
        return svg_text(self.file)

    def keys(self) -> frozenset[str]:
        return svg_keys(self.file)


@cache
def maps() -> dict[str, MapSpec]:
    raw = json.loads(REGISTRY.read_text(encoding="utf-8"))["maps"]
    return {
        k: MapSpec(
            id=k,
            file=v["file"],
            sensitive=bool(v.get("sensitive")),
            required_keys=tuple(v.get("required_keys", ())),
            source=v.get("source", ""),
        )
        for k, v in raw.items()
    }


@cache
def svg_text(file: str) -> str:
    return (MAPS_DIR / file).read_text(encoding="utf-8")


@cache
def svg_keys(file: str) -> frozenset[str]:
    return frozenset(_KEY.findall(svg_text(file)))


def map_of(data: dict[str, Any] | None) -> dict[str, Any] | None:
    m = (data or {}).get("map")
    return m if isinstance(m, dict) else None


def needs_border_review(data: dict[str, Any] | None) -> bool:
    """True if a teacher must check borders before approving: flagged, or on a sensitive map."""
    if "sensitive_border" in ((data or {}).get("review_flags") or []):
        return True
    m = map_of(data)
    spec = maps().get(m.get("id")) if m else None
    return bool(spec and spec.sensitive)


def check_lesson(data: dict[str, Any] | None) -> list[str]:
    """Problems with a lesson's map, by the fixed rules geo-lesson-1. Empty means fine."""
    data = data or {}
    m = map_of(data)
    problems: list[str] = []
    if m is None:
        if data.get("map_questions"):
            problems.append("map_questions without a map")
        return problems
    spec = maps().get(m.get("id"))
    if spec is None:
        return [f"unknown map {m.get('id')!r}"]
    hotspots = m.get("hotspots") or {}
    if not isinstance(hotspots, dict) or not hotspots:
        problems.append("a map needs at least one hotspot")
        hotspots = {}
    keys = spec.keys()
    for key, h in hotspots.items():
        if key not in keys:
            problems.append(f"hotspot {key!r} is not on the {spec.id} map")
        if not isinstance(h, dict) or not str(h.get("name", "")).strip():
            problems.append(f"hotspot {key!r} has no name")
        elif not str(h.get("fact", "")).strip():
            problems.append(f"hotspot {key!r} has no fact")
    if spec.sensitive:
        if "sensitive_border" not in (data.get("review_flags") or []):
            problems.append(f"the {spec.id} map shows borders: add review flag sensitive_border")
        if not [n for n in m.get("notes") or [] if str(n).strip()]:
            problems.append(f"the {spec.id} map shows borders: add the official map note")
        for key in spec.required_keys:
            if key not in hotspots:
                problems.append(f"the {spec.id} map must name {key!r}")
    for i, q in enumerate(data.get("map_questions") or []):
        if not str(q.get("prompt", "")).strip():
            problems.append(f"map question {i + 1} has no prompt")
        if q.get("answer") not in hotspots:
            problems.append(f"map question {i + 1}: answer {q.get('answer')!r} is not a hotspot")
    return problems


@dataclass(frozen=True)
class MapMarks:
    method: str
    right: list[bool]

    @property
    def score(self) -> int:
        return sum(self.right)

    @property
    def total(self) -> int:
        return len(self.right)


def mark_taps(questions: list[dict[str, Any]], taps: list[str]) -> MapMarks:
    """Fixed rules geo-map-1: a tap is right if it is exactly the answer's feature key."""
    taps = list(taps) + [""] * (len(questions) - len(taps))
    right = [str(t).strip() == str(q.get("answer")) for q, t in zip(questions, taps, strict=False)]
    return MapMarks(MAP_RULES, right)
