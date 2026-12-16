"""Pashto words on the starter pupil pages. Labels the library already has are reused from
mashal.library.strings, so a teacher's recording of them works here too.

NEEDS NATIVE-SPEAKER REVIEW: written by the developer; spelling and word choice are unchecked.
"""

from mashal.library import strings as library

UI = {
    "starter": ("لومړی ګامونه", "First steps"),
    "cards": ("کارتونه", "Cards"),
    "what_next": ("لۀ دې وروسته څۀ راځی؟", "What comes next?"),
    "listen_pick": ("واوره او سم یې وټاکه", "Listen and pick"),
    "which_is_it": ("دا کوم یو دے؟", "Which one is this?"),
    "right_of": ("سم ځوابونه", "Right answers"),
    "again": ("بیا", "Again"),
    "letter_forms": ("د تورو بڼې", "Letter shapes"),
    "no_decks": ("تر اوسه کارتونه نشته", "No cards yet"),
}


def ps(key: str) -> str:
    return UI[key][0] if key in UI else library.ps(key)


def en(key: str) -> str:
    return UI[key][1] if key in UI else library.en(key)
