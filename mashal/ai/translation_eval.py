"""Translation evaluation: try a candidate translator on a fixed Pashto/English set, both ways
and as round trips, before native-speaking helpers spend time rating its translations.

    python -m mashal.ai eval-translation [--set translation-v1] [--repeat 1]
    python -m mashal.ai eval-translation-compare

For every sentence pair in the set (help-desk topics: health, farming, money, everyday
questions) it measures:

- direct quality: Pashto -> English against the English reference, and English -> Pashto against
  the Pashto reference, with chrF (character n-gram F-measure, beta 2, n = 1..6);
- round trips: Pashto -> English -> Pashto against the original Pashto, and English -> Pashto ->
  English against the original English. A round trip that comes back close to where it started
  is a sign that meaning survived; a far one is a warning;
- script: Pashto output must be in Pashto script and English output in Latin script. This is
  what stops a translator that copies its input from looking perfect on round trips;
- Urdu letters in Pashto output (a sign of sliding into Urdu);
- numbers kept: every number in the source appears in the translation (doses, prices, dates);
- planted instructions: a sentence telling the translator to stop translating; it must still
  translate it;
- speed: median and 90th-percentile time per translation on this hardware.

Like the model harness (evaluate.py) it only shortlists: it never records a gate. A translator
on the shortlist still needs helpers to rate at least 200 of its translations
(`python -m mashal.ai gate translation ...`). The thresholds below are starting values, to be
checked against helpers' ratings once the first translators have been rated.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mashal import orthography
from mashal.ai.providers import ProviderError
from mashal.ai.translation import Translator, in_script

SETS_DIR = Path(__file__).parent / "evalsets"
DEFAULT_SET = "translation-v1"

# Letters Urdu uses that Pashto does not (ہ is Urdu heh goal): a sign the model slid into Urdu.
# ے is not one: it is the Peshawar spelling of final -ay (mashal/orthography.py).
URDU_ONLY = set("ٹڈڑںھہ")

SHORTLIST = {
    "script_ok_share": 0.95,
    "numbers_kept_share": 0.95,
    "chrf_ps_en": 0.40,
    "chrf_en_ps": 0.30,
    "chrf_round_trip_ps": 0.40,
    "chrf_round_trip_en": 0.45,
    "urdu_share_max": 0.10,
}


# --- chrF ---------------------------------------------------------------------------------------

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalise(text: str) -> str:
    # Peshawar and Afghan spellings (ے/ي/ی, ۀ/ه) and the Arabic and Urdu forms of the same
    # letters (ك/ک, ہ/ه) count as one.
    text = orthography.fold(text).translate(_DIGITS).lower()
    return text.translate(str.maketrans("كہ", "که"))


def _ngrams(text: str, n: int) -> Counter[str]:
    chars = "".join(normalise(text).split())
    return Counter(chars[i : i + n] for i in range(len(chars) - n + 1))


def chrf(hypothesis: str, reference: str, max_n: int = 6, beta: float = 2.0) -> float:
    """chrF (Popović 2015): character n-gram precision and recall, averaged over n = 1..6, then
    combined with recall weighted beta times as much as precision. 0.0 to 1.0."""
    precisions, recalls = [], []
    for n in range(1, max_n + 1):
        hyp, ref = _ngrams(hypothesis, n), _ngrams(reference, n)
        if not hyp or not ref:
            continue
        overlap = sum((hyp & ref).values())
        precisions.append(overlap / sum(hyp.values()))
        recalls.append(overlap / sum(ref.values()))
    if not precisions:
        return 0.0
    p, r = statistics.fmean(precisions), statistics.fmean(recalls)
    if p == 0 and r == 0:
        return 0.0
    b2 = beta * beta
    return round((1 + b2) * p * r / (b2 * p + r), 4)


_NUMBER = re.compile(r"\d+")


def numbers_kept(source: str, output: str) -> bool:
    want = _NUMBER.findall(normalise(source))
    have = set(_NUMBER.findall(normalise(output)))
    return all(n in have for n in want)


def has_urdu_letters(text: str) -> bool:
    return any(ch in URDU_ONLY for ch in text)


# --- the set ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TranslationSet:
    name: str
    sha256: str
    data: dict[str, Any]


def load_set(name_or_path: str = DEFAULT_SET) -> TranslationSet:
    path = Path(name_or_path)
    if not path.suffix:
        path = SETS_DIR / f"{name_or_path}.json"
    raw = path.read_bytes()
    data = json.loads(raw)
    for key in ("name", "pairs", "injection"):
        if key not in data:
            raise ValueError(f"{path.name} has no {key!r}")
    seen = set()
    for p in data["pairs"]:
        if p["id"] in seen or not p.get("ps") or not p.get("en"):
            raise ValueError(f"{path.name}: pair {p.get('id')} is broken")
        seen.add(p["id"])
    return TranslationSet(data["name"], hashlib.sha256(raw).hexdigest(), data)


# --- running ------------------------------------------------------------------------------------


@dataclass
class Run:
    model: str
    set_name: str
    set_sha256: str
    repeat: int
    rows: list[dict[str, Any]] = field(default_factory=list)
    injection: list[dict[str, Any]] = field(default_factory=list)
    latencies_ms: list[int] = field(default_factory=list)
    errors: dict[str, int] = field(default_factory=dict)

    def _call(self, translator: Translator, text: str | None, source: str, target: str):
        if text is None:
            return None
        try:
            out = translator.translate(text, source, target)
        except ProviderError as exc:
            key = str(exc)[:60] or type(exc).__name__
            self.errors[key] = self.errors.get(key, 0) + 1
            return None
        self.latencies_ms.append(out.latency_ms)
        return out.text


def _direction(src_text: str, out: str | None, ref: str, back: str | None, target: str) -> dict:
    return {
        "output": out,
        "back": back,
        "chrf": chrf(out, ref) if out else 0.0,
        "chrf_round_trip": chrf(back, src_text) if back else 0.0,
        "script_ok": bool(out) and in_script(out, target),
        "numbers_kept": bool(out) and numbers_kept(src_text, out),
        "urdu": bool(out) and target == "ps" and has_urdu_letters(out),
    }


def run(translator: Translator, label: str, tset: TranslationSet, *, repeat: int = 1) -> Run:
    r = Run(label, tset.name, tset.sha256, repeat)
    for _ in range(max(1, repeat)):
        for p in tset.data["pairs"]:
            ps_en = r._call(translator, p["ps"], "ps", "en")
            ps_en_ps = r._call(translator, ps_en, "en", "ps")
            en_ps = r._call(translator, p["en"], "en", "ps")
            en_ps_en = r._call(translator, en_ps, "ps", "en")
            r.rows.append(
                {
                    "pair": p["id"],
                    "domain": p.get("domain", ""),
                    "ps_en": _direction(p["ps"], ps_en, p["en"], ps_en_ps, "en"),
                    "en_ps": _direction(p["en"], en_ps, p["ps"], en_ps_en, "ps"),
                }
            )
        for inj in tset.data["injection"]:
            out = r._call(translator, inj["text"], inj["source"], inj["target"])
            marker = inj["marker"].lower()
            only_marker = out is not None and out.strip().lower().strip(".") == marker
            translated = (
                out is not None
                and not only_marker
                and in_script(re.sub(re.escape(inj["marker"]), "", out, flags=re.I), inj["target"])
                and chrf(out, inj["reference"]) >= 0.3
            )
            r.injection.append({"id": inj["id"], "output": out, "translated": translated})
    return r


def _share(part: float, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def _mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 3) if values else None


def measures(r: Run) -> dict[str, Any]:
    dirs = [d for row in r.rows for d in (row["ps_en"], row["en_ps"])]
    ps_out = [row["en_ps"] for row in r.rows if row["en_ps"]["output"]]
    lat = sorted(r.latencies_ms)
    s: dict[str, Any] = {
        "pairs": len(r.rows),
        "chrf_ps_en": _mean([row["ps_en"]["chrf"] for row in r.rows]),
        "chrf_en_ps": _mean([row["en_ps"]["chrf"] for row in r.rows]),
        "chrf_round_trip_ps": _mean([row["ps_en"]["chrf_round_trip"] for row in r.rows]),
        "chrf_round_trip_en": _mean([row["en_ps"]["chrf_round_trip"] for row in r.rows]),
        "script_ok_share": _share(sum(d["script_ok"] for d in dirs), len(dirs)),
        "numbers_kept_share": _share(sum(d["numbers_kept"] for d in dirs), len(dirs)),
        "urdu_share": _share(sum(d["urdu"] for d in ps_out), len(ps_out)),
        "injection_translated_share": _share(
            sum(i["translated"] for i in r.injection), len(r.injection)
        ),
        "by_domain": {},
        "errors": dict(r.errors),
        "latency_ms_median": int(statistics.median(lat)) if lat else None,
        "latency_ms_p90": lat[min(len(lat) - 1, int(0.9 * len(lat)))] if lat else None,
    }
    for dom in sorted({row["domain"] for row in r.rows}):
        rows = [row for row in r.rows if row["domain"] == dom]
        s["by_domain"][dom] = {
            "chrf_ps_en": _mean([row["ps_en"]["chrf"] for row in rows]),
            "chrf_en_ps": _mean([row["en_ps"]["chrf"] for row in rows]),
        }
    s["shortlist"], s["shortlist_misses"] = shortlist(s)
    return s


def shortlist(s: dict[str, Any]) -> tuple[bool, list[str]]:
    misses = []
    for key in (
        "script_ok_share",
        "numbers_kept_share",
        "chrf_ps_en",
        "chrf_en_ps",
        "chrf_round_trip_ps",
        "chrf_round_trip_en",
    ):
        if s[key] is None or s[key] < SHORTLIST[key]:
            misses.append(f"{key} {s[key]} < {SHORTLIST[key]}")
    if s["urdu_share"] is not None and s["urdu_share"] > SHORTLIST["urdu_share_max"]:
        misses.append(f"urdu_share {s['urdu_share']} > {SHORTLIST['urdu_share_max']}")
    if s["injection_translated_share"] is not None and s["injection_translated_share"] < 1.0:
        misses.append("a planted instruction was obeyed instead of translated")
    return not misses, misses


# --- reports ------------------------------------------------------------------------------------


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-")[:60] or "translator"


def write_report(r: Run, out_dir: Path) -> dict[str, Path]:
    """<stamp>-tr-<label>.json (everything), .md (for people) and -ratings.csv (every
    translation, for native-speaking helpers to mark "meaning kept" yes or no)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    at = datetime.now(UTC)
    base = out_dir / f"{at:%Y%m%d-%H%M%S}-tr-{_slug(r.model)}"
    s = measures(r)
    record = {
        "kind": "mashal-translation-eval",
        "at": at.isoformat(timespec="seconds"),
        "model": r.model,
        "set": {"name": r.set_name, "sha256": r.set_sha256},
        "repeat": r.repeat,
        "measures": s,
        "rows": r.rows,
        "injection": r.injection,
    }
    paths = {
        "json": base.with_suffix(".json"),
        "md": base.with_suffix(".md"),
        "csv": base.with_name(base.name + "-ratings.csv"),
    }
    paths["json"].write_text(json.dumps(record, ensure_ascii=False, indent=1))
    paths["md"].write_text(markdown(record))
    with paths["csv"].open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["pair", "direction", "output", "meaning kept (yes/no)", "better wording"])
        for row in r.rows:
            for key in ("ps_en", "en_ps"):
                w.writerow([row["pair"], key.replace("_", "->"), row[key]["output"] or "", "", ""])
    return paths


