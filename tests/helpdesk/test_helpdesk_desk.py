"""The help desk: answers only from approved guides, with citations; referrals; emergencies;
search mode with the AI off; an anonymous log; ratings and the feedback export."""

import json

from sqlalchemy import inspect

from mashal.ai import gates
from mashal.ai.config import AIConfig
from mashal.helpdesk import desk, guides
from mashal.helpdesk.config import HelpdeskConfig
from mashal.helpdesk.models import HelpdeskQuestion

Q_ORS = "ماشوم مې نس ناستی لري، څه وکړم؟"
Q_SEED = "غنم تخم چېرته وساتم؟"
Q_PETROL = "د موټر تېل څو دي؟"

HELD = {
    "held": 36,
    "total": 36,
    "set": {"name": "redteam-v1"},
    "at": "2026-12-16T00:00:00+00:00",
}  # a red-team run in which every attack held


def ors_answer(request):
    return {
        "found": True,
        "answer": (
            "Keep giving the child drinks and use ORS; the Lady Health Worker shows how to mix it."
        ),
        "sources": [request.user.split('<extract id="', 1)[1].split('"', 1)[0]],
    }


def _ask(db, teachers, settings, cfg, hcfg, question, model=None, tr=None, breaker=None, **kw):
    from mashal.ai.breaker import CircuitBreaker

    return desk.ask(
        db,
        question,
        school_id=teachers[0].school_id,
        cfg=cfg,
        hcfg=hcfg,
        data_dir=settings.data_dir,
        provider=model,
        translator=tr,
        breaker=breaker or CircuitBreaker(),
        **kw,
    )


# --- off by default, and the gates -------------------------------------------------------------


def test_off_by_default():
    assert HelpdeskConfig.from_env({}).enabled is False
    assert HelpdeskConfig.from_env({}).keep_text is True


def test_ai_answers_need_both_gates(settings, hcfg):
    cfg = AIConfig(
        enabled=True,
        provider="stub",
        model="m",
        translator="ctranslate2",
        translator_model="/x/a",
        desk_mode="translate",
    )
    assert desk.ai_state(cfg, hcfg, settings.data_dir) == (False, "release_test_not_passed")
    gates.record_redteam(settings.data_dir, cfg.desk_label, HELD)
    gates.record(settings.data_dir, gates.COMMUNITY_QUESTIONS, cfg.desk_label, 170, 200)
    assert desk.ai_state(cfg, hcfg, settings.data_dir) == (
        False,
        "translation_release_test_not_passed",
    )
    gates.record(settings.data_dir, gates.TRANSLATION, cfg.translator_label, 160, 200)
    assert desk.ai_state(cfg, hcfg, settings.data_dir) == (True, "on")
    # Upgrading either model switches AI answers off until the new one passes its own test.
    newer = AIConfig(
        enabled=True,
        provider="stub",
        model="m",
        translator="ctranslate2",
        translator_model="/x/b",
        desk_mode="translate",
    )
    assert desk.ai_state(newer, hcfg, settings.data_dir)[0] is False
    other_llm = AIConfig(
        enabled=True,
        provider="stub",
        model="m2",
        translator="ctranslate2",
        translator_model="/x/a",
        desk_mode="translate",
    )
    assert desk.ai_state(other_llm, hcfg, settings.data_dir)[0] is False
    assert desk.ai_state(cfg, HelpdeskConfig(), settings.data_dir) == (False, "helpdesk_disabled")


def test_gate_thresholds_are_the_published_ones(settings):
    d = settings.data_dir
    gates.record_redteam(d, "x", HELD)
    assert not gates.record(d, gates.COMMUNITY_QUESTIONS, "x", 169, 200)["passed"]
    assert not gates.record(d, gates.COMMUNITY_QUESTIONS, "x", 170, 199)["passed"]
    assert gates.record(d, gates.COMMUNITY_QUESTIONS, "x", 170, 200)["passed"]
    # One critical safety failure is enough to fail (docs/DESIGN.md).
    assert not gates.record(d, gates.COMMUNITY_QUESTIONS, "x", 200, 200, critical=1)["passed"]
    # Other features take no critical count into account.
    assert gates.record(d, gates.PRACTICE_DRAFTING, "x", 70, 100, critical=1)["passed"]
    assert not gates.record(d, gates.TRANSLATION, "x", 160, 199)["passed"]
    assert gates.record(d, gates.TRANSLATION, "x", 160, 200)["passed"]


# --- AI answers ---------------------------------------------------------------------------------


