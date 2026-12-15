"""Release gates: an AI feature switches on only after it passed its published test on this
hub, with this model (docs/DESIGN.md, "AI release tests"). Results are kept in
data/state/ai_gates.json and recorded with `python -m mashal.ai gate ...`.

Only practice drafting exists in year one. The other features in the design are listed so the
status page can say plainly that they are not built.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mashal.ai.breaker import SHARED_BREAKER, CircuitBreaker
from mashal.ai.config import AIConfig

PRACTICE_DRAFTING = "practice_drafting"

# Practice drafting: teachers rate at least 100 drafts; at least 70% usable after light edits.
THRESHOLDS = {PRACTICE_DRAFTING: {"min_rated": 100, "min_share_usable": 0.70}}
NOT_BUILT = ("reading_assist", "teacher_questions", "community_questions")


def _file(data_dir: Path) -> Path:
    return Path(data_dir) / "state" / "ai_gates.json"


def _write_json(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False))
    tmp.replace(path)


def load(data_dir: Path) -> dict[str, Any]:
    try:
        return json.loads(_file(data_dir).read_text())
    except (OSError, ValueError):
        return {}


def record(
    data_dir: Path, feature: str, model_label: str, usable: int, rated: int, note: str = ""
) -> dict[str, Any]:
    """Store a release-test result. Passed only if it meets the published threshold."""
    if feature not in THRESHOLDS:
        raise ValueError(f"no release test is defined for {feature!r}")
    if rated < 0 or not 0 <= usable <= rated:
        raise ValueError("usable must be between 0 and the number rated")
    t = THRESHOLDS[feature]
    passed = rated >= t["min_rated"] and usable >= t["min_share_usable"] * rated
    gates = load(data_dir)
    gates[feature] = {
        "passed": passed,
        "model": model_label,
        "usable": usable,
        "rated": rated,
        "note": note,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    _write_json(_file(data_dir), gates)
    return gates[feature]


def passed(data_dir: Path, feature: str, model_label: str) -> bool:
    g = load(data_dir).get(feature) or {}
    return bool(g.get("passed")) and g.get("model") == model_label


def feature_state(
    feature: str, cfg: AIConfig, data_dir: Path, breaker: CircuitBreaker = SHARED_BREAKER
) -> tuple[bool, str]:
    """(on, reason). Reasons: not_built, ai_disabled, no_model, release_test_not_passed,
    paused, trial, on."""
    if feature not in THRESHOLDS:
        return False, "not_built"
    if not cfg.enabled:
        return False, "ai_disabled"
    if cfg.provider == "none":
        return False, "no_model"
    if not passed(data_dir, feature, cfg.model_label) and not cfg.trial:
        return False, "release_test_not_passed"
    if breaker.is_open():
        return False, "paused"
    return True, "on" if passed(data_dir, feature, cfg.model_label) else "trial"


def status(cfg: AIConfig, data_dir: Path, breaker: CircuitBreaker = SHARED_BREAKER) -> dict:
    features = {f: feature_state(f, cfg, data_dir, breaker) for f in (*THRESHOLDS, *NOT_BUILT)}
    return {
        "enabled": cfg.enabled,
        "provider": cfg.provider,
        "model": cfg.model_label if cfg.provider != "none" else None,
        "breaker_open": breaker.is_open(),
        "features": [f for f, (on, _) in features.items() if on],
        "reasons": {f: reason for f, (_, reason) in features.items()},
    }


def publish_status(cfg: AIConfig, data_dir: Path, breaker: CircuitBreaker = SHARED_BREAKER):
    """Write data/state/ai.json, which the hub health page reads."""
    s = status(cfg, data_dir, breaker)
    try:
        _write_json(
            Path(data_dir) / "state" / "ai.json",
            {"at": datetime.now(UTC).isoformat(timespec="seconds"), **s},
        )
    except OSError:
        pass  # the health page then shows the AI as off, which is the safe reading
    return s
