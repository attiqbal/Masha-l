from sqlalchemy import select

from mashal.ai import gates
from mashal.ai.__main__ import main as ai_cli
from mashal.core.content_models import ContentVersion
from mashal.core.models import Teacher


def _signin(client, db, name="Teacher A"):
    t = db.scalars(select(Teacher).where(Teacher.name == name)).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})


def test_page_says_off_and_offers_writing_by_hand(client, db, passage):
    _signin(client, db)
    r = client.get("/ai/practice")
    assert r.status_code == 200
    assert "switched off" in r.text and "/teacher/content/new" in r.text
    r = client.post("/ai/practice", data={"source_id": passage.id, "count": 3})
    assert r.status_code == 303 and "/ai/practice?error=" in r.headers["location"]
    assert db.scalars(select(ContentVersion).where(ContentVersion.ai_drafted)).all() == []


def test_teachers_only(client, passage):
    r = client.get("/ai/practice")
    assert r.status_code in (302, 303, 307)
    r = client.post("/ai/practice", data={"source_id": passage.id})
    assert r.status_code in (302, 303, 307)


def test_draft_with_the_stub_model_lands_in_review_page(client, app, db, passage, ai_on):
    app.state.ai_config = ai_on
    _signin(client, db)
    page = client.get("/ai/practice").text
    assert "Draft questions" in page and "زمری او مڼې" in page
    r = client.post("/ai/practice", data={"source_id": passage.id, "count": 2})
    assert r.status_code == 303
    show = client.get(r.headers["location"]).text
    assert "AI draft: needs 2 teachers" in show
    db.expire_all()
    v = db.scalars(select(ContentVersion).where(ContentVersion.ai_drafted)).one()
    assert v.status == "draft" and len(v.data["questions"]) == 2


def test_status_endpoint(client, app, ai_on):
    assert client.get("/ai/status").json()["enabled"] is False
    app.state.ai_config = ai_on
    s = client.get("/ai/status").json()
    assert s["features"] == ["practice_drafting"]
    assert s["reasons"]["reading_assist"] == "not_built"


def test_cli_records_a_gate(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MASHAL_AI_PROVIDER", "stub")
    assert ai_cli(["gate", "practice_drafting", "--usable", "60", "--rated", "100"]) == 1
    assert "NOT PASSED" in capsys.readouterr().out
    assert ai_cli(["gate", "practice_drafting", "--usable", "75", "--rated", "100"]) == 0
    assert gates.passed(tmp_path, "practice_drafting", "stub:default")
    assert ai_cli(["status"]) == 0
