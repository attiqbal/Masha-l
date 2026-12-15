"""`python -m mashal.ai`: see what the AI is doing, and record a release-test result.

    python -m mashal.ai status
    python -m mashal.ai gate practice_drafting --usable 74 --rated 100 [--note "..."]

The gate is recorded for the model configured now (MASHAL_AI_PROVIDER and MASHAL_AI_MODEL).
Changing the model switches the feature off again until the new model passes its own test.
"""

import argparse
import json
import sys

from mashal.ai import gates
from mashal.ai.config import AIConfig, AIConfigError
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
    a = ap.parse_args(argv)
    settings = load_settings()
    try:
        cfg = AIConfig.from_env()
    except AIConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if a.cmd == "status":
        print(json.dumps(gates.publish_status(cfg, settings.data_dir), indent=2))
        return 0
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


if __name__ == "__main__":
    sys.exit(main())
