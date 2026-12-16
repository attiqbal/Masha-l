"""Every Pashto word the pupil screens show, in one place so a native speaker can check them.

NEEDS NATIVE-SPEAKER REVIEW: written by the developer; spelling and word choice are unchecked.
"""

UI = {
    "library": ("کتابتون", "Library"),
    "stories": ("کیسې", "Stories"),
    "money_stories": ("د پیسو کیسې", "Money stories"),
    "read": ("ولوله", "Read"),
    "listen": ("واوره", "Listen"),
    "pause": ("ودروه", "Pause"),
    "practice": ("تمرین", "Practice"),
    "letters": ("توري", "Letters"),
    "next": ("بل", "Next"),
    "back": ("شاته", "Back"),
    "done": ("پای", "Finished"),
    "well_done": ("شاباش!", "Well done!"),
    "try_again": ("بیا هڅه وکړه", "Try again"),
    "answer_was": ("سم ځواب:", "The right answer:"),
    "which_word": ("دا کوم لغت دی؟", "Which word is this?"),
    "first_letter": ("دا لغت په کوم توري پیلېږي؟", "Which letter does this word start with?"),
    "which_picture": ("دا لغت کوم انځور دی؟", "Which picture is this word?"),
    "missing_letter": ("کوم توری ورک دی؟", "Which letter is missing?"),
    "which_letter": ("دا کوم توری دی؟", "Which letter is this?"),
    "build_word": ("توري په سمه لړۍ کې وټاکه", "Tap the letters in the right order"),
    "clear": ("پاک یې کړه", "Clear"),
    "check": ("وګوره", "Check"),
    "bigger": ("لوی", "Bigger text"),
    "smaller": ("کوچنی", "Smaller text"),
    "questions": ("پوښتنې", "Questions"),
    "no_audio": ("دا کیسه لا نه ده ثبت شوې.", "This story has not been recorded yet."),
    "no_stories": (
        "ستاسو ښوونکي لا کومه کیسه نه ده خپره کړې.",
        "Your teachers have not published any stories yet.",
    ),
    "money_path": ("د پیسو لار", "Money path"),
    "money_path_intro": (
        "د پیسو په اړه ګام په ګام زده کړه. هره کیسه یو نوی شی ښيي.",
        "Learn about money step by step. Each story teaches one new thing.",
    ),
    "step": ("ګام", "Step"),
    "next_step": ("بل ګام", "Next step"),
    "step_done": ("ولوستل شوه", "Read"),
    "all_steps_done": ("ټول ګامونه دې ولوستل. شاباش!", "You have read every step. Well done!"),
    "comfort": ("د لوستلو آسانتیا", "Reading comfort"),
    "text_size": ("د لیک اندازه", "Text size"),
    "high_contrast": ("تور او سپین", "Black and white"),
    "talking": ("غږیز تڼۍ", "Talking buttons"),
    "elders": ("د مشرانو کیسې", "Elders' stories"),
    "told_by": ("کیسه کوونکی:", "Told by:"),
    "belongs_to_village": ("دا کیسه د کلي ده.", "This story belongs to the village."),
    "nothing_due": ("نن ورځ ټول تمرینونه بشپړ شول!", "All practice is done for today!"),
    "saved_here": ("په دې تخته کې خوندي شو", "Saved on this tablet"),
    "isolated": ("یوازې", "On its own"),
    "initial": ("پیل", "Start"),
    "medial": ("منځ", "Middle"),
    "final": ("پای", "End"),
}


def ps(key: str) -> str:
    return UI[key][0]


def en(key: str) -> str:
    return UI[key][1]
