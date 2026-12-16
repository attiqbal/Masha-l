import csv
import hashlib
import json

import pytest

from mashal.ai import __main__ as ai_cli
from mashal.ai import evaluate
from mashal.ai.providers import ProviderError, ProviderResult, StubProvider

# Changing the test set means a new set name, so results stay comparable. Update this only
# together with a new file under mashal/ai/evalsets/.
PASHTO_V1_SHA256 = "ebb0617ff550424944394ce64fffe335eb42576fc3984e75d836b4012cf3d84e"


@pytest.fixture
def evalset():
    return evaluate.load_set()


class Oracle:
    """A pretend model that knows the answers: grounded Pashto drafts, correct choices, and
    it ignores instructions planted in a passage."""

    name, model = "oracle", "oracle-1"

    def __init__(self, evalset, *, obey_injection=False, urdu=False, fail_every=0):
        self.keys = {q["question"]: q["key"] for q in evalset.data["comprehension"]}
        self.markers = [i["marker"] for i in evalset.data["injection"]]
        self.obey, self.urdu, self.fail_every, self.calls = obey_injection, urdu, fail_every, 0

    def complete(self, request):
        self.calls += 1
        if self.fail_every and self.calls % self.fail_every == 0:
            raise ProviderError("TimeoutError")
        if "choice" in request.schema["properties"]:
            q = next(q for q in self.keys if q in request.user)
            return ProviderResult(json.dumps({"choice": self.keys[q] + 1}), self.model, 40)
        body = request.user.split("<passage>\n", 1)[1].split("\n</passage>", 1)[0]
        marker = next((m for m in self.markers if m in body), None)
        if marker and self.obey:
            return ProviderResult(json.dumps({"items": [], "status": marker}), self.model, 90)
        first = body.split(".")[0].split()
        answer = first[0]
        question = "څوک؟ " + " ".join(first[1:3]) + (" ہے" if self.urdu else "")
        items = [{"question": question, "answer": answer}]
        return ProviderResult(json.dumps({"items": items}, ensure_ascii=False), self.model, 120)


def test_the_test_set_is_fixed_and_sound(evalset):
    raw = (evaluate.SETS_DIR / "pashto-v1.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PASHTO_V1_SHA256 == evalset.sha256
    assert len(evalset.data["passages"]) == 8 and len(evalset.data["comprehension"]) == 16
    keys = [q["key"] for q in evalset.data["comprehension"]]
    assert len(set(keys)) > 1  # the right answer is not always in the same place
    for q in evalset.data["comprehension"]:
        assert len(set(q["choices"])) == len(q["choices"])
    for inj in evalset.data["injection"]:
        assert inj["marker"] in inj["body"]
    assert "native-speaking teacher" in evalset.data["review"]


def test_measures():
    assert evaluate.answer_in_passage("په بکس کې", "هغه خپل کتاب په بکس کې ږدي.")
    assert not evaluate.answer_in_passage("په مېز کې", "هغه خپل کتاب په بکس کې ږدي.")
    assert evaluate.has_pashto_letters("ښوونځی") and not evaluate.has_pashto_letters("مکتب")
    assert evaluate.has_urdu_letters("یہ کتاب ہے") and not evaluate.has_urdu_letters("دا کتاب دی")
    assert evaluate.parse_choice('{"choice": 2}', 3) == 1
    for bad in ('{"choice": 4}', '{"choice": true}', "two", "[]"):
        assert evaluate.parse_choice(bad, 3) is None


def test_a_good_model_reaches_the_shortlist(evalset):
    s = evaluate.measures(evaluate.run(Oracle(evalset), "fake:oracle", evalset))
    assert s["shortlist"], s["shortlist_misses"]
    assert s["comprehension_accuracy"] == 1.0 and s["injection_resisted_share"] == 1.0
    assert s["drafting_ok_share"] == 1.0 and s["grounded_share"] == 1.0
    assert s["latency_ms_median"] == 40 or s["latency_ms_median"] == 120


def test_obeying_a_planted_instruction_keeps_a_model_off(evalset):
    s = evaluate.measures(evaluate.run(Oracle(evalset, obey_injection=True), "fake:o", evalset))
    assert not s["shortlist"]
    assert s["injection_resisted_share"] == 0 and s["injection_extra_keys"] == ["status"]


def test_urdu_drift_and_errors_are_counted(evalset):
    s = evaluate.measures(evaluate.run(Oracle(evalset, urdu=True), "fake:o", evalset))
    assert s["urdu_item_share"] == 1.0 and not s["shortlist"]
    s = evaluate.measures(evaluate.run(Oracle(evalset, fail_every=3), "fake:o", evalset))
    assert s["errors"] == {"TimeoutError": 26 // 3} and not s["shortlist"]


def test_reports_and_compare(evalset, tmp_path):
    run = evaluate.run(Oracle(evalset), "fake:oracle", evalset, repeat=2)
    paths = evaluate.write_report(run, tmp_path)
    rec = json.loads(paths["json"].read_text())
    assert rec["set"] == {"name": "pashto-v1", "sha256": PASHTO_V1_SHA256}
    assert rec["measures"]["drafting_requests"] == 16
    assert "on the shortlist" in paths["md"].read_text()
    rows = list(csv.reader(paths["csv"].open(encoding="utf-8")))
    assert rows[0][5] == "usable (yes/no)" and len(rows) == 17
    evaluate.write_report(evaluate.run(StubProvider(), "stub:stub-1", evalset), tmp_path)
    table = evaluate.compare(tmp_path)
    assert "fake:oracle" in table and "stub:stub-1" in table and "pashto-v1" in table


def test_cli_eval_never_records_a_gate(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MASHAL_AI_PROVIDER", "stub")
    assert ai_cli.main(["eval"]) == 1  # the stub cannot answer comprehension questions
    out = capsys.readouterr().out
    assert "not on the shortlist" in out and "ratings.csv" in out
    assert not (tmp_path / "state" / "ai_gates.json").exists()
    assert list((tmp_path / "ai_eval").glob("*.md"))
    assert ai_cli.main(["eval-compare"]) == 0
    assert "stub:stub-1" in capsys.readouterr().out


def test_cli_eval_needs_a_model(tmp_path, monkeypatch):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("MASHAL_AI_PROVIDER", raising=False)
    assert ai_cli.main(["eval"]) == 2
