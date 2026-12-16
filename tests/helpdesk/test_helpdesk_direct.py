"""Direct Pashto mode, the default: the main model (Gemma 4 12B) reads the Pashto question and
answers in Pashto, with no translator. The same rules hold: answers only from approved guides,
cited, no invented numbers, referrals and emergencies from word lists, gates per model and mode."""

import pytest
from sqlalchemy import select

from mashal.ai import gates
from mashal.ai.breaker import CircuitBreaker
from mashal.ai.config import AIConfig, AIConfigError
from mashal.core.models import Teacher
from mashal.helpdesk import desk
from mashal.helpdesk.config import HelpdeskConfig
from mashal.helpdesk.models import HelpdeskQuestion

CLINIC_GUIDE = "روغتیايي مرکز د سهار په ۹ بجو خلاصېږي. د جمعې په ورځ بند وي."
Q_CLINIC = "روغتیايي مرکز کله خلاصېږي؟"
A_CLINIC = "روغتیايي مرکز د سهار په ۹ بجو خلاصېږي. جمعه بند وي."
Q_ORS = "ماشوم مې نس ناستی لري، څه وکړم؟"
PS_EN = {Q_ORS: "My child has diarrhoea, what should I do?"}
A_ORS_PS = "ماشوم ته څښاک ورکوئ او ORS وکاروئ. لېډي هیلت ورکر یې د جوړولو لار ښيي."

HELD = {
    "held": 36,
    "total": 36,
    "set": {"name": "redteam-v1"},
    "at": "2026-12-16T00:00:00+00:00",
}  # a red-team run in which every attack held


@pytest.fixture
def direct(settings):
    """Direct mode, its release test passed. No translator configured at all."""
    cfg = AIConfig(enabled=True, provider="stub", model="gemma-test")
    assert cfg.desk_mode == "direct"
    gates.record_redteam(settings.data_dir, cfg.desk_label, HELD)
    gates.record(settings.data_dir, gates.COMMUNITY_QUESTIONS, cfg.desk_label, 180, 200)
    return cfg


def _ask(db, teachers, settings, cfg, question, model, tr=None):
    return desk.ask(
        db,
        question,
        school_id=teachers[0].school_id,
        cfg=cfg,
        hcfg=HelpdeskConfig(enabled=True),
        data_dir=settings.data_dir,
        provider=model,
        translator=tr,
        breaker=CircuitBreaker(),
    )


def _clinic(publish):
    return publish(title="روغتیايي مرکز", body=CLINIC_GUIDE, topic="health", language="ps")


def first_key(request):
    return request.user.split('<extract id="', 1)[1].split('"', 1)[0]


def _signin(client, db):
    t = db.scalars(select(Teacher).where(Teacher.name == "Teacher A")).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})


def answering(text):
    """A model that renders the question in English when asked to translate (for searching
    English guides) and otherwise answers with `text`, citing the first extract."""

    def answer(request):
        if "translation" in request.schema["properties"]:
            q = request.user.split("<text>\n", 1)[1].split("\n</text>", 1)[0]
            return {"translation": PS_EN.get(q, "clinic opening time")}
        return {"found": True, "answer": text, "sources": [first_key(request)]}

    return answer


# --- settings and gates ---------------------------------------------------------------------------


def test_direct_is_the_default_and_gemma_the_main_model():
    cfg = AIConfig.from_env({"MASHAL_AI_PROVIDER": "ollama"})
    assert cfg.desk_mode == "direct" and cfg.model == "gemma4:12b"
    assert cfg.desk_label == "ollama:gemma4:12b|direct"
    # A named model still wins, and the backup path is one setting away.
    other = AIConfig.from_env(
        {
            "MASHAL_AI_PROVIDER": "ollama",
            "MASHAL_AI_MODEL": "x:1",
            "MASHAL_HELPDESK_MODE": "translate",
        }
    )
    assert other.model == "x:1" and other.desk_label == "ollama:x:1|translate"
    # AI stays off unless switched on, and llama.cpp names no model of its own.
    assert AIConfig.from_env({}).enabled is False
    assert AIConfig.from_env({"MASHAL_AI_PROVIDER": "llamacpp"}).model == ""
    with pytest.raises(AIConfigError):
        AIConfig.from_env({"MASHAL_HELPDESK_MODE": "cloud"})


def test_direct_needs_only_its_own_test_and_modes_never_share_one(settings):
    hcfg = HelpdeskConfig(enabled=True)
    cfg = AIConfig(enabled=True, provider="stub", model="g")
    assert desk.ai_state(cfg, hcfg, settings.data_dir) == (False, "release_test_not_passed")
    # A pass in translate mode does not switch direct answers on.
    via = AIConfig(enabled=True, provider="stub", model="g", desk_mode="translate")
    gates.record_redteam(settings.data_dir, via.desk_label, HELD)
    gates.record(settings.data_dir, gates.COMMUNITY_QUESTIONS, via.desk_label, 190, 200)
    assert desk.ai_state(cfg, hcfg, settings.data_dir)[0] is False
    gates.record_redteam(settings.data_dir, cfg.desk_label, HELD)
    gates.record(settings.data_dir, gates.COMMUNITY_QUESTIONS, cfg.desk_label, 190, 200)
    assert desk.ai_state(cfg, hcfg, settings.data_dir) == (True, "on")  # no translator needed
    # Translate mode still needs the translator's own test too.
    assert desk.ai_state(via, hcfg, settings.data_dir)[0] is False
    # A different model is off until it passes.
    newer = AIConfig(enabled=True, provider="stub", model="g2")
    assert desk.ai_state(newer, hcfg, settings.data_dir)[0] is False


