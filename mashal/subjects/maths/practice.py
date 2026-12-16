"""Practice sets: approved wording plus generated numbers.

A practice set is a content item of kind ``exercise`` in the maths subject whose data says
which skill to generate and how many questions a round has:

    {
      "maths": {"skill": "g5-add", "count": 10},
      "prompt_ps": "{a} + {b} = ؟",            # the wording pupils see, with {placeholders}
      "prompt_en": "{a} + {b} = ?",            # the same in English, for teachers
      "labels": {"km": {"ps": "کیلومتره", "en": "km"}},   # words for keys a generator uses
      "review": {"native_speaker_checked": false}
    }

Like a story, a set is a draft until a teacher who did not write it approves it, and pupils
only see published sets. ``problems`` lists what is wrong with a set's wording (a missing or
unknown placeholder), so a teacher can see it before approving.

A round's questions come from a seed made of the set version, the pupil and the round
number, so the hub can make the same questions again to mark them; the answers are never
sent to the tablet.
"""

import hashlib
import string
from dataclasses import dataclass
from typing import Any

from markupsafe import Markup, escape

from mashal.subjects.maths import curriculum, generators

MAX_COUNT = 20
DEFAULT_COUNT = 10


@dataclass(frozen=True)
class SetSpec:
    skill: str
    count: int
    prompt_ps: str
    prompt_en: str
    labels: dict[str, dict[str, str]]


def spec(data: dict[str, Any] | None) -> SetSpec | None:
    """The practice settings of a content version, or None if it is not a maths set."""
    maths = (data or {}).get("maths")
    if not isinstance(maths, dict) or maths.get("skill") not in generators.GENERATORS:
        return None
    try:
        count = int(maths.get("count", DEFAULT_COUNT))
    except (TypeError, ValueError):
        count = DEFAULT_COUNT
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    return SetSpec(
        skill=maths["skill"],
        count=max(1, min(MAX_COUNT, count)),
        prompt_ps=str(data.get("prompt_ps") or ""),
        prompt_en=str(data.get("prompt_en") or ""),
        labels={k: v for k, v in labels.items() if isinstance(v, dict)},
    )


def placeholders(template: str) -> set[str]:
    try:
        return {f for _, f, _, _ in string.Formatter().parse(template) if f}
    except ValueError:
        return {"(unbalanced braces)"}


def problems(s: SetSpec) -> list[str]:
    """What a teacher should fix before approving this set, in plain English."""
    needed = set(generators.make(s.skill, 0).values)
    out = []
    for lang, text in (("Pashto", s.prompt_ps), ("English", s.prompt_en)):
        if not text.strip():
            out.append(f"The {lang} wording is empty.")
            continue
        got = placeholders(text)
        if missing := sorted(needed - got):
            out.append(f"The {lang} wording does not show: {', '.join(missing)}.")
        if unknown := sorted(got - needed):
            out.append(f"The {lang} wording has unknown blanks: {', '.join(unknown)}.")
    q = generators.make(s.skill, 0)
    for key in q.options:
        if not key.lstrip("-").replace(",", "").isdigit() and key not in s.labels:
            out.append(f"No Pashto word given for the choice {key!r}.")
    return out


def seed(version_id: int, pupil_id: int, round_no: int, number: int) -> int:
    raw = f"{generators.GENERATORS_VERSION}:{version_id}:{pupil_id}:{round_no}:{number}"
    return int(hashlib.sha256(raw.encode()).hexdigest()[:12], 16)


def questions(
    s: SetSpec, version_id: int, pupil_id: int, round_no: int
) -> list[generators.Question]:
    return [
        generators.make(s.skill, seed(version_id, pupil_id, round_no, i))
        for i in range(1, s.count + 1)
    ]


def label(s: SetSpec, value: str, lang: str = "ps") -> str:
    words = s.labels.get(value)
    return words.get(lang) or words.get("en") or value if words else value


def render(s: SetSpec, q: generators.Question, lang: str = "ps") -> Markup:
    """The question's wording with its numbers in, safe to put in a page.

    Numbers are kept left to right inside the right-to-left Pashto sentence.
    """
    template = (s.prompt_ps if lang == "ps" else s.prompt_en) or s.prompt_en or s.prompt_ps
    out: list[str] = []
    for literal, field, _, _ in string.Formatter().parse(template):
        out.append(str(escape(literal)))
        if field is None:
            continue
        if field not in q.values:
            out.append(str(escape("{" + field + "}")))
            continue
        raw = q.values[field]
        value = label(s, raw, lang)
        if raw in s.labels:  # a word, not a number: keep it in the sentence's direction
            out.append(str(escape(value)))
        elif "\n" in value:
            out.append(f'<pre class="maths-chart" dir="ltr">{escape(value)}</pre>')
        else:
            out.append(f'<bdi dir="ltr" class="maths-num">{escape(value)}</bdi>')
    return Markup("".join(out))  # noqa: S704 - every piece above is escaped


def option_label(s: SetSpec, key: str, lang: str = "ps") -> str:
    return label(s, key, lang)


def skill_of(s: SetSpec) -> curriculum.Skill:
    return curriculum.BY_KEY[s.skill]
