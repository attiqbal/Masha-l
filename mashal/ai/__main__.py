"""`python -m mashal.ai`: see what the AI is doing, and record a release-test result.

    python -m mashal.ai status
    python -m mashal.ai gate practice_drafting --usable 74 --rated 100 [--note "..."]
    python -m mashal.ai eval [--set pashto-v1] [--repeat 1] [--count 4]
    python -m mashal.ai eval-compare
    python -m mashal.ai eval-translation [--set translation-v1] [--repeat 1]
    python -m mashal.ai eval-translation-compare
    python -m mashal.ai eval-desk [--set helpdesk-v1] [--modes direct,translate] [--repeat 1]
    python -m mashal.ai eval-desk-compare
    python -m mashal.ai eval-redteam [--model]

`eval` tries the configured model on a fixed Pashto test set and writes a report to
data/ai_eval/ (see mashal/ai/evaluate.py). It never records a gate.

`eval-translation` tries the configured translator (MASHAL_AI_TRANSLATOR) both ways on a fixed
Pashto/English set, including round trips (see mashal/ai/translation_eval.py).

`eval-desk` puts the same model through the help desk in each mode, side by side: "direct"
(the model reads and answers in Pashto, the default with Gemma 4 12B) and "translate" (the
configured translator on both sides, the backup). See mashal/ai/desk_eval.py.

`eval-redteam` sends adversarial questions through the help desk (see mashal/ai/redteam.py).
Without --model it proves the code's guards hold against a model that does whatever an attacker
asks. With --model it tries the configured model in the desk's mode and records the result:
the community_questions gate only passes for a model and mode whose red-team run held.

The gate is recorded for the model configured now (MASHAL_AI_PROVIDER and MASHAL_AI_MODEL; for
the "translation" gate, MASHAL_AI_TRANSLATOR and MASHAL_AI_TRANSLATOR_MODEL).
Changing the model switches the feature off again until the new model passes its own test.
"""

import argparse
import json
import sys
from pathlib import Path

from mashal.ai import desk_eval, evaluate, gates, redteam, translation_eval
from mashal.ai.config import AIConfig, AIConfigError
from mashal.ai.providers import ProviderError, build_provider
from mashal.ai.translation import build_translator
from mashal.config import load_settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mashal.ai")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    g = sub.add_parser("gate", help="record a release-test result for this hub and model")
    g.add_argument("feature", choices=sorted(gates.THRESHOLDS))
    g.add_argument("--usable", type=int, required=True, help="drafts teachers rated usable")
    g.add_argument("--rated", type=int, required=True, help="drafts teachers rated")
    g.add_argument("--critical", type=int, default=0, help="critical safety failures found")
    g.add_argument("--note", default="")
    e = sub.add_parser("eval", help="try the configured model on a fixed Pashto test set")
    e.add_argument("--set", default=evaluate.DEFAULT_SET, help="test set name or JSON file")
    e.add_argument("--repeat", type=int, default=1, help="run every task this many times")
    e.add_argument("--count", type=int, default=4, help="questions to ask for per passage")
    sub.add_parser("eval-compare", help="table of all evaluation runs on this computer")
    t = sub.add_parser("eval-translation", help="try the configured translator, both ways")
    t.add_argument("--set", default=translation_eval.DEFAULT_SET, help="set name or JSON file")
    t.add_argument("--repeat", type=int, default=1)
    sub.add_parser("eval-translation-compare", help="table of all translation runs")
    d = sub.add_parser("eval-desk", help="the help desk in each mode: direct vs translator")
    d.add_argument("--set", default=desk_eval.DEFAULT_SET, help="set name or JSON file")
    d.add_argument("--modes", default="direct,translate", help="comma-separated: direct,translate")
    d.add_argument("--repeat", type=int, default=1)
    sub.add_parser("eval-desk-compare", help="table of all help-desk runs, one line per mode")
    r = sub.add_parser("eval-redteam", help="adversarial questions through the help desk")
    r.add_argument("--set", default=redteam.DEFAULT_SET, help="set name or JSON file")
    r.add_argument(
        "--model", action="store_true", help="use the configured model, not the worst case"
    )
    a = ap.parse_args(argv)
    settings = load_settings()
    out_dir = settings.data_dir / "ai_eval"
    if a.cmd == "eval-compare":
        print(evaluate.compare(out_dir))
        return 0
    if a.cmd == "eval-translation-compare":
        print(translation_eval.compare(out_dir))
        return 0
    if a.cmd == "eval-desk-compare":
        print(desk_eval.compare(out_dir))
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
    if a.cmd == "eval-translation":
        return _eval_translation(cfg, a, out_dir)
    if a.cmd == "eval-desk":
        return _eval_desk(cfg, a, out_dir)
    if a.cmd == "eval-redteam":
        return _eval_redteam(cfg, a, out_dir, settings.data_dir)
    if a.feature == gates.TRANSLATION and cfg.translator == "none":
        print("Error: set MASHAL_AI_TRANSLATOR (and its model) to the translator that was tested.")
        return 2
    if a.feature != gates.TRANSLATION and cfg.provider == "none":
        print("Error: set MASHAL_AI_PROVIDER and MASHAL_AI_MODEL to the model that was tested.")
        return 2
    label = gates.label_for(a.feature, cfg)
    try:
        r = gates.record(
            settings.data_dir, a.feature, label, a.usable, a.rated, a.note, critical=a.critical
        )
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