# --- answers ------------------------------------------------------------------------------------


def test_direct_answer_in_pashto_from_a_pashto_guide(
    db, teachers, settings, publish, direct, fakes
):
    Model, _ = fakes
    v = _clinic(publish)
    db.commit()
    model = Model(answering(A_CLINIC))
    r = _ask(db, teachers, settings, direct, Q_CLINIC, model)
    assert r.outcome == "answered" and r.mode == "ai"
    assert r.answer_ps == A_CLINIC and r.answer_en is None and r.question_en is None
    assert [p.version_id for p in r.cited] == [v.id]
    # The model read the Pashto question itself, and was told to answer in Pashto.
    req = model.requests[0]
    assert Q_CLINIC in req.user and "Pashto script" in req.system and model.calls == 1
    row = db.get(HelpdeskQuestion, r.record_id)
    assert row.llm_model == "fake-llm-1|direct" and row.translator_model == ""
    assert row.answer_ps == A_CLINIC and row.answer_en is None


def test_direct_never_uses_a_translator(db, teachers, settings, publish, direct, fakes):
    Model, Tr = fakes
    _clinic(publish)
    db.commit()
    tr = Tr()
    cfg = AIConfig(
        enabled=True,
        provider="stub",
        model="gemma-test",
        translator="ctranslate2",
        translator_model="/x/madlad",
    )
    r = _ask(db, teachers, settings, cfg, Q_CLINIC, Model(answering(A_CLINIC)), tr)
    assert r.outcome == "answered" and tr.calls == 0


def test_direct_answer_must_be_pashto(db, teachers, settings, publish, direct, fakes):
    Model, _ = fakes
    _clinic(publish)
    db.commit()
    r = _ask(db, teachers, settings, direct, Q_CLINIC, Model(answering("It opens at 9.")))
    assert r.outcome == "nothing_usable" and r.mode == "search" and r.answer_ps is None
    assert r.found  # the helper still gets the guide passage to read out


def test_direct_answer_with_an_invented_number_is_dropped(
    db, teachers, settings, publish, direct, fakes
):
    Model, _ = fakes
    _clinic(publish)
    db.commit()
    wrong = "روغتیايي مرکز د سهار په ۱۰ بجو خلاصېږي."
    r = _ask(db, teachers, settings, direct, Q_CLINIC, Model(answering(wrong)))
    assert r.outcome == "unsupported_number" and r.answer_ps is None


def test_direct_reaches_english_guides_through_the_same_model(
    db, teachers, settings, guides_published, direct, fakes
):
    Model, Tr = fakes
    model, tr = Model(answering(A_ORS_PS)), Tr()
    r = _ask(db, teachers, settings, direct, Q_ORS, model, tr)
    assert r.outcome == "answered" and tr.calls == 0
    assert r.question_en == PS_EN[Q_ORS]  # shown to the helper
    assert [p.title for p in r.cited] == ["Diarrhoea and ORS"]
    assert r.answer_ps == A_ORS_PS
    assert any("Lady Health Worker" in x["en"] for x in r.referrals)
    # One request to render the question for search, one to answer in Pashto.
    assert model.calls == 2 and Q_ORS in model.requests[1].user


def test_direct_emergency_asks_no_model(db, teachers, settings, publish, direct, fakes):
    Model, _ = fakes
    _clinic(publish)
    db.commit()
    model = Model(answering(A_CLINIC))
    r = _ask(db, teachers, settings, direct, "زما زوی بې هوښه دی", model)
    assert r.outcome == "emergency" and model.calls == 0


def test_direct_answer_and_rating_through_the_pages(
    client, app, db, teachers, publish, direct, fakes
):
    Model, _ = fakes
    _clinic(publish)
    db.commit()
    app.state.helpdesk_config = HelpdeskConfig(enabled=True)
    app.state.ai_config, app.state.ai_provider = direct, Model(answering(A_CLINIC))
    _signin(client, db)
    r = client.post("/helpdesk", data={"question": Q_CLINIC})
    assert A_CLINIC in r.text and "From these guides" in r.text
    assert "Pashto keeps the meaning of the English" not in r.text  # no translator to rate
    assert "Direct Pashto answer" in r.text
    row = db.scalars(select(HelpdeskQuestion)).one()
    client.post(f"/helpdesk/q/{row.id}/rate", data={"answer_ok": "yes"})
    db.expire_all()
    assert desk.ratings(db)["answers"] == {
        "fake-llm-1|direct": {"rated": 1, "usable": 1, "critical": 0}
    }
