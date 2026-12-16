"""The geography pack: every file loads, every map is drawn from approved words, borders are
flagged, and the village grid references in the lessons and quizzes match the map."""

import json
import re

import pytest

from mashal.subjects import packs, registry
from mashal.subjects.geography import SUBJECT, maps

FILES = sorted(packs.pack_dir("geography").glob("*.json"))


def _entry(path):
    return packs.read_pack_file("geography", path)


def test_subject_is_registered_with_its_own_landing_page():
    assert registry.get("geography") == SUBJECT
    assert SUBJECT.url == "/subjects/geography/maps"
    assert SUBJECT.dir == "rtl"


def test_pack_has_lessons_and_quizzes_for_both_grades():
    entries = [_entry(p) for p in FILES]
    kinds = {(e["kind"], e["grade"]) for e in entries}
    assert {("lesson", 5), ("lesson", 6), ("quiz", 5), ("quiz", 6)} <= kinds
    assert len(entries) >= 20


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_every_file_is_valid_cited_and_flagged_for_pashto_review(path):
    e = _entry(path)
    data = e["data"]
    assert data["sources"], "every item cites its sources"
    assert "pashto_native_review" in data["review_flags"]
    if e["kind"] == "lesson":
        assert data["curriculum"], "every lesson names its curriculum outcomes"
        assert data["text_en"].strip()
        assert maps.check_lesson(data) == []
        assert e["body"].strip()


@pytest.mark.parametrize("map_id", sorted(maps.maps()))
def test_maps_exist_have_no_words_and_need_no_network(map_id):
    spec = maps.maps()[map_id]
    svg = spec.svg()
    assert svg.startswith("<svg") and spec.keys()
    assert "http://" not in svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "https://" not in svg
    # The only text in a map is grid numbers: every name comes from an approved lesson.
    for text in re.findall(r"<text[^>]*>([^<]*)</text>", svg):
        assert text.isdigit(), text


def test_border_lessons_are_flagged_and_name_the_disputed_area():
    on_pakistan = 0
    for path in FILES:
        data = _entry(path)["data"]
        m = maps.map_of(data)
        if m and maps.maps()[m["id"]].sensitive:
            assert "sensitive_border" in data["review_flags"]
            assert maps.needs_border_review(data)
            assert m["notes"]
        if m and m["id"] == "pakistan":
            on_pakistan += 1
            assert "jk-disputed" in m["hotspots"]
            assert any("امنیت شورا" in n for n in m["notes"])  # the UNSC note
    assert on_pakistan >= 5


def test_pakistan_map_draws_official_map_features():
    keys = maps.maps()["pakistan"].keys()
    assert {
        "kp",
        "punjab",
        "sindh",
        "balochistan",
        "ict",
        "gb",
        "ajk",
        "jk-disputed",
        "junagadh",
    } <= keys
    svg = maps.maps()["pakistan"].svg()
    assert 'id="loc"' in svg  # the Line of Control, drawn red and dotted by geo.css


def test_lesson_rules_catch_problems():
    good = {
        "map": {
            "id": "village",
            "hotspots": {"school": {"name": "ښوونځی", "fact": "x"}},
            "notes": [],
        },
        "map_questions": [{"prompt": "?", "answer": "school"}],
    }
    assert maps.check_lesson(good) == []
    bad_key = json.loads(json.dumps(good))
    bad_key["map"]["hotspots"]["atlantis"] = {"name": "x", "fact": "y"}
    assert any("atlantis" in p for p in maps.check_lesson(bad_key))
    bad_answer = json.loads(json.dumps(good))
    bad_answer["map_questions"][0]["answer"] = "mosque"
    assert maps.check_lesson(bad_answer)
    no_note = {
        "map": {
            "id": "pakistan",
            "notes": [],
            "hotspots": {"jk-disputed": {"name": "x", "fact": "y"}},
        },
        "review_flags": ["sensitive_border"],
    }
    assert any("official map note" in p for p in maps.check_lesson(no_note))
    no_flag = {"map": {"id": "kp", "notes": ["n"], "hotspots": {"kp": {"name": "x", "fact": "y"}}}}
    assert any("sensitive_border" in p for p in maps.check_lesson(no_flag))
    no_jk = {
        "map": {"id": "pakistan", "notes": ["n"], "hotspots": {"kp": {"name": "x", "fact": "y"}}},
        "review_flags": ["sensitive_border"],
    }
    assert any("jk-disputed" in p for p in maps.check_lesson(no_jk))
    assert maps.check_lesson({"map": {"id": "mars", "hotspots": {}}}) == ["unknown map 'mars'"]


_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def test_village_grid_references_match_the_drawn_map():
    svg = maps.maps()["village"].svg()
    drawn = dict(re.findall(r'data-key="([a-z-]+)"[^>]*data-grid="(\d{4})"', svg))
    assert drawn["school"] == "0303"
    lesson = _entry(packs.pack_dir("geography") / "g6-01-grid-references.json")["data"]
    for key, h in lesson["map"]["hotspots"].items():
        m = re.search(r"[۰-۹]{4}", h["fact"])
        if m and key in drawn:
            assert m.group().translate(_DIGITS) == drawn[key], key
    for q in lesson["map_questions"]:
        square = re.search(r"[۰-۹]{4}", q["prompt"]).group().translate(_DIGITS)
        assert drawn[q["answer"]] == square
    quiz = _entry(packs.pack_dir("geography") / "g6-q1-grid-mountains.json")["data"]["questions"]
    assert quiz[1]["options"][quiz[1]["answer"]].translate(_DIGITS) == drawn["health-centre"]
    assert "0503" in quiz[2]["answers"] and drawn["bazaar"] == "0503"


def test_village_directions_match_the_drawn_map():
    svg = maps.maps()["village"].svg()
    pos = {
        k: (int(x), int(y))
        for k, x, y in re.findall(
            r'data-key="([a-z-]+)" data-x="(\d+)" data-y="(\d+)" data-grid', svg
        )
    }
    sx, sy = pos["school"]
    want = {
        "mosque": "north",
        "bazaar": "east",
        "union-council": "south",
        "hujra": "west",
        "health-centre": "north-east",
        "well": "south-west",
    }
    for key, direction in want.items():
        x, y = pos[key]
        ns = "north" if y < sy else "south" if y > sy else ""
        ew = "east" if x > sx else "west" if x < sx else ""
        assert "-".join(p for p in (ns, ew) if p) == direction, key


def test_map_taps_are_marked_by_fixed_rules():
    qs = [{"prompt": "a", "answer": "kp"}, {"prompt": "b", "answer": "sindh"}]
    marked = maps.mark_taps(qs, ["kp", " punjab "])
    assert (marked.method, marked.right, marked.score, marked.total) == (
        "geo-map-1",
        [True, False],
        1,
        2,
    )
    assert maps.mark_taps(qs, []).right == [False, False]
