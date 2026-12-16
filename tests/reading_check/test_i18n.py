"""Every teacher-page string is translatable, and the Pashto locale is complete."""

import re
import string
from pathlib import Path

import pytest

from mashal.reading_check import comprehension, guidance, i18n
from mashal.reading_check.scoring import BAND_LABELS, NEXT_STEPS
from mashal.reading_check.web import PAGE

TEMPLATES = Path(i18n.__file__).parents[1] / "web" / "templates" / "reading_check"
CALL = re.compile(r"""\bt\(\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")


def used_strings() -> set[str]:
    found = set()
    for f in TEMPLATES.glob("*.html"):
        for m in CALL.finditer(f.read_text(encoding="utf-8")):
            found.add(m.group(1) if m.group(1) is not None else m.group(2))
    extra = set(BAND_LABELS.values()) | set(NEXT_STEPS.values()) | set(guidance.strings())
    extra |= set(comprehension.LEVEL_LABELS.values())
    return found | extra | set(PAGE["ROUND_LABELS"].values())


def fields(s: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(s) if name}


def test_every_used_string_is_in_the_english_catalogue():
    assert used_strings() <= set(i18n.source_strings())


def test_english_catalogue_has_no_unused_strings():
    assert set(i18n.source_strings()) <= used_strings()


def test_pashto_covers_every_string_with_the_same_placeholders():
    ps = i18n.catalogue("ps")
    for msgid in i18n.source_strings():
        assert msgid in ps, msgid
        assert ps[msgid]["text"].strip(), msgid
        assert fields(ps[msgid]["text"]) == fields(msgid), msgid
        assert ps[msgid]["status"] in {"draft", "reviewed"}, msgid


def test_pashto_text_is_in_arabic_script():
    for msgid, entry in i18n.catalogue("ps").items():
        assert re.search(r"[؀-ۿ]", entry["text"]), msgid


def test_missing_key_falls_back_to_english():
    assert i18n.translate("ps", "Not in any catalogue {x}", x=1) == "Not in any catalogue 1"
    assert i18n.translate("en", "Grade {grade}", grade=5) == "Grade 5"


def test_pick_lang():
    assert i18n.pick_lang(None, None) == "en"
    assert i18n.pick_lang("ps", None) == "ps"
    assert i18n.pick_lang(None, "ps") == "ps"
    assert i18n.pick_lang("en", "ps") == "en"
    assert i18n.pick_lang("xx", "yy") == "en"


# --- pages ------------------------------------------------------------------------------------


def _pashto(client):
    r = client.get("/reading-check/lang?to=ps&next=/reading-check/")
    assert r.status_code == 303
    assert r.headers["location"] == "/reading-check/"
    return client


def test_pages_switch_to_pashto_and_rtl(signed_in, grade5, pupils5, passage):
    en = signed_in.get("/reading-check/")
    assert 'dir="ltr"' in en.text and "Reading checks" in en.text
    _pashto(signed_in)
    urls = [
        "/reading-check/",
        f"/reading-check/classes/{grade5.id}",
        f"/reading-check/pupils/{pupils5[0].id}",
        f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={passage.id}",
    ]
    for url in urls:
        r = signed_in.get(url)
        assert r.status_code == 200, url
        assert '<html lang="ps" dir="rtl">' in r.text, url
        assert "د لوستلو ازموینې" in r.text, url
    run = signed_in.get(urls[-1]).text
    assert "Tap marks an error" not in run
    assert "کېکاږل تېروتنه پۀ نښه کوی" in run


def test_saved_result_page_in_pashto(signed_in, pupils5, passage):
    _pashto(signed_in)
    r = signed_in.post(
        "/reading-check/results",
        data={
            "pupil_id": pupils5[0].id,
            "passage_id": passage.id,
            "last_word": 20,
            "seconds": 60,
            "errors": "1,2",
        },
    )
    page = signed_in.get(r.headers["location"]).text
    assert "خوندی شو" in page
    assert "لارښوونیزه" in page  # instructional band, 18/20
    assert "پۀ همدې کچه تمرین ته دوام ورکړئ." in page


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example/", "/teacher"])
def test_language_switch_only_redirects_inside_reading_check(client, target):
    r = client.get(f"/reading-check/lang?to=ps&next={target}")
    assert r.headers["location"] == "/reading-check/"


def test_unknown_language_rejected(client):
    assert client.get("/reading-check/lang?to=fr").status_code == 422


def test_translations_page_lists_drafts(signed_in):
    r = signed_in.get("/reading-check/translations")
    assert r.status_code == 200
    n = len(i18n.source_strings())
    drafts = sum(1 for e in i18n.catalogue("ps").values() if e["status"] != "reviewed")
    assert f"Drafts to review: {drafts} of {n}" in r.text


def test_translations_page_needs_a_teacher(client):
    assert client.get("/reading-check/translations").headers["location"] == "/teacher/signin"


def test_language_switch_keeps_the_page_it_was_on(signed_in, pupils5, passage):
    """Switching language while marking a check comes back to the same pupil and passage."""
    page = f"/reading-check/run?pupil_id={pupils5[0].id}&passage_id={passage.id}"
    html = signed_in.get(page).text
    link = re.search(r'href="([^"]*/reading-check/lang\?[^"]*)"', html).group(1)
    r = signed_in.get(link.replace("&amp;", "&"), follow_redirects=False)
    assert r.headers["location"] == page
    assert signed_in.get(r.headers["location"]).status_code == 200