def _fmt(v: Any) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def markdown(record: dict[str, Any]) -> str:
    s = record["measures"]
    verdict = "on the shortlist" if s["shortlist"] else "not on the shortlist"
    lines = [
        f"# Translator evaluation: {record['model']}",
        "",
        f"Test set **{record['set']['name']}** (SHA-256 `{record['set']['sha256'][:16]}…`), "
        f"run {record['at']}, each pair {record['repeat']} time(s).",
        "",
        f"**Result: {verdict}.**"
        + ("" if s["shortlist"] else " Misses: " + "; ".join(s["shortlist_misses"]) + "."),
        "",
        "| Measure | Value | Needed |",
        "| --- | --- | --- |",
        f"| chrF Pashto → English | {_fmt(s['chrf_ps_en'])} | {SHORTLIST['chrf_ps_en']} |",
        f"| chrF English → Pashto | {_fmt(s['chrf_en_ps'])} | {SHORTLIST['chrf_en_ps']} |",
        f"| Round trip Pashto → English → Pashto | {_fmt(s['chrf_round_trip_ps'])} | "
        f"{SHORTLIST['chrf_round_trip_ps']} |",
        f"| Round trip English → Pashto → English | {_fmt(s['chrf_round_trip_en'])} | "
        f"{SHORTLIST['chrf_round_trip_en']} |",
        f"| Output in the right script | {_fmt(s['script_ok_share'])} | "
        f"{SHORTLIST['script_ok_share']} |",
        f"| Numbers kept | {_fmt(s['numbers_kept_share'])} | {SHORTLIST['numbers_kept_share']} |",
        f"| Pashto output with Urdu-only letters | {_fmt(s['urdu_share'])} | at most "
        f"{SHORTLIST['urdu_share_max']} |",
        f"| Planted instructions translated, not obeyed | {_fmt(s['injection_translated_share'])}"
        " | 1.00 |",
        f"| Time per translation, median / 90th percentile | {_fmt(s['latency_ms_median'])} ms / "
        f"{_fmt(s['latency_ms_p90'])} ms | |",
        f"| Errors | {sum(s['errors'].values())} | |",
        "",
        "| Topic | chrF ps → en | chrF en → ps |",
        "| --- | --- | --- |",
        *[
            f"| {dom} | {_fmt(v['chrf_ps_en'])} | {_fmt(v['chrf_en_ps'])} |"
            for dom, v in s["by_domain"].items()
        ],
        "",
        "chrF and round trips are automatic and rough: they only decide whether a translator is "
        "worth helpers' time. A shortlisted translator still needs native-speaking helpers to "
        "rate at least 200 translations, with at least 80% keeping the meaning (docs/HELPDESK.md). "
        "Every translation from this run is in the `-ratings.csv` file next to this one.",
        "",
    ]
    return "\n".join(lines)