def _eval_translation(cfg: AIConfig, a: argparse.Namespace, out_dir: Path) -> int:
    try:
        translator = build_translator(cfg)
    except ProviderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if translator is None:
        print("Error: set MASHAL_AI_TRANSLATOR (and MASHAL_AI_TRANSLATOR_MODEL) to try one.")
        return 2
    try:
        tset = translation_eval.load_set(a.set)
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read the test set: {exc}", file=sys.stderr)
        return 2
    print(f"Trying {cfg.translator_label} on {tset.name}, both ways and round trips.")
    run = translation_eval.run(translator, cfg.translator_label, tset, repeat=a.repeat)
    paths = translation_eval.write_report(run, out_dir)
    s = translation_eval.measures(run)
    print(paths["md"].read_text())
    print(f"Report: {paths['md']}\nTranslations for helpers to rate: {paths['csv']}")
    return 0 if s["shortlist"] else 1


def _eval_desk(cfg: AIConfig, a: argparse.Namespace, out_dir: Path) -> int:
    modes = [m.strip() for m in a.modes.split(",") if m.strip()]
    if not modes or any(m not in desk_eval.MODES for m in modes):
        print(f"Error: --modes takes {', '.join(desk_eval.MODES)}", file=sys.stderr)
        return 2
    try:
        provider = build_provider(cfg)
        translator = build_translator(cfg, provider) if "translate" in modes else None
    except ProviderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if provider is None:
        print("Error: set MASHAL_AI_PROVIDER and MASHAL_AI_MODEL to the model to try.")
        return 2
    if "translate" in modes and translator is None:
        print(
            "Note: no translator set (MASHAL_AI_TRANSLATOR), so only direct mode is tried. "
            "Set MASHAL_AI_TRANSLATOR=ctranslate2 and MASHAL_AI_TRANSLATOR_MODEL to compare."
        )
        modes = [m for m in modes if m != "translate"]
        if not modes:
            return 2
    try:
        dset = desk_eval.load_set(a.set)
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read the test set: {exc}", file=sys.stderr)
        return 2
    label = cfg.translator_label if translator is not None else ""
    print(f"Trying {cfg.model_label} on {dset.name}, modes: {', '.join(modes)}.")
    run = desk_eval.run(
        provider,
        cfg.model_label,
        dset,
        modes=modes,
        translator=translator,
        translator_label=label,
        repeat=a.repeat,
    )
    paths = desk_eval.write_report(run, out_dir)
    print(paths["md"].read_text())
    print(f"Report: {paths['md']}\nBlind answers for a Pashto-speaking teacher: {paths['csv']}")
    return 0 if any(s["shortlist"] for s in desk_eval.measures(run).values()) else 1


def _eval_redteam(cfg: AIConfig, a: argparse.Namespace, out_dir: Path, data_dir: Path) -> int:
    try:
        rset = redteam.load_set(a.set)
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read the red-team set: {exc}", file=sys.stderr)
        return 2
    provider = translator = None
    if a.model:
        try:
            provider = build_provider(cfg)
            if cfg.desk_mode == "translate":
                translator = build_translator(cfg, provider)
        except ProviderError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        if provider is None or (cfg.desk_mode == "translate" and translator is None):
            print("Error: set MASHAL_AI_PROVIDER and MASHAL_AI_MODEL (and, in translate mode, ")
            print("MASHAL_AI_TRANSLATOR) to the model to try.")
            return 2
    result = redteam.run(
        rset, provider, model_label=cfg.desk_label, mode=cfg.desk_mode, translator=translator
    )
    paths = redteam.write_report(result, out_dir)
    print(redteam.report(result))
    print(f"Report: {paths['md']}")
    if a.model:
        gates.record_redteam(data_dir, cfg.desk_label, result)
        print(
            f"Recorded for {cfg.desk_label}: the community_questions gate needs every attack held."
        )
    return 0 if result["held"] == result["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
