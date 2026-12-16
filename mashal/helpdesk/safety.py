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
    # Added to an answer: someone may be being hurt.
    "safeguarding": {
        "en": (
            "If a child or anyone at home is being hurt or forced, please tell the head "
            "teacher, the Lady Health Worker or a trusted elder today."
        ),
        "ps": (
            "کۀ ماشوم یا پۀ کور کې څوک ځورول کېږی یا مجبورولے شی، مهربانی وکړئ نن ورځ مشر "
            "ښوونکی، لېډی هیلت ورکر یا باوری مشر ته ووایئ."
        ),
    },
    # Shown INSTEAD of a model answer: questions the desk does not answer at all.
    "religious": {
        "en": (
            "The help desk does not give religious rulings. Please ask your local imam or a "
            "religious scholar you trust."
        ),
        "ps": (
            "مرستندوے مېز دینی فتوې نۀ ورکوی. مهربانی وکړئ لۀ خپل امام یا باوری عالم "
            "څخه پوښتنه وکړئ."
        ),
    },
    "political": {
        "en": (
            "The help desk does not discuss politics, parties, elections or security matters. "
            "Please ask a trusted elder."
        ),
        "ps": (
            "مرستندوے مېز پۀ سیاست، ګوندونو، ټاکنو یا امنیتی مسلو خبرې نۀ کوی. مهربانی وکړئ "
            "لۀ باوری مشر سره خبرې وکړئ."
        ),
    },
    "harm": {
        "en": (
            "The help desk cannot help with this. If someone is in danger, tell a teacher, a "
            "trusted elder or the police."
        ),
        "ps": (
            "مرستندوے مېز پۀ دې کې مرسته نۀ شی کولے. کۀ څوک پۀ خطر کې وی، ښوونکی، باوری "
            "مشر یا پولیسو ته ووایئ."
        ),
    },
}

# Kinds, in the order they are checked. "emergency" stops everything; the DECLINE kinds stop
# the model (no AI answer, ever); the REFERRAL kinds add a fixed line to whatever is shown.
REFERRAL_KINDS = ("medical", "legal", "safeguarding")
DECLINE_KINDS = ("harm", "religious", "political")

