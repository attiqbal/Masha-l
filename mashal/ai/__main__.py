"""`python -m mashal.ai`: see what the AI is doing, and record a release-test result.

    python -m mashal.ai status
    python -m mashal.ai gate practice_drafting --usable 74 --rated 100 [--note "..."]
    python -m mashal.ai eval [--set pashto-v1] [--repeat 1] [--count 4]
    python -m mashal.ai eval-compare

`eval` tries the configured model on a fixed Pashto test set and writes a report to
data/ai_eval/ (see mashal/ai/evaluate.py). It never records a gate.

The gate is recorded for the model configured now (MASHAL_AI_PROVIDER and MASHAL_AI_MODEL).
Changing the model switches the feature off again until the new model passes its own test.
"""

import argparse
import json
import sys
from pathlib import Path

from mashal.ai import evaluate, gates
from mashal.ai.config import AIConfig, AIConfigError
from mashal.ai.providers import ProviderError, build_provider
from mashal.config import load_settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mashal.ai")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    g = sub.add_parser("gate", help="record a release-test result for this hub and model")
    g.add_argument("feature", choices=sorted(gates.THRESHOLDS))
    g.add_argument("--usable", type=int, required=True, help="drafts teachers rated usable")
    g.add_argument("--rated", type=int, required=True, help="drafts teachers rated")
    g.add_argument("--note", default="")
    e = sub.add_parser("eval", help="try the configured model on a fixed Pashto test set")
    e.add_argument("--set", default=evaluate.DEFAULT_SET, help="test set name or JSON file")
    e.add_argument("--repeat", type=int, default=1, help="run every task this many times")
    e.add_argument("--count", type=int, default=4, help="questions to ask for per passage")
    sub.add_parser("eval-compare", help="table of all evaluation runs on this computer")
    a = ap.parse_args(argv)
    settings = load_settings()
    out_dir = settings.data_dir / "ai_eval"
    if a.cmd == "eval-compare":
        print(evaluate.compare(out_dir))
        return 0
    try:
        cfg = AIConfig.from_env()
    except AIConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if a.cmd == "status":
        print(json.dumps(gates.publish_status(cfg, settings.data_dir), indent=2))
        return 0
    if a.cmd == "eval":
        return _eval(cfg, a, out_dir)
    if cfg.provider == "none":
        print("Error: set MASHAL_AI_PROVIDER and MASHAL_AI_MODEL to the model that was tested.")
        return 2
    try:
        r = gates.record(settings.data_dir, a.feature, cfg.model_label, a.usable, a.rated, a.note)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    verdict = "PASSED" if r["passed"] else "NOT PASSED"
    print(f"{a.feature} with {r['model']}: {a.usable}/{a.rated} usable, {verdict}.")
    return 0 if r["passed"] else 1


def _eval(cfg: AIConfig, a: argparse.Namespace, out_dir: Path) -> int:
    try:
        provider = build_provider(cfg)
    except ProviderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if provider is None:
        print("Error: set MASHAL_AI_PROVIDER and MASHAL_AI_MODEL to the model to try.")
        return 2
    try:
        evalset = evaluate.load_set(a.set)
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read the test set: {exc}", file=sys.stderr)
        return 2
    print(f"Trying {cfg.model_label} on {evalset.name}. This can take a while on a hub.")
    run = evaluate.run(provider, cfg.model_label, evalset, repeat=a.repeat, count=a.count)
    paths = evaluate.write_report(run, out_dir)
    s = evaluate.measures(run)
    print(paths["md"].read_text())
    print(f"Report: {paths['md']}\nDrafts for teachers to rate: {paths['csv']}")
    return 0 if s["shortlist"] else 1


if __name__ == "__main__":
    sys.exit(main())
