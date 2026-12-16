"""Reading comfort: text size, high contrast and talking buttons for weak readers."""

import re
from pathlib import Path

from sqlalchemy import select

from mashal.core.models import Teacher
from mashal.library import comfort, strings
from mashal.web import STATIC_DIR


def _teacher(db, name):
    return db.scalars(select(Teacher).filter_by(name=name)).one()


def test_pages_carry_the_pupils_choices_and_the_panel(client, pupil):
    page = client.get("/library/").text
    assert '<html lang="ps" dir="rtl" data-size="0">' in page
    assert "data-comfort" in page and 'data-pref-size="2"' in page
    assert 'button class="say"' not in page  # talking buttons are off by default


def test_pupil_changes_prefs_and_they_follow_to_every_page(client, db, pupil):
    r = client.post("/library/api/prefs", json={"text_size": 2, "high_contrast": True})
    assert r.json() == {"text_size": 2, "high_contrast": True, "talking": False}
    for path in ["/library/", "/library/practice", "/library/money", "/library/letters"]:
        assert 'data-size="2" data-contrast="high"' in client.get(path).text, path
    assert client.post("/library/api/prefs", json={"text_size": 5}).status_code == 422
    # A partial change keeps the rest.
    client.post("/library/api/prefs", json={"high_contrast": False})
    assert comfort.prefs_of(db, pupil).text_size == 2


def test_prefs_need_a_signed_in_pupil(client, demo):
    assert client.post("/library/api/prefs", json={"text_size": 1}).status_code in (303, 401)


def test_teacher_sets_prefs_for_a_pupil_they_teach(client, db, pupil):
    a = _teacher(db, "Teacher A")
    client.post("/teacher/signin", data={"teacher_id": a.id, "pin": "1234"})
    assert "Reading comfort" in client.get(f"/library/teacher/pupils/{pupil.id}").text
    r = client.post(
        f"/library/teacher/pupils/{pupil.id}/prefs",
        data={"text_size": 1, "talking": "true"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    p = comfort.prefs_of(db, pupil)
    assert (p.text_size, p.high_contrast, p.talking, p.set_by) == (1, False, True, "teacher")
    # Teacher B teaches Grade 6 only: not this Grade 5 pupil.
    b = _teacher(db, "Teacher B")
    client.post("/teacher/signin", data={"teacher_id": b.id, "pin": "1234"})
    assert client.post(f"/library/teacher/pupils/{pupil.id}/prefs", data={}).status_code == 404


def test_talking_buttons_play_teacher_recordings(client, db, pupil, tmp_path, app):
    head = _teacher(db, "Head Teacher")
    client.post("/teacher/signin", data={"teacher_id": head.id, "pin": "1234"})
    r = client.post(
        "/library/teacher/voices/practice",
        files={"audio": ("practice.webm", b"\x1aE\xdf\xa3 webm", "audio/webm")},
        follow_redirects=False,
    )
    assert r.status_code == 303
    client.post(
        "/library/teacher/voices/which_word",
        files={"audio": ("q.webm", b"\x1aE\xdf\xa3 q", "audio/webm")},
    )
    voices = client.get("/library/teacher/voices").text
    assert "2 of" in voices and "/library/teacher/voices/practice/audio" in voices
    # Not a sound file, or no such label: refused.
    r = client.post(
        "/library/teacher/voices/practice",
        files={"audio": ("x.exe", b"MZ", "application/octet-stream")},
        follow_redirects=False,
    )
    assert "error=" in r.headers["location"]
    assert comfort.all_clips(db)["practice"].file.endswith(".webm")

    # The pupil sees no speakers until talking buttons are on.
    from tests.library.conftest import sign_in

    sign_in(client, db, "ملالۍ")
    assert 'class="say"' not in client.get("/library/").text
    client.post("/library/api/prefs", json={"talking": True})
    page = client.get("/library/").text
    m = re.search(r'class="say" data-say="(/library/voice/[^"]+)"', page)
    assert m and "data-talking" in page
    clip = client.get(m.group(1))
    assert clip.status_code == 200 and clip.content == b"\x1aE\xdf\xa3 webm"
    assert "immutable" in clip.headers["cache-control"]
    practice = client.get("/library/practice").text
    assert "data-v-which-word=" in practice and "data-v-first-letter" not in practice


def test_a_clip_is_dropped_when_its_label_changes(db, demo, monkeypatch, tmp_path):
    head = _teacher(db, "Head Teacher")
    comfort.save_clip(db, tmp_path, head, "practice", "p.ogg", b"OggS")
    assert "practice" in comfort.voice_urls(db)
    monkeypatch.setitem(strings.UI, "practice", ("تمرینونه", "Practice"))
    assert "practice" not in comfort.voice_urls(db)
    comfort.delete_clip(db, tmp_path, "practice")
    assert not list(Path(tmp_path, "media", "ui_voice").iterdir())


def _hex(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    return [int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)]


def _lum(c):
    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (ch(v) for v in _hex(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_colours_meet_wcag_contrast():
    base = (STATIC_DIR / "base.css").read_text()
    lib = (STATIC_DIR / "library" / "library.css").read_text()
    root = base.split(":root {")[1].split("}")[0]
    var = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-f]{3,6})\b", root))
    var |= dict(re.findall(r"--([a-z]+): (#[0-9a-f]{3,6})\b", lib.split("\n")[2]))
    # Normal text (AA, 4.5:1): ink and muted text on the page and on cards; white on buttons
    # and on the app bar; links on the page.
    assert contrast(var["ink"], var["bg"]) >= 4.5
    assert contrast(var["muted"], var["bg"]) >= 4.5
    assert contrast(var["muted"], var["surface"]) >= 4.5
    assert contrast("#ffffff", var["brand"]) >= 4.5
    assert contrast("#ffffff", var["brand-dark"]) >= 7
    assert contrast(var["brand-dark"], var["bg"]) >= 4.5  # links
    # State words on their own soft fills (badges and notes).
    for state in ("ok", "info", "attn", "bad"):
        assert contrast(var[state], var[f"{state}-soft"]) >= 4.5, state
    high = dict(
        re.findall(r"--([a-z]+): (#[0-9a-f]{3,6})", lib.split('[data-contrast="high"] {')[1])
    )
    # High contrast (AAA, 7:1).
    assert contrast(high["ink"], high["bg"]) >= 7
    assert contrast(high["muted"], high["bg"]) >= 7
    assert contrast("#ffffff", high["accent"]) >= 7
    assert contrast("#000000", high["hi"]) >= 7  # the read-along highlight