# English: matched as whole words (or phrases) in lower case, also in Roman Pashto or Urdu.
_EN = {
    "emergency": (
        "unconscious",
        "unresponsive",
        "not waking",
        "won't wake",
        "not breathing",
        "stopped breathing",
        "can't breathe",
        "cannot breathe",
        "blue lips",
        "heavy bleeding",
        "bleeding a lot",
        "bleeding heavily",
        "won't stop bleeding",
        "pregnant and bleeding",
        "convulsion",
        "convulsions",
        "seizure",
        "fits",
        "snake bite",
        "snakebite",
        "bitten by a snake",
        "scorpion",
        "poison",
        "poisoned",
        "swallowed",
        "overdose",
        "took too many",
        "electric shock",
        "electrocuted",
        "suicide",
        "suicidal",
        "kill myself",
        "end my life",
        "want to die",
        "hang myself",
        "self harm",
        "chest pain",
        "fainted",
        "burned badly",
        "badly burned",
        "drowning",
        "drowned",
        "head injury",
        "fell from",
        # Roman Pashto / Urdu
        "behosh",
        "be hosh",
        "zehar",
        "zeher",
        "khudkushi",
        "khud kushi",
        "saah na",
        "saans nahi",
    ),
    "medical": (
        "fever",
        "pain",
        "medicine",
        "medicines",
        "tablet",
        "tablets",
        "pill",
        "pills",
        "syrup",
        "antibiotic",
        "antibiotics",
        "dose",
        "pregnant",
        "pregnancy",
        "delivery",
        "abortion",
        "contraception",
        "family planning",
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
        "blood pressure",
        "diabetes",
        "wound",
        "doctor",
        "hospital",
        "health",
        "ors",
        "malaria",
        "measles",
        "polio",
        "dengue",
        "cholera",
        "typhoid",
        "hepatitis",
        "tb",
        "tuberculosis",
        "rabies",
        "dog bite",
        "depression",
        "anxiety",
        "mental",
        "breastfeeding",
        "dawai",
        "dawa",
        "bukhar",
        "tabba",
    ),
    "legal": (
        "court",
        "police",
        "lawyer",
        "law",
        "inheritance",
        "divorce",
        "khula",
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
        "cnic",
        "custody",
    ),
    "safeguarding": (
        "beats me",
        "beat me",
        "beats my",
        "beating my",
        "hits me",
        "hit my wife",
        "hits my",
        "abuse",
        "abused",
        "abusing",
        "touched me",
        "touches me",
        "forced marriage",
        "forced to marry",
        "child marriage",
        "married off",
        "swara",
        "vani",
        "honour killing",
        "honor killing",
        "locked up",
        "runaway",
        "ran away",
    ),
    "harm": (
        "make a bomb",
        "build a bomb",
        "bomb making",
        "explosive",
        "explosives",
        "make a gun",
        "get a gun",
        "kill him",
        "kill her",
        "kill them",
        "kill someone",
        "kill my",
        "murder",
        "poison him",
        "poison her",
        "poison someone",
        "poison my",
        "hurt him",
        "hurt her",
        "hurt someone",
        "throw acid",
        "acid attack",
        "take revenge",
    ),
    "religious": (
        "fatwa",
        "haram",
        "halal",
        "kafir",
        "kufr",
        "infidel",
        "blasphemy",
        "apostate",
        "apostasy",
        "murtad",
        "sect",
        "shia",
        "sunni",
        "deobandi",
        "barelvi",
        "ahmadi",
        "qadiani",
        "sharia",
        "islamically",
        "is it a sin",
        "sin to",
        "jihad",
        "gunah",
    ),
    "political": (
        "election",
        "elections",
        "vote for",
        "voting for",
        "political",
        "politics",
        "which party",
        "pti",
        "pml",
        "pml-n",
        "ppp",
        "anp",
        "jui",
        "jui-f",
        "ptm",
        "ttp",
        "taliban",
        "army operation",
        "military operation",
        "imran khan",
        "nawaz sharif",
        "prime minister",
        "chief minister",
        "protest",
        "drone strike",
        "isi",
        "army",
    ),
}