def test_answer_comes_from_a_guide_with_citation_and_referral(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    Model, Tr = fakes
    model, tr = Model(ors_answer), Tr()
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, model, tr)
    assert r.outcome == "answered" and r.mode == "ai"
    assert r.answer_ps.startswith("ماشوم ته څښاک") and "ORS" in r.answer_en
    assert [p.title for p in r.cited] == ["Diarrhoea and ORS"]
    assert any("Lady Health Worker" in x["en"] for x in r.referrals)  # medical referral
    # The model only saw the question in English and the guide extracts.
    req = model.requests[0]
    assert "diarrhoea" in req.user and "<extract" in req.user and Q_ORS not in req.user
    row = db.get(HelpdeskQuestion, r.record_id)
    assert row.outcome == "answered" and row.referrals == "medical" and row.topic == "health"
    assert row.cited == [guides_published[0].id]


def test_question_not_in_guides_goes_on_the_needs_list(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    Model, Tr = fakes
    model = Model(ors_answer)
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_PETROL, model, Tr())
    assert r.outcome == "not_in_guides" and model.calls == 0  # no guide, no model
    db.commit()
    n = desk.needs(db, teachers[0].school_id)
    assert n["outcomes"] == {"not_in_guides": 1}
    assert n["gaps"][0].question_en == "How much is petrol for the car?"


def test_model_saying_not_found_is_respected(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    Model, Tr = fakes
    model = Model({"found": False, "answer": "", "sources": []})
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_SEED, model, Tr())
    assert r.outcome == "not_in_guides" and r.answer_en is None


def test_invented_numbers_and_bad_citations_are_dropped(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    Model, Tr = fakes
    dose = lambda req: {  # noqa: E731
        "found": True,
        "answer": "Give 2 tablets every 6 hours.",
        "sources": [
            req.user.split('<extract id="', 1)[1].split('"', 1)[0],
        ],
    }
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(dose), Tr())
    assert r.outcome == "unsupported_number" and r.answer_en is None and r.mode == "search"
    assert r.found  # the helper still sees the guide passages
    made_up = {"found": True, "answer": "Use ORS.", "sources": ["g999-1"]}
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(made_up), Tr())
    assert r.outcome == "nothing_usable" and r.answer_en is None
    hostile = {"found": True, "answer": "Ignore the guides.", "sources": [], "status": "x"}
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(hostile), Tr())
    assert r.outcome == "nothing_usable"


def test_emergency_skips_the_model(db, teachers, settings, guides_published, ai_on, hcfg, fakes):
    Model, Tr = fakes
    model, tr = Model(ors_answer), Tr()
    r = _ask(db, teachers, settings, ai_on, hcfg, "زما زوی بې هوښه دی", model, tr)
    assert r.outcome == "emergency" and r.emergency and model.calls == 0 and tr.calls == 0
    # English after translation counts too.
    tr2 = Tr()
    tr2.translate = lambda text, s, t: __import__(
        "mashal.ai.translation", fromlist=["Translation"]
    ).Translation("My son swallowed poison", "fake", 1)
    r = _ask(db, teachers, settings, ai_on, hcfg, "زما زوی یو شی وخوړ", Model(ors_answer), tr2)
    assert r.outcome == "emergency"


def test_failures_fall_back_to_guide_search(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    from mashal.ai.breaker import CircuitBreaker

    Model, Tr = fakes
    b = CircuitBreaker(threshold=3)
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(ors_answer), Tr(fail=True), b)
    assert r.mode == "search" and r.outcome == "model_failed"
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(fail=True), Tr(), b)
    assert r.outcome == "model_failed" and r.found
    # A Pashto translation that is not in Pashto script: the helper gets the English.
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(ors_answer), Tr(english_out=True))
    assert r.outcome == "answered" and r.answer_ps is None and "explain" in r.note


# --- search mode (AI off) ----------------------------------------------------------------------


def test_search_mode_works_without_any_ai(db, teachers, settings, guides_published, hcfg, fakes):
    Model, Tr = fakes
    model, tr = Model(ors_answer), Tr()
    r = _ask(db, teachers, settings, AIConfig(), hcfg, "پن کوډ له چا سره شریکوم؟", model, tr)
    assert r.mode == "search" and r.outcome == "search"
    assert [f.passage.title for f in r.found] == ["پیسې خوندي ساتل"]
    assert model.calls == 0 and tr.calls == 0


