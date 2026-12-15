import json

import pytest

from mashal.library import content


def test_sample_stories_load_and_are_cc_by():
    samples = content.samples()
    assert len(samples) >= 5
    assert {s.kind for s in samples} == {"story", "money_story"}
    for s in samples:
        assert s.data["licence"] == "CC-BY-4.0"
        assert sum(len(p) for p in content.paragraphs_of(s.body)) > 20
        # Developer-written samples stay marked until a native speaker checks them.
        assert s.data["native_speaker_checked"] is False


def test_letters_cover_the_pashto_letters():
    have = {x.letter for x in content.letters()}
    for ch in "ټډړږښځڅګڼېۍ":
        assert ch in have
    for x in content.letters():
        assert x.letter in x.example


def test_words_split_into_letters():
    w = content.words()["apple"]
    assert w.word == "مڼه"
    assert w.letters == ("م", "ڼ", "ه")


@pytest.mark.parametrize("bad", ["كتاب", "کگل", "ہ"])
def test_lookalike_letters_from_other_keyboards_are_refused(bad):
    with pytest.raises(content.ContentError):
        content.check_pashto(bad, "test")


def _sample(**over):
    base = json.loads((content.STORIES_DIR / "our-village.json").read_text(encoding="utf-8"))
    base.update(over)
    return base


def test_audio_needs_one_timing_per_word(tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"x")
    s = content.parse_sample(_sample())
    n = sum(len(p) for p in content.paragraphs_of(s.body))
    ok = content.parse_sample(_sample(audio={"file": "a.mp3", "timings": list(range(n))}), tmp_path)
    assert ok.data["audio"]["timings"] == list(range(n))
    with pytest.raises(content.ContentError, match="timings"):
        content.parse_sample(_sample(audio={"file": "a.mp3", "timings": [0, 1]}), tmp_path)
    with pytest.raises(content.ContentError, match="backwards"):
        content.parse_sample(
            _sample(audio={"file": "a.mp3", "timings": list(range(n))[::-1]}), tmp_path
        )
    with pytest.raises(content.ContentError, match="not found"):
        content.parse_sample(
            _sample(audio={"file": "../a.mp3", "timings": list(range(n))}), tmp_path
        )


def test_story_needs_a_licence_and_known_kind():
    with pytest.raises(content.ContentError, match="licence"):
        content.parse_sample(_sample(licence=""))
    with pytest.raises(content.ContentError, match="grade"):
        content.parse_sample(_sample(grade=9))
    with pytest.raises(content.ContentError, match="kind"):
        content.parse_sample(_sample(kind="quiz"))
