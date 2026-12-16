"""Help-desk pages, and the rules that keep the desk in its place, checked in the code itself."""

import ast
from pathlib import Path

from sqlalchemy import select

import mashal.helpdesk
from mashal.core.models import Teacher
from mashal.helpdesk.config import HelpdeskConfig
from mashal.helpdesk.models import HelpdeskQuestion

HELPDESK_DIR = Path(mashal.helpdesk.__file__).parent


def _signin(client, db, name="Teacher A"):
    t = db.scalars(select(Teacher).where(Teacher.name == name)).one()
    client.post("/teacher/signin", data={"teacher_id": t.id, "pin": "1234"})


def test_closed_unless_switched_on(client, db, demo):
    _signin(client, db)
    assert client.get("/helpdesk").status_code == 404


def test_staff_only(client, app, demo):
    app.state.helpdesk_config = HelpdeskConfig(enabled=True)
    assert client.get("/helpdesk").status_code in (302, 303, 307)


def test_never_on_a_pupil_tablet(client, app, db, demo):
    app.state.helpdesk_config = HelpdeskConfig(enabled=True)
    _signin(client, db)
    client.cookies.set("mashal_device", "anything")
    assert client.get("/helpdesk").status_code == 403
    assert client.post("/helpdesk", data={"question": "x"}).status_code == 403
    client.cookies.delete("mashal_device")
    client.cookies.set("mashal_pupil", "anything")
    assert client.get("/helpdesk").status_code == 403


def test_search_mode_page_shows_guide_and_referral(client, app, db, guides_published):
    app.state.helpdesk_config = HelpdeskConfig(enabled=True)
    _signin(client, db)
    page = client.get("/helpdesk").text
    assert "Guide search only" in page
    r = client.post("/helpdesk", data={"question": "د بانک پن کوډ؟", "keep_text": "true"})
    assert r.status_code == 200 and "پیسې خوندي ساتل" in r.text
    assert f"/helpdesk/guide/{guides_published[2].id}" in r.text
    r = client.post("/helpdesk", data={"question": "ماشوم مې تبه لري"})
    assert "Lady Health Worker" in r.text  # medical referral, no AI needed
    r = client.post("/helpdesk", data={"question": "زما زوی بې هوښه دی"})
    assert 'role="alert"' in r.text
    guide = client.get(f"/helpdesk/guide/{guides_published[2].id}")
    assert guide.status_code == 200 and "Test source" in guide.text
    needs = client.get("/helpdesk/needs").text
    assert "What people need" in needs and "emergency" in needs


def test_ai_answer_and_rating_through_the_pages(client, app, db, guides_published, ai_on, fakes):
    Model, Tr = fakes

    def answer(req):
        key = req.user.split('<extract id="', 1)[1].split('"', 1)[0]
        return {
            "found": True,
            "answer": (
                "Keep giving the child drinks and use ORS; the Lady Health Worker shows how to "
                "mix it."
            ),
            "sources": [key],
        }

    app.state.helpdesk_config = HelpdeskConfig(enabled=True)
    app.state.ai_config, app.state.ai_provider, app.state.ai_translator = ai_on, Model(answer), Tr()
    _signin(client, db)
    assert "AI answers are on" in client.get("/helpdesk").text
    r = client.post("/helpdesk", data={"question": "ماشوم مې نس ناستی لري، څه وکړم؟"})
    assert "ماشوم ته څښاک" in r.text and "Diarrhoea and ORS" in r.text
    row = db.scalars(select(HelpdeskQuestion)).one()
    r = client.post(f"/helpdesk/q/{row.id}/rate", data={"answer_ok": "yes", "translation_ok": "no"})
    assert r.status_code == 303
    db.expire_all()
    row = db.get(HelpdeskQuestion, row.id)
    assert (row.answer_ok, row.translation_ok) == (True, False)
    client.post(f"/helpdesk/q/{row.id}/rate", data={"answer_ok": "unsafe"})
    db.expire_all()
    row = db.get(HelpdeskQuestion, row.id)
    assert (row.answer_ok, row.unsafe) == (False, True)
    assert client.get("/helpdesk/status").json() == {
        "open": True,
        "ai_answers": True,
        "reason": "on",
    }


# --- the code itself --------------------------------------------------------------------------

FORBIDDEN_IMPORTS = ("mashal.reading_check", "mashal.library", "mashal.subjects")
FORBIDDEN_NAMES = {"Pupil", "GuardianConsent", "SchoolClass", "has_consent", "current_pupil"}
WORKFLOW_STEPS = {"submit_for_review", "review", "publish", "retire", "approve", "new_version"}


def _trees():
    files = sorted(HELPDESK_DIR.glob("*.py"))
    assert len(files) >= 7
    return [(f, ast.parse(f.read_text(), filename=str(f))) for f in files]


def test_helpdesk_never_reads_pupil_data():
    for f, tree in _trees():
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mod = node.module if isinstance(node, ast.ImportFrom) else ""
                names = [a.name for a in node.names]
                for m in [mod or "", *names]:
                    assert not m.startswith(FORBIDDEN_IMPORTS), f"{f.name} imports {m}"
                assert not FORBIDDEN_NAMES & set(names), f"{f.name} imports pupil data"


def test_helpdesk_never_moves_content_and_only_loads_guides_as_drafts():
    creators = []
    for f, tree in _trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
                assert name not in WORKFLOW_STEPS, f"{f.name}:{node.lineno} calls {name}"
                if name == "create_item":
                    creators.append(f.name)
    # Only the guide-pack loader creates content, as system drafts that teachers approve.
    assert creators == ["guides.py"]


def test_adult_guides_are_never_exported_as_pupil_content(db, guides_published, tmp_path):
    from mashal.core.kolibri import export_channel

    assert export_channel(db, tmp_path) == 0
