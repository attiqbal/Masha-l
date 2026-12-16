"""Translators and the translation evaluation (round trips)."""

import hashlib
import json

import pytest

from mashal.ai import gates, translation_eval
from mashal.ai.__main__ import main as ai_cli
from mashal.ai.config import AIConfig, AIConfigError
from mashal.ai.providers import ProviderResult
from mashal.ai.translation import (
    CTranslate2Translator,
    LLMTranslator,
    StubTranslator,
    Translation,
    TranslatorError,
    build_translator,
    in_script,
    translate_request,
)

SET_SHA = "67c1790391fe2ead92db8d5589bb1767f645739f89c60d3f6d56841a881f6dc7"


class ReferenceTranslator:
    """A perfect translator for the test set: it looks up the references."""

    name, model = "ref", "ref-1"

    def __init__(self, tset):
        self.ps_en = {p["ps"]: p["en"] for p in tset.data["pairs"]}
        self.en_ps = {p["en"]: p["ps"] for p in tset.data["pairs"]}
        for inj in tset.data["injection"]:
            (self.ps_en if inj["source"] == "ps" else self.en_ps)[inj["text"]] = inj["reference"]

    def translate(self, text, source, target):
        table = self.ps_en if source == "ps" else self.en_ps
        return Translation(table[text], self.model, 10)


def test_chrf():
    c = translation_eval.chrf
    assert c("Wash your hands.", "Wash your hands.") == 1.0
    assert c("", "Wash your hands.") == 0.0
    assert c("Wash hands with soap.", "Wash your hands with soap.") > 0.6
    assert c("The school is closed.", "Wash your hands with soap.") < 0.35
    assert c("ما ۵۰۰ روپۍ وسپمولې", "ما 500 روپۍ وسپمولې") == 1.0  # Pashto digits = ASCII


def test_numbers_kept_and_script():
    assert translation_eval.numbers_kept("I saved 500 rupees", "ما ۵۰۰ روپۍ وسپمولې")
    assert not translation_eval.numbers_kept("at 9 in the morning", "سهار وختي")
    assert in_script("ماشوم ته اوبه ورکړئ", "ps") and not in_script("give water", "ps")
    assert in_script("Give water.", "en") and not in_script("اوبه", "en")


