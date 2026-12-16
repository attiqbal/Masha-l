"""Library content: stories for the reader, the letter chart and the practice words.

Pupils only ever see stories that teachers have published through the core content workflow
(mashal.core.content). The CC BY sample stories in content/stories/ are not shown directly:
``mashal.library.samples`` imports them as drafts, and teachers review and publish them like
anything else.

A story's text is split into words on spaces. Recorded audio is optional: when present, it
carries one start time (seconds) per word, which drives read-along highlighting.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path

from mashal import orthography

CONTENT_DIR = Path(__file__).parent / "content"
STORIES_DIR = CONTENT_DIR / "stories"
PASSAGES_DIR = CONTENT_DIR / "passages"
AUDIO_DIR = CONTENT_DIR / "audio"

BUNDLED = orthography.BUNDLED  # the spelling of the content shipped in content/
KINDS = {"story", "money_story"}  # core content kinds the library shows
PASSAGE_KIND = "passage"  # reading-check passages: imported like samples, never on the shelf
SAMPLE_KINDS = KINDS | {PASSAGE_KIND}
LEVELS = {1, 2, 3, 4, 5}  # catch-up levels (docs/teachers/SCOPE_AND_SEQUENCE.md)
GRADES = {5, 6}
STORY_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# Arabic-script code points that look like Pashto letters but are not the Pashto ones. Text
# pasted from Arabic or Urdu keyboards often carries them, and they break search and matching.
# ے and ۀ are not here: they are Pashto letters in Peshawar spelling (mashal/orthography.py), and
# only a hub set to Afghan spelling refuses them.
WRONG_LOOKALIKES = {
    "ك": "Arabic kaf (use ک)",
    "گ": "Persian gaf (use ګ)",
    "ہ": "Urdu heh goal (use ه)",
    "ھ": "Urdu do-chashmi heh (use ه)",
    "ى": "Arabic alef maksura (use ی or ي)",
    "ۂ": "Urdu heh goal with hamza (use ۀ or ه)",
}


class ContentError(ValueError):
    pass


@dataclass(frozen=True)
class Audio:
    file: str
    timings: tuple[float, ...]
    recorded_by: str = ""


@dataclass(frozen=True)
class Story:
    """A story as the reader shows it. ``id`` is the published content version's id."""

    id: int
    title: str
    title_en: str
    grade: int | None
    kind: str  # "story" or "money_story"
    licence: str
    author: str
    paragraphs: tuple[tuple[str, ...], ...]  # words, paragraph by paragraph
    questions: tuple[dict, ...] = ()
    audio: Audio | None = None
    native_speaker_checked: bool = False

    @property
    def word_count(self) -> int:
        return sum(len(p) for p in self.paragraphs)


@dataclass(frozen=True)
class Letter:
    letter: str
    example: str
    example_en: str
    joins_left: bool


@dataclass(frozen=True)
class Word:
    id: str
    word: str
    en: str
    picture: str = ""
    letters: tuple[str, ...] = field(default=())


def words_of(text: str) -> tuple[str, ...]:
    return tuple(text.split())


def paragraphs_of(body: str) -> tuple[tuple[str, ...], ...]:
    """A story body is plain text, one paragraph per line (blank lines are ignored)."""
    return tuple(w for line in body.splitlines() if (w := words_of(line)))


def check_pashto(text: str, where: str, spelling: str | None = None) -> None:
    """Refuse look-alike letters, and letters the house spelling does not use.

    ``spelling`` is an orthography (``peshawar`` or ``afghan``); by default the hub's setting.
    Bundled content passes ``orthography.BUNDLED``, the spelling it is written in.
    """
    refused = orthography.refused_letters(spelling)
    for ch in text:
        if ch in WRONG_LOOKALIKES:
            raise ContentError(f"{where}: {WRONG_LOOKALIKES[ch]} in {text!r}")
        if ch in refused:
            raise ContentError(f"{where}: {refused[ch]} in {text!r}")
    if unicodedata.normalize("NFC", text) != text:
        raise ContentError(f"{where}: text is not NFC-normalised")


def check_audio(audio: dict, word_count: int, audio_dir: Path, where: str) -> Audio:
    timings = tuple(float(t) for t in audio["timings"])
    if len(timings) != word_count:
        raise ContentError(f"{where}: audio has {len(timings)} timings for {word_count} words")
    if any(b < a for a, b in zip(timings, timings[1:], strict=False)):
        raise ContentError(f"{where}: audio timings must not go backwards")
    name = audio["file"]
    if "/" in name or "\\" in name or name.startswith(".") or not (audio_dir / name).is_file():
        raise ContentError(f"{where}: audio file {name!r} not found in content/audio")
    return Audio(name, timings, audio.get("recorded_by", ""))


def story_from_version(version, audio_dir: Path | None = None) -> Story:
    """The reader's view of a published core content version (kind story or money_story).

    Recording details live in ``version.data["audio"]``. A recording whose timings no longer
    fit the text (the text was edited) is left out rather than highlighting the wrong words.
    """
    data = version.data or {}
    paragraphs = paragraphs_of(version.body)
    story = Story(
        id=version.id,
        title=version.title,
        title_en=data.get("title_en", ""),
        grade=version.item.grade,
        kind=version.item.kind,
        licence=data.get("licence", ""),
        author=data.get("author", ""),
        paragraphs=paragraphs,
        questions=tuple(data.get("questions", [])),
        native_speaker_checked=bool(data.get("native_speaker_checked")),
    )
    if data.get("audio"):
        try:
            audio = check_audio(
                data["audio"], story.word_count, audio_dir or AUDIO_DIR, f"version {version.id}"
            )
        except (ContentError, KeyError, TypeError, ValueError):
            return story
        story = replace(story, audio=audio)
    return story


