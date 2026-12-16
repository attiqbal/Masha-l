"""What a teacher can do for a pupil in each band. Plain advice, written by people.

Every string here goes through the page translator ``t()``; the Pashto drafts are in
locales/ps.json and need a Pashto-speaking teacher's review like the rest.

No Pashto reading-speed norms for Grades 5-6 exist yet, so the advice uses the band
(accuracy) and the pupil's own progress, never a speed target.
"""

from __future__ import annotations

from .scoring import BAND_FRUSTRATION, BAND_INDEPENDENT, BAND_INSTRUCTIONAL, BAND_NOT_SCORED

GUIDANCE: dict[str, dict] = {
    BAND_INDEPENDENT: {
        "means": "The pupil reads this passage accurately on their own.",
        "do": [
            "Move up one passage level next time.",
            "Ask about the story: who, what, why. Accurate reading should come with understanding.",
            "Work on expression: reading with the right pauses and tone, not just speed.",
            "Let the pupil read with a classmate who finds reading harder, as the stronger reader.",
        ],
        "recheck": "Check again in 4 to 6 weeks.",
    },
    BAND_INSTRUCTIONAL: {
        "means": "This passage is at the right level for teaching: hard enough to learn from, "
        "easy enough to follow.",
        "do": [
            "Stay at this passage level for daily guided reading.",
            "Read the passage aloud first, then have the pupil read it after you (echo reading).",
            "Have the pupil reread the same passage 3 or 4 times over the week.",
            "Practise the words the pupil missed, in and out of the passage.",
        ],
        "recheck": "Check again in 3 to 4 weeks.",
    },
    BAND_FRUSTRATION: {
        "means": "This passage is too hard for the pupil just now. Reading it alone will not "
        "build skill and can knock confidence.",
        "do": [
            "Move down one passage level for practice.",
            "Practise the missed words and their letter sounds; use the library's letter and "
            "word practice.",
            "Keep sessions short and daily: about 10 minutes.",
            "Pair the pupil with a stronger reader for shared reading.",
            "Praise effort and each word read correctly.",
        ],
        "recheck": "Check again in about 2 weeks, on an easier passage.",
    },
    BAND_NOT_SCORED: {
        "means": "The pupil did not read any words of this passage.",
        "do": [
            "Sit with the pupil and find out what they can do: name letters, sound them, read "
            "single words.",
            "Start from letters and short words in the library practice.",
            "Read short passages together, with the pupil joining in on words they know.",
        ],
        "recheck": "Repeat the check soon, on the easiest passage, with support.",
    },
}

GENERAL = [
    "The band describes how hard this passage was for the pupil today, not the pupil.",
    "Always compare a pupil with their own earlier checks, not with other pupils.",
]


def strings() -> list[str]:
    out = list(GENERAL)
    for g in GUIDANCE.values():
        out += [g["means"], *g["do"], g["recheck"]]
    return out
