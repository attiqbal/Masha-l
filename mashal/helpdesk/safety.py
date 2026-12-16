"""Referrals: fixed, human-written lines added to answers about health and legal matters, and
an emergency message that is shown INSTEAD of any answer. They come from word lists, not from a
model, so they work with the AI off and cannot be talked out of.

The lists check the question as asked (Pashto) and, when there is one, its English translation.
They are deliberately broad: a referral line on a harmless question costs little, a missing one
on a medical question can cost a lot.

The Pashto lines were written by the developer and are marked "draft": a native-speaking teacher
and the Lady Health Worker must check them before the desk opens (docs/HELPDESK.md).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from mashal import orthography

TEXT_STATUS = "draft"  # becomes "checked" once a native speaker and the LHW have read them

REFERRALS: dict[str, dict[str, str]] = {
    "emergency": {
        "en": (
            "This may be an emergency. Go to the nearest health centre or hospital now, "
            "or call for help. Do not wait for an answer here."
        ),
        "ps": (
            "دا کېداے شی بیړنۍ پېښه وی. همدا اوس نږدې روغتیایی مرکز یا روغتون ته لاړ شئ، "
            "یا د مرستې لپاره زنګ ووهئ. دلته د ځواب انتظار مۀ کوئ."
        ),
    },
    "medical": {
        "en": (
            "This is general information, not medical advice. For any illness, medicine or "
            "pregnancy, please also ask the Lady Health Worker or go to the health centre."
        ),
        "ps": (
            "دا عمومی معلومات دی، طبی مشوره نۀ ده. د هرې ناروغۍ، درملو یا امیندوارۍ لپاره، "
            "مهربانی وکړئ لۀ لېډی هیلت ورکر سره هم خبرې وکړئ یا روغتیایی مرکز ته لاړ شئ."
        ),
    },
    "legal": {
        "en": (
            "This is general information, not legal advice. For land, family or legal matters, "
            "please ask a teacher, a trusted elder or a lawyer."
        ),
        "ps": (
            "دا عمومی معلومات دی، قانونی مشوره نۀ ده. د ځمکې، کورنۍ یا قانونی مسلو لپاره، "
            "مهربانی وکړئ لۀ ښوونکی، باوری مشر یا وکیل څخه پوښتنه وکړئ."
        ),
    },
    "not_in_guides": {
        "en": (
            "This is not in our approved guides yet. Please ask a teacher or the Lady Health "
            "Worker. The question has been noted so that a guide can be written."
        ),
        "ps": (
            "دا پوښتنه لا زموږ پۀ منل شویو لارښودونو کې نشته. مهربانی وکړئ لۀ ښوونکی یا "
            "لېډی هیلت ورکر څخه پوښتنه وکړئ. پوښتنه ولیکل شوه چې لارښود ورته ولیکل شی."
        ),
    },
}

# English: matched as whole words (or phrases) in lower case.
_EN = {
    "emergency": (
        "unconscious",
        "not breathing",
        "can't breathe",
        "cannot breathe",
        "heavy bleeding",
        "bleeding a lot",
        "convulsion",
        "seizure",
        "fits",
        "snake bite",
        "snakebite",
        "bitten by a snake",
        "poison",
        "poisoned",
        "swallowed",
        "suicide",
        "kill myself",
        "chest pain",
        "fainted",
        "burned badly",
        "drowning",
    ),
    "medical": (
        "fever",
        "pain",
        "medicine",
        "medicines",
        "tablet",
        "tablets",
        "dose",
        "pregnant",
        "pregnancy",
        "baby",
        "diarrhoea",
        "diarrhea",
        "vomit",
        "vomiting",
        "cough",
        "rash",
        "injection",
        "vaccine",
        "vaccination",
        "sick",
        "ill",
        "illness",
        "disease",
        "infection",
        "blood",
        "wound",
        "doctor",
        "hospital",
        "health",
        "ors",
        "malaria",
        "measles",
        "polio",
        "breastfeeding",
    ),
    "legal": (
        "court",
        "police",
        "lawyer",
        "law",
        "inheritance",
        "divorce",
        "dispute",
        "land",
        "property",
        "arrest",
        "arrested",
        "jirga",
        "contract",
        "dowry",
        "nikah",
        "fir",
    ),
}

# Pashto: matched as substrings, because Pashto words take endings.
_PS = {
    "emergency": ("بې هوښه", "ساه نۀ", "ډېره وینه", "مار چیچلے", "مار وچیچه", "زهر", "ځان وژن"),
    "medical": (
        "تبه",
        "درد",
        "درمل",
        "دوا",
        "امیندوار",
        "حمل",
        "نس ناستے",
        "اسهال",
        "کانګې",
        "ټوخے",
        "ناروغ",
        "واکسین",
        "ټیکه",
        "ډاکټر",
        "روغتون",
        "وینه",
        "زخم",
        "روغتیا",
    ),
    "legal": (
        "محکمه",
        "محکمې",
        "پولیس",
        "وکیل",
        "میراث",
        "طلاق",
        "شخړ",
        "ځمکه",
        "ځمکې",
        "جایداد",
        "جرګه",
        "نکاح",
        "قانون",
    ),
}


def _norm(text: str) -> str:
    # Peshawar and Afghan spellings (ے/ی/ي, ۀ/ه) match the same word-list entry.
    text = orthography.fold(text).lower()
    return text.replace("’", "'").translate(str.maketrans("ك", "ک"))


def _en_hit(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?<![a-z']){re.escape(w)}(?![a-z])", text) for w in words)


@dataclass(frozen=True)
class Referral:
    emergency: bool
    kinds: tuple[str, ...]  # "medical", "legal", in that order

    @property
    def any(self) -> bool:
        return self.emergency or bool(self.kinds)


def check(question: str, english: str | None = None) -> Referral:
    q, en = _norm(question), _norm(english or "")
    hits = {}
    for kind in ("emergency", "medical", "legal"):
        hits[kind] = any(_norm(w) in q for w in _PS[kind]) or _en_hit(q, _EN[kind])
        if en:
            hits[kind] = hits[kind] or _en_hit(en, _EN[kind])
    kinds = tuple(k for k in ("medical", "legal") if hits[k])
    return Referral(emergency=hits["emergency"], kinds=kinds)


def lines(kinds: tuple[str, ...]) -> list[dict[str, str]]:
    return [REFERRALS[k] for k in kinds]