# ---- bundled samples -----------------------------------------------------------------------


@dataclass(frozen=True)
class Sample:
    """A CC BY sample story shipped with the hub, imported as a draft for teachers to review."""

    source_id: str
    kind: str
    grade: int
    title: str
    body: str
    data: dict


def parse_sample(data: dict, audio_dir: Path = AUDIO_DIR) -> Sample:
    sid = data.get("id", "")
    if not STORY_ID.match(sid):
        raise ContentError(f"bad story id {sid!r}")
    if data.get("kind") not in SAMPLE_KINDS:
        raise ContentError(f"{sid}: kind must be one of {sorted(SAMPLE_KINDS)}")
    if "level" in data and data["level"] not in LEVELS:
        raise ContentError(f"{sid}: level must be one of {sorted(LEVELS)}")
    if data.get("grade") not in GRADES:
        raise ContentError(f"{sid}: grade must be one of {sorted(GRADES)}")
    if not data.get("licence"):
        raise ContentError(f"{sid}: licence is required")
    check_pashto(data["title"], f"{sid} title", BUNDLED)
    for i, para in enumerate(data["paragraphs"]):
        check_pashto(para, f"{sid} paragraph {i + 1}", BUNDLED)
    for q in data.get("questions", []):
        check_pashto(q["ps"], f"{sid} question", BUNDLED)
    body = "\n".join(data["paragraphs"])
    extra = {
        "source_id": sid,
        "title_en": data.get("title_en", ""),
        "summary_en": data.get("summary_en", ""),
        "licence": data["licence"],
        "author": data.get("author", ""),
        "questions": data.get("questions", []),
        "native_speaker_checked": bool(data.get("review", {}).get("native_speaker_checked")),
    }
    if "level" in data:
        extra["level"] = data["level"]
    if data.get("credit"):
        extra["credit"] = data["credit"]  # TASL credit line for adapted work
    if data.get("review", {}).get("note"):
        extra["review_note"] = data["review"]["note"]
    if data.get("money_topic"):
        if data["kind"] != "money_story":
            raise ContentError(f"{sid}: only money stories have a money topic")
        if data["money_topic"] not in {s["topic"] for s in money_track()["steps"]}:
            raise ContentError(f"{sid}: unknown money topic {data['money_topic']!r}")
        extra["money_topic"] = data["money_topic"]
    if data.get("audio"):
        words = sum(len(p) for p in paragraphs_of(body))
        a = check_audio(data["audio"], words, audio_dir, sid)
        extra["audio"] = {"file": a.file, "timings": list(a.timings), "recorded_by": a.recorded_by}
    return Sample(sid, data["kind"], data["grade"], data["title"], body, extra)


@cache
def samples() -> tuple[Sample, ...]:
    """Bundled stories, money stories and levelled reading-check passages, in file order."""
    out = []
    paths = sorted(STORIES_DIR.glob("*.json")) + sorted(PASSAGES_DIR.glob("*.json"))
    for path in paths:
        sample = parse_sample(json.loads(path.read_text(encoding="utf-8")))
        if sample.source_id != path.stem:
            raise ContentError(f"{path.name}: id {sample.source_id!r} must match the file name")
        out.append(sample)
    return tuple(out)


@cache
def letters() -> tuple[Letter, ...]:
    data = json.loads((CONTENT_DIR / "letters.json").read_text(encoding="utf-8"))
    out = []
    for item in data["letters"]:
        check_pashto(item["example"], f"letter {item['letter']}", BUNDLED)
        if item["letter"] not in item["example"]:
            raise ContentError(f"example {item['example']!r} lacks letter {item['letter']!r}")
        out.append(Letter(item["letter"], item["example"], item["example_en"], item["joins_left"]))
    return tuple(out)


def split_letters(word: str) -> tuple[str, ...]:
    """Letters of a word, with any combining marks kept on the letter before them."""
    out: list[str] = []
    for ch in word:
        if out and unicodedata.combining(ch):
            out[-1] += ch
        else:
            out.append(ch)
    return tuple(out)


@cache
def words() -> dict[str, Word]:
    data = json.loads((CONTENT_DIR / "words.json").read_text(encoding="utf-8"))
    out: dict[str, Word] = {}
    for item in data["words"]:
        check_pashto(item["word"], f"word {item['id']}", BUNDLED)
        out[item["id"]] = Word(
            item["id"],
            item["word"],
            item["en"],
            item.get("picture", ""),
            split_letters(item["word"]),
        )
    return out


@cache
def word_sets() -> tuple[dict, ...]:
    """The bundled words grouped into themed sets; every word is in exactly one set."""
    data = json.loads((CONTENT_DIR / "words.json").read_text(encoding="utf-8"))
    seen: list[str] = []
    for s in data["sets"]:
        check_pashto(s["title"], f"set {s['id']}", BUNDLED)
        seen += s["words"]
    if sorted(seen) != sorted(words()):
        raise ContentError("every bundled word must be in exactly one set")
    return tuple(data["sets"])


@cache
def money_track() -> dict:
    """The money path: ordered steps, each an everyday money idea (content/money_track.json)."""
    data = json.loads((CONTENT_DIR / "money_track.json").read_text(encoding="utf-8"))
    topics = [s["topic"] for s in data["steps"]]
    if len(set(topics)) != len(topics):
        raise ContentError("money track topics must be unique")
    for s in data["steps"]:
        check_pashto(s["title"], f"money step {s['topic']}", BUNDLED)
    return data