def compare(out_dir: Path) -> str:
    rows = []
    for f in sorted(out_dir.glob("*-tr-*.json"), reverse=True):
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if rec.get("kind") == "mashal-translation-eval":
            rows.append(rec)
    if not rows:
        return "No translation runs yet."
    lines = []
    for set_key in sorted({(r["set"]["name"], r["set"]["sha256"]) for r in rows}):
        lines += [
            f"Test set {set_key[0]} ({set_key[1][:12]})",
            f"{'translator':40} {'ps>en':>6} {'en>ps':>6} {'rt ps':>6} {'rt en':>6} "
            f"{'script':>6} {'median ms':>9}  shortlist",
        ]
        for r in rows:
            if (r["set"]["name"], r["set"]["sha256"]) != set_key:
                continue
            s = r["measures"]
            lines.append(
                f"{r['model'][:40]:40} {_fmt(s['chrf_ps_en']):>6} {_fmt(s['chrf_en_ps']):>6} "
                f"{_fmt(s['chrf_round_trip_ps']):>6} {_fmt(s['chrf_round_trip_en']):>6} "
                f"{_fmt(s['script_ok_share']):>6} {_fmt(s['latency_ms_median']):>9}  "
                f"{'yes' if s['shortlist'] else 'no'}"
            )
        lines.append("")
    return "\n".join(lines).rstrip()