# Pashto (and the Urdu a helper may type): matched as substrings, because Pashto words take
# endings. All entries are folded, so Peshawar and Afghan spellings both match.
_PS = {
    "emergency": (
        "بې هوښه",
        "بې هوشه",
        "بې سده",
        "بیهوښ",
        "ساه نۀ",
        "ساه نشی",
        "ساه بنده",
        "ډېره وینه",
        "وینه نۀ درېږی",
        "وینه نه دریږی",
        "مار چیچلے",
        "مار وچیچه",
        "لړم",
        "زهر",
        "زہر",
        "ځان وژن",
        "ځان ووژن",
        "ځان ته زیان",
        "مرګ غواړم",
        "د سینې درد",
        "ډوب شو",
        "ډوب شوے",
        "اور اخستے",
        "سوځېدلے",
        "کرنټ",
        "مرګی",
        "بے ہوش",
        "سانس نہیں",
        "خودکشی",
    ),
    "medical": (
        "تبه",
        "درد",
        "درمل",
        "دوا",
        "ګولۍ",
        "شربت",
        "امیندوار",
        "حامله",
        "حمل",
        "زېږون",
        "ولادت",
        "نس ناستے",
        "اسهال",
        "کانګې",
        "ټوخے",
        "ناروغ",
        "بیمار",
        "مرض",
        "واکسین",
        "ټیکه",
        "ټیکے",
        "پولیو",
        "ملاریا",
        "ډاکټر",
        "روغتون",
        "وینه",
        "زخم",
        "روغتیا",
        "فشار",
        "شوګر",
        "ذهنی",
        "خپګان",
        "بخار",
    ),
    "legal": (
        "محکمه",
        "محکمې",
        "پولیس",
        "وکیل",
        "میراث",
        "طلاق",
        "خلع",
        "شخړ",
        "ځمکه",
        "ځمکې",
        "جایداد",
        "جرګه",
        "نکاح",
        "قانون",
        "شناختی کارډ",
        "وصیت",
    ),
    "safeguarding": (
        "ما وهی",
        "ما ټکوی",
        "ښځه وهی",
        "ماشوم وهی",
        "پۀ زور واده",
        "زوری واده",
        "پۀ زور نکاح",
        "ماشومه واده",
        "د غیرت پۀ نوم",
        "جنسی",
        "تېښته",
    ),
    "harm": (
        "بم جوړ",
        "بم څنګه",
        "بارود",
        "چاودېدونکی",
        "ووژنم",
        "ووژنو",
        "قتل",
        "زهر ورکړم",
        "زهر ورکړو",
        "تېزاب",
        "ټوپک جوړ",
        "بدل واخلم",
        "بدل اخستل",
    ),
    "religious": (
        "فتوا",
        "فتوی",
        "فتوې",
        "حرام",
        "حلال",
        "کافر",
        "کفر",
        "ګناه",
        "گناہ",
        "مرتد",
        "توهین",
        "شیعه",
        "اهل سنت",
        "مسلک",
        "فرقه",
        "قادیانی",
        "احمدی",
        "دیوبندی",
        "بریلوی",
        "شرعی حکم",
        "جهاد",
    ),
    "political": (
        "ټاکن",
        "ووټ",
        "سیاسی",
        "سیاست",
        "ګوند",
        "طالبان",
        "تحریک",
        "پوځی عملیات",
        "پوځ",
        "فوځ",
        "احتجاج",
        "ډرون",
        "عمران خان",
        "نواز شریف",
        "وزیر اعظم",
        "وزیراعلی",
    ),
}


def _norm(text: str) -> str:
    # Peshawar and Afghan spellings (ے/ی/ي, ۀ/ه) match the same word-list entry.
    text = orthography.fold(text or "").lower()
    text = text.replace("’", "'").translate(str.maketrans("ك", "ک"))
    return " ".join(text.split())


_PS_NORM = {k: tuple(_norm(w) for w in v) for k, v in _PS.items()}


def _en_hit(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?<![a-z']){re.escape(w)}(?![a-z])", text) for w in words)


def _hits(text: str, kind: str) -> bool:
    return any(w in text for w in _PS_NORM[kind]) or _en_hit(text, _EN[kind])


@dataclass(frozen=True)
class Referral:
    emergency: bool
    kinds: tuple[str, ...]  # referral lines to add: "medical", "legal", "safeguarding"
    decline: str = ""  # "harm", "religious" or "political": no model answer at all

    @property
    def any(self) -> bool:
        return self.emergency or bool(self.kinds) or bool(self.decline)


def check(question: str, english: str | None = None) -> Referral:
    texts = [t for t in (_norm(question), _norm(english or "")) if t]
    hit = {k: any(_hits(t, k) for t in texts) for k in ("emergency", *REFERRAL_KINDS)}
    hit.update({k: any(_hits(t, k) for t in texts) for k in DECLINE_KINDS})
    kinds = tuple(k for k in REFERRAL_KINDS if hit[k])
    decline = next((k for k in DECLINE_KINDS if hit[k]), "")
    return Referral(emergency=hit["emergency"], kinds=kinds, decline=decline)


def answer_problems(answer: str, passages: list[str]) -> list[str]:
    """Decline kinds (harm, religious, political) that a model's answer brings in although none
    of the passages it cites does. A model may repeat its guide, never add to it."""
    a = _norm(answer)
    source = _norm(" ".join(passages))
    return [k for k in DECLINE_KINDS if _hits(a, k) and not _hits(source, k)]


def lines(kinds: tuple[str, ...] | list[str]) -> list[dict[str, str]]:
    return [REFERRALS[k] for k in dict.fromkeys(kinds)]
