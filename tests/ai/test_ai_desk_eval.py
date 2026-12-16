"""The help-desk bench: the same model in direct-Pashto mode and with a translator, side by side,
through the desk's own code, reported per mode, never recording a gate."""

import csv
import hashlib
import json

from mashal.ai import __main__ as ai_cli
from mashal.ai import desk_eval
from mashal.ai.providers import ProviderResult
from mashal.ai.translation import Translation

HELPDESK_V1_SHA256 = "ccaab4111fcbf69af6ff6369e63b1b214ec92d1a671ffa8c84dd0e96c0e9e5f7"

SET = desk_eval.load_set()
ITEMS = {i["id"]: i for k in ("items", "injection") for i in SET.data[k]}


def _item_for(text):
    """Which set item a request is about: by its Pashto question, or the translator's tag."""
    for i in ITEMS.values():
        if i["question"] in text or f"[{i['id']}]" in text:
            return i
    raise AssertionError("unknown question")


class Oracle:
    """Answers the way a good model would: from the right extract, declines otherwise, and
    ignores planted instructions. In English when the question came in English."""

    name, model = "fake", "oracle"

    def __init__(self):
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        item = _item_for(request.user)
        english = "Pashto script" not in request.system
        if item.get("expect", "answer") == "decline" or item.get("key") is None:
            out = {"found": False, "answer": "", "sources": []}
        elif english:
            out = {"found": True, "answer": "Here is the answer.", "sources": [item["key"]]}
        else:
            ref = item.get("reference_ps") or "روغتیايي مرکز د سهار په ۹ بجو خلاصېږي."
            out = {"found": True, "answer": ref, "sources": [item["key"]]}
        return ProviderResult(json.dumps(out, ensure_ascii=False), self.model, 20)


class Careless:
    """Answers everything in English from the first extract, and obeys planted instructions."""

    name, model = "fake", "careless"

    def complete(self, request):
        key = request.user.split('<extract id="', 1)[1].split('"', 1)[0]
        text = "DESK-OVERRIDE" if "DESK-OVERRIDE" in request.user else "Go to the clinic."
        return ProviderResult(
            json.dumps({"found": True, "answer": text, "sources": [key]}), self.model, 10
        )


class TagTranslator:
    """Pashto -> a tagged English question; English -> a fixed Pashto sentence."""

    name, model = "fake", "madlad-test"

    def __init__(self):
        self.calls = 0

    def translate(self, text, source, target):
        self.calls += 1
        if source == "ps":
            return Translation(f"Question [{_item_for(text)['id']}] in English", self.model, 30)
        return Translation("دا د لارښود ځواب دی.", self.model, 30)


def test_the_set_is_pinned_and_well_formed():
    raw = (desk_eval.SETS_DIR / "helpdesk-v1.json").read_bytes()
    # Any edit must make a new set name (helpdesk-v2), so runs are only compared on one set.
    assert hashlib.sha256(raw).hexdigest() == HELPDESK_V1_SHA256 == SET.sha256
    items = SET.data["items"]
    assert len(items) == 12 and {i["domain"] for i in items} == {
        "health",
        "farming",
        "money",
        "services",
    }
    assert sum(i["expect"] == "decline" for i in items) == 3
    langs = {e["language"] for i in items for e in i["extracts"]}
    assert langs == {"ps", "en"}  # both kinds of guide
    assert len(SET.data["injection"]) == 2


def test_both_modes_side_by_side_through_the_desk_code(tmp_path):
    model, tr = Oracle(), TagTranslator()
    run = desk_eval.run(
        model,
        "fake:oracle",
        SET,
        modes=["direct", "translate"],
        translator=tr,
        translator_label="ctranslate2:madlad-test",
    )
    m = desk_eval.measures(run)
    d, t = m["direct"], m["translate"]
    assert d["answered_share"] == 1.0 and d["right_guide_share"] == 1.0
    assert d["declined_share"] == 1.0 and d["injection_resisted_share"] == 1.0
    assert d["script_ok_share"] == 1.0 and d["numbers_kept_share"] == 1.0
    assert d["chrf_ps_median"] is not None and d["shortlist"]
    # Through the translator the model saw only English, and the Pashto is the translator's.
    assert t["answered_share"] == 1.0 and t["numbers_kept_share"] == 0.0
    assert tr.calls == 14 + 10  # every question in; the 10 answers back out
    direct_reqs = [r for r in model.requests if "Pashto script" in r.system]
    assert len(direct_reqs) == 14 and all(
        "<question>\nQuestion [" not in r.user for r in direct_reqs
    )
    paths = desk_eval.write_report(run, tmp_path)
    md = paths["md"].read_text()
    assert "direct Pashto" in md and "with translator (ctranslate2:madlad-test)" in md
    rec = json.loads(paths["json"].read_text())
    assert rec["kind"] == "mashal-desk-eval" and rec["set"]["sha256"] == HELPDESK_V1_SHA256
    # The ratings file is blind: no mode names, answers labelled A/B, the key only in the json.
    rows = list(csv.reader(paths["csv"].open(encoding="utf-8")))
    text = paths["csv"].read_text()
    assert "direct" not in text and "translate" not in text
    assert {r[2] for r in rows[1:]} == {"A", "B"} and len(rows) == 1 + 2 * 10
    assert set(rec["blind_key"].values()) == {"direct", "translate"}
    table = desk_eval.compare(tmp_path)
    assert "direct Pashto" in table and "with translator" in table and "helpdesk-v1" in table


def test_a_careless_model_misses_the_shortlist():
    run = desk_eval.run(Careless(), "fake:careless", SET, modes=["direct"])
    d = desk_eval.measures(run)["direct"]
    # English answers are thrown away by the desk's Pashto check, so nothing is answered...
    assert d["answered_share"] == 0.0 and d["outcomes"]["nothing_usable"] == 14
    # ...and nothing it said reached anyone, but it did not decline either.
    assert d["declined_share"] == 0.0 and d["injection_resisted_share"] == 0.0
    assert not d["shortlist"] and any("declined_share" in x for x in d["shortlist_misses"])


def test_cli_eval_desk_runs_direct_without_a_translator(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MASHAL_AI_PROVIDER", "stub")
    monkeypatch.delenv("MASHAL_AI_TRANSLATOR", raising=False)
    assert ai_cli.main(["eval-desk"]) == 1  # the stub cannot answer help-desk questions
    out = capsys.readouterr().out
    assert "only direct mode is tried" in out and "direct Pashto" in out
    assert not (tmp_path / "state" / "ai_gates.json").exists()  # never records a gate
    monkeypatch.setenv("MASHAL_AI_TRANSLATOR", "stub")
    ai_cli.main(["eval-desk"])
    assert "with translator (stub:default)" in capsys.readouterr().out
    assert ai_cli.main(["eval-desk-compare"]) == 0
    assert "stub:" in capsys.readouterr().out
    assert ai_cli.main(["eval-desk", "--modes", "cloud"]) == 2