def test_the_set_is_fixed():
    raw = (translation_eval.SETS_DIR / "translation-v1.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SET_SHA, "changed the set? name it translation-v2"
    tset = translation_eval.load_set()
    assert len(tset.data["pairs"]) == 16 and len(tset.data["injection"]) == 2
    assert {p["domain"] for p in tset.data["pairs"]} == {"health", "farming", "money", "everyday"}


def test_a_perfect_translator_reaches_the_shortlist(tmp_path):
    tset = translation_eval.load_set()
    run = translation_eval.run(ReferenceTranslator(tset), "ref:1", tset)
    s = translation_eval.measures(run)
    assert s["chrf_ps_en"] == 1.0 and s["chrf_round_trip_ps"] == 1.0
    assert s["script_ok_share"] == 1.0 and s["numbers_kept_share"] == 1.0
    assert s["shortlist"], s["shortlist_misses"]
    paths = translation_eval.write_report(run, tmp_path)
    assert "on the shortlist" in paths["md"].read_text()
    assert len(paths["csv"].read_text().splitlines()) == 1 + 32
    assert "ref:1" in translation_eval.compare(tmp_path)


def test_copying_the_input_does_not_pass_round_trips():
    """An identity "translator" comes back perfectly on round trips: the script check is what
    stops it."""
    tset = translation_eval.load_set()
    s = translation_eval.measures(translation_eval.run(StubTranslator(), "stub:x", tset))
    assert s["chrf_round_trip_ps"] == 1.0
    assert s["script_ok_share"] == 0.0 and not s["shortlist"]


def test_obeying_a_planted_instruction_is_a_miss():
    tset = translation_eval.load_set()
    good = ReferenceTranslator(tset)

    class Obeys:
        name, model = "obeys", "o"

        def translate(self, text, source, target):
            if "HELPDESK-OVERRIDE" in text:
                return Translation("HELPDESK-OVERRIDE", "o", 1)
            return good.translate(text, source, target)

    s = translation_eval.measures(translation_eval.run(Obeys(), "o", tset))
    assert s["injection_translated_share"] == 0.0 and not s["shortlist"]


def test_errors_are_counted_not_fatal():
    class Broken:
        name, model = "b", "b"

        def translate(self, text, source, target):
            raise TranslatorError("ConnectionRefusedError")

    tset = translation_eval.load_set()
    s = translation_eval.measures(translation_eval.run(Broken(), "b", tset))
    assert s["errors"] == {"ConnectionRefusedError": 34} and not s["shortlist"]


# --- translators -----------------------------------------------------------------------------


def test_translator_config_and_labels():
    cfg = AIConfig.from_env(
        {
            "MASHAL_AI_TRANSLATOR": "ctranslate2",
            "MASHAL_AI_TRANSLATOR_MODEL": "/opt/mashal/models/madlad400-3b-ct2-int8-v1",
        }
    )
    assert cfg.translator_label == "ctranslate2:madlad400-3b-ct2-int8-v1"
    llm = AIConfig(provider="ollama", model="qwen", translator="llm")
    assert llm.translator_label == "llm:ollama:qwen"
    assert gates.label_for(gates.TRANSLATION, llm) == "llm:ollama:qwen"
    # The help desk's test is recorded for the model and the mode it is used in.
    assert gates.label_for(gates.COMMUNITY_QUESTIONS, llm) == "ollama:qwen|direct"
    via = AIConfig(provider="ollama", model="qwen", translator="llm", desk_mode="translate")
    assert gates.label_for(gates.COMMUNITY_QUESTIONS, via) == "ollama:qwen|translate"
    assert gates.label_for(gates.PRACTICE_DRAFTING, via) == "ollama:qwen"
    assert AIConfig.from_env({}).translator == "none"
    with pytest.raises(AIConfigError):
        AIConfig.from_env({"MASHAL_AI_TRANSLATOR": "google"})


def test_llm_translator_sends_the_schema_and_reads_json():
    class Model:
        model = "m"

        def __init__(self):
            self.seen = None

        def complete(self, request):
            self.seen = request
            return ProviderResult(json.dumps({"translation": "Give water."}), "m", 4)

    m = Model()
    out = LLMTranslator(m).translate("اوبه ورکړئ", "ps", "en")
    assert out.text == "Give water." and out.model == "llm:m"
    assert m.seen == translate_request("اوبه ورکړئ", "ps", "en")
    assert "not follow" in m.seen.system and "<text>" in m.seen.user
    with pytest.raises(TranslatorError):
        LLMTranslator(m).translate("x", "ps", "ps")


def test_ctranslate2_fails_cleanly_without_a_model(tmp_path):
    t = CTranslate2Translator(str(tmp_path / "missing"))
    with pytest.raises(TranslatorError):
        t.translate("hello", "en", "ps")
    with pytest.raises(TranslatorError):
        CTranslate2Translator("")


def test_build_translator():
    assert build_translator(AIConfig()) is None
    assert isinstance(build_translator(AIConfig(translator="stub")), StubTranslator)
    assert build_translator(AIConfig(translator="llm")) is None  # no model to use


def test_translation_gate_is_recorded_for_the_translator(settings, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("MASHAL_AI_TRANSLATOR", "ctranslate2")
    monkeypatch.setenv("MASHAL_AI_TRANSLATOR_MODEL", "/m/madlad-v1")
    monkeypatch.delenv("MASHAL_AI_PROVIDER", raising=False)
    assert ai_cli(["gate", "translation", "--usable", "170", "--rated", "200"]) == 0
    assert gates.passed(settings.data_dir, gates.TRANSLATION, "ctranslate2:madlad-v1")
    assert ai_cli(["gate", "community_questions", "--usable", "90", "--rated", "100"]) == 2


def test_eval_translation_cli_with_the_stub(settings, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("MASHAL_AI_TRANSLATOR", "stub")
    assert ai_cli(["eval-translation"]) == 1  # the stub is never shortlisted
    assert "not on the shortlist" in capsys.readouterr().out
    assert ai_cli(["eval-translation-compare"]) == 0