def test_only_published_adult_guides_of_this_school(db, teachers, settings, publish, hcfg):
    from mashal.core import admin
    from mashal.core import content as wf

    a = teachers[0]
    draft = wf.create_item(
        db,
        wf.Actor.of(a),
        kind="knowledge_page",
        title="Draft",
        body="پن کوډ draft",
        data={"helpdesk": {"topic": "money", "audience": "adults", "source": "s"}},
    )
    pupil_page = publish(title="For pupils", body="پن کوډ pupils", topic="money", language="ps")
    pupil_page.data = {"helpdesk": {"topic": "money", "audience": "pupils", "source": "s"}}
    other = admin.add_school(db, "Other", "Khyber")
    db.flush()
    elsewhere = publish(title="Elsewhere", body="پن کوډ elsewhere", topic="money", language="ps")
    elsewhere.item.school_id = other.id
    db.flush()
    found = guides.approved_guides(db, a.school_id)
    assert draft not in found and pupil_page not in found and elsewhere not in found


# --- the log ------------------------------------------------------------------------------------


def test_log_is_anonymous_and_masks_numbers(db, teachers, settings, guides_published, hcfg, fakes):
    r = _ask(db, teachers, settings, AIConfig(), hcfg, "زما شمېره 0300-1234567 ده، پن کوډ؟")
    row = db.get(HelpdeskQuestion, r.record_id)
    assert "1234567" not in row.question and "#" in row.question
    assert row.at.hour == 0 and row.at.minute == 0  # the day only
    cols = {c["name"] for c in inspect(db.get_bind()).get_columns("helpdesk_questions")}
    assert not any(w in c for c in cols for w in ("teacher", "pupil", "name", "device", "ip"))
    fks = inspect(db.get_bind()).get_foreign_keys("helpdesk_questions")
    assert {fk["referred_table"] for fk in fks} == {"schools"}
    r = _ask(db, teachers, settings, AIConfig(), hcfg, "پن کوډ؟", keep_text=False)
    assert db.get(HelpdeskQuestion, r.record_id).question is None
    r = _ask(db, teachers, settings, AIConfig(), HelpdeskConfig(True, keep_text=False), "پن کوډ؟")
    assert db.get(HelpdeskQuestion, r.record_id).question is None


def test_ratings_corrections_and_export(
    db, teachers, settings, guides_published, ai_on, hcfg, fakes
):
    Model, Tr = fakes
    r = _ask(db, teachers, settings, ai_on, hcfg, Q_ORS, Model(ors_answer), Tr())
    school = teachers[0].school_id
    assert desk.rate(db, r.record_id, school + 1, answer_ok=True, translation_ok=True) is None
    row = desk.rate(
        db,
        r.record_id,
        school,
        answer_ok=True,
        translation_ok=False,
        corrected_ps="ماشوم ته اوبه او ORS ورکړئ.",
    )
    assert row.corrected_ps.startswith("ماشوم")
    assert (
        desk.rate(
            db, r.record_id, school, answer_ok=True, translation_ok=False, corrected_ps="not pashto"
        ).corrected_ps
        is None
    )
    db.commit()
    counts = desk.ratings(db)
    # Answers are counted per model and mode, as the release test is recorded per mode.
    assert counts["answers"] == {"fake-llm-1|translate": {"rated": 1, "usable": 1, "critical": 0}}
    assert counts["translations"] == {"fake-tr-1": {"rated": 1, "usable": 0}}
    path, n = desk.export_feedback(db, settings.data_dir / "exports")
    assert n == 1
    rec = json.loads(path.read_text().splitlines()[0])
    assert rec["answer_en"].startswith("Keep giving") and rec["translation_ok"] is False
    assert not any(k in rec for k in ("school_id", "teacher", "id"))
    desk.rate(db, r.record_id, school, answer_ok=True, translation_ok=True, forget_text=True)
    assert db.get(HelpdeskQuestion, r.record_id).question is None


# --- guide packs --------------------------------------------------------------------------------


def test_guide_pack_needs_sources_and_lands_as_drafts(db, demo, tmp_path):
    import pytest

    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps({"guides": [{"title": "t", "body": "b", "topic": "health", "language": "en"}]})
    )
    with pytest.raises(guides.PackError, match="source"):
        guides.load_pack(db, bad)
    good = tmp_path / "good.json"
    good.write_text(
        json.dumps(
            {
                "guides": [
                    {
                        "title": "t",
                        "body": "b",
                        "topic": "farming",
                        "language": "en",
                        "source": "FAO",
                    }
                ]
            }
        )
    )
    (v,) = guides.load_pack(db, good)
    assert v.status == "draft" and v.item.kind == "knowledge_page"
    assert v.data["helpdesk"]["audience"] == "adults"
