"""The maths skills for Grades 5 and 6, mapped to Pakistan's national curriculum.

Each skill is one thing a pupil can practise with generated questions. ``ref`` names the
curriculum unit it comes from:

- Grade 5: the units of the Single National Curriculum (SNC 2020) Grade 5 mathematics, as
  set out unit by unit in Oxford University Press Pakistan's SNC Teacher's Manual 5
  (units 1-9: whole numbers, HCF/LCM, fractions, decimals and percentages, distance and time,
  unitary method, geometry, perimeter and area, data handling).
- Grade 6: the Grade VI units of the National Curriculum for Mathematics Grades I-XII
  (Ministry of Education, 2006), which the SNC 6-8 mathematics curriculum (2022) builds on:
  integers, simplification (BODMAS), ratio and proportion, financial arithmetic, algebra,
  linear equations, perimeter and area, solids, information handling.

The KP Directorate of Curriculum and Teacher Education copy of the SNC could not be opened
from here (see docs/subjects/maths.md), so every ``ref`` is "to confirm" against the KP
Textbook Board books at the teacher workshop.

Money skills also name the step of the library's money path (money_track.json) they
practise, so a teacher can pair a money story with its sums.

The Pashto names are written by the developer and need a native speaker's check.
"""

from dataclasses import dataclass

STRANDS: dict[str, tuple[str, str]] = {
    # key: (English, Pashto)
    "number": ("Number and place value", "شمېر او مکاني ارزښت"),
    "operations": ("The four operations", "څلور عملیې"),
    "fractions": ("Fractions", "کسرونه"),
    "decimals": ("Decimals and percentages", "اعشاریه او سلنه"),
    "measurement": ("Measurement", "اندازه"),
    "geometry": ("Geometry", "هندسه"),
    "data": ("Data", "معلومات او ګرافونه"),
    "algebra": ("Ratio and algebra", "نسبت او الجبر"),
    "money": ("Money", "پیسې"),
}

NAMES_CHECKED = False  # flip once a native speaker has checked the Pashto names


@dataclass(frozen=True)
class Skill:
    key: str
    grade: int
    strand: str
    name_en: str
    name_ps: str
    ref: str
    money_topic: str | None = None  # a step of mashal/library/content/money_track.json


_G5 = "SNC 2020 G5"
_G6 = "NC 2006 G6"

SKILLS: tuple[Skill, ...] = (
    # --- Grade 5 ---------------------------------------------------------------------
    Skill("g5-place-value", 5, "number", "Value of a digit", "د رقم ارزښت", f"{_G5} U1"),
    Skill("g5-compare", 5, "number", "Bigger or smaller", "لوی که کوچنی", f"{_G5} U1"),
    Skill("g5-round", 5, "number", "Rounding", "نږدې کول", f"{_G5} U1"),
    Skill("g5-pattern", 5, "number", "Number patterns", "د شمېرو لړۍ", f"{_G5} U1"),
    Skill("g5-add", 5, "operations", "Adding big numbers", "د لویو شمېرو جمع", f"{_G5} U1"),
    Skill("g5-sub", 5, "operations", "Taking away big numbers", "د لویو شمېرو تفریق", f"{_G5} U1"),
    Skill("g5-mul", 5, "operations", "Multiplying", "ضرب", f"{_G5} U1"),
    Skill("g5-div", 5, "operations", "Dividing", "تقسیم", f"{_G5} U1"),
    Skill("g5-hcf", 5, "operations", "Highest common factor", "تر ټولو لوی ګډ عامل", f"{_G5} U2"),
    Skill(
        "g5-lcm", 5, "operations", "Lowest common multiple", "تر ټولو کوچنی ګډ مضرب", f"{_G5} U2"
    ),
    Skill("g5-frac-add", 5, "fractions", "Adding fractions", "د کسرونو جمع", f"{_G5} U3"),
    Skill("g5-frac-sub", 5, "fractions", "Taking away fractions", "د کسرونو تفریق", f"{_G5} U3"),
    Skill("g5-frac-mul", 5, "fractions", "Multiplying fractions", "د کسرونو ضرب", f"{_G5} U3"),
    Skill("g5-frac-div", 5, "fractions", "Dividing fractions", "د کسرونو تقسیم", f"{_G5} U3"),
    Skill("g5-dec-add", 5, "decimals", "Adding decimals", "د اعشاریو جمع", f"{_G5} U4"),
    Skill(
        "g5-dec-pow10",
        5,
        "decimals",
        "Decimals times 10, 100, 1000",
        "اعشاریه ضرب ۱۰، ۱۰۰، ۱۰۰۰",
        f"{_G5} U4",
    ),
    Skill("g5-dec-round", 5, "decimals", "Rounding decimals", "د اعشاریو نږدې کول", f"{_G5} U4"),
    Skill("g5-frac-to-dec", 5, "decimals", "Fraction to decimal", "کسر په اعشاریه", f"{_G5} U4"),
    Skill("g5-percent-of", 5, "decimals", "Percent of an amount", "د یوې اندازې سلنه", f"{_G5} U4"),
    Skill(
        "g5-length", 5, "measurement", "Changing length units", "د اوږدوالي واحدونه", f"{_G5} U5"
    ),
    Skill("g5-time-units", 5, "measurement", "Changing time units", "د وخت واحدونه", f"{_G5} U5"),
    Skill("g5-time-add", 5, "measurement", "Adding times", "د وخت جمع", f"{_G5} U5"),
    Skill("g5-unitary", 5, "measurement", "Unitary method", "یو واحد طریقه", f"{_G5} U6"),
    Skill("g5-angle-type", 5, "geometry", "Kinds of angle", "د زاویو ډولونه", f"{_G5} U7"),
    Skill("g5-angle-pair", 5, "geometry", "Angles that add up", "متمم او مکمل زاویې", f"{_G5} U7"),
    Skill("g5-perimeter", 5, "geometry", "Perimeter of a rectangle", "د مستطیل محیط", f"{_G5} U8"),
    Skill("g5-area", 5, "geometry", "Area of a rectangle", "د مستطیل مساحت", f"{_G5} U8"),
    Skill("g5-average", 5, "data", "Average", "اوسط", f"{_G5} U9"),
    Skill("g5-bar-read", 5, "data", "Reading a bar graph", "د میلې ګراف لوستل", f"{_G5} U9"),
    Skill(
        "g5-money-total",
        5,
        "money",
        "Adding prices",
        "د بیو جمع",
        f"{_G5} U1",
        money_topic="prices-change",
    ),
    Skill(
        "g5-money-change",
        5,
        "money",
        "Working out change",
        "پاتې پیسې",
        f"{_G5} U1",
        money_topic="prices-change",
    ),
    Skill(
        "g5-money-saving",
        5,
        "money",
        "Saving each week",
        "اونیزه سپما",
        f"{_G5} U6",
        money_topic="saving",
    ),
    # --- Grade 6 ---------------------------------------------------------------------
    Skill("g6-int-add", 6, "number", "Adding integers", "د صحیح عددونو جمع", f"{_G6} Integers"),
    Skill(
        "g6-int-sub", 6, "number", "Taking away integers", "د صحیح عددونو تفریق", f"{_G6} Integers"
    ),
    Skill("g6-prime", 6, "number", "Prime or not", "اولي که نه", f"{_G6} Factors and multiples"),
    Skill(
        "g6-bodmas",
        6,
        "operations",
        "Order of operations",
        "د عملیو ترتیب",
        f"{_G6} Simplifications",
    ),
    Skill("g6-ratio", 6, "algebra", "Simplest ratio", "ساده نسبت", f"{_G6} Ratio and proportion"),
    Skill(
        "g6-proportion",
        6,
        "algebra",
        "Direct proportion",
        "مستقیم تناسب",
        f"{_G6} Ratio and proportion",
    ),
    Skill("g6-evaluate", 6, "algebra", "Value of an expression", "د افادې ارزښت", f"{_G6} Algebra"),
    Skill(
        "g6-equation", 6, "algebra", "Solving an equation", "د معادلې حل", f"{_G6} Linear equations"
    ),
    Skill(
        "g6-percent",
        6,
        "decimals",
        "Fraction to percent",
        "کسر په سلنه",
        f"{_G6} Financial arithmetic",
    ),
    Skill(
        "g6-tri-area",
        6,
        "geometry",
        "Area of a triangle",
        "د مثلث مساحت",
        f"{_G6} Perimeter and area",
    ),
    Skill(
        "g6-tri-angle",
        6,
        "geometry",
        "Third angle of a triangle",
        "د مثلث درېیمه زاویه",
        f"{_G6} Geometry",
    ),
    Skill(
        "g6-volume", 6, "measurement", "Volume of a cuboid", "د مکعب مستطیل حجم", f"{_G6} Solids"
    ),
    Skill("g6-mean", 6, "data", "Mean of a set", "د معلوماتو اوسط", f"{_G6} Information handling"),
    Skill(
        "g6-pie", 6, "data", "Pie graph angles", "د کلچې ګراف زاویې", f"{_G6} Information handling"
    ),
    Skill(
        "g6-profit",
        6,
        "money",
        "Profit and loss",
        "ګټه او تاوان",
        f"{_G6} Financial arithmetic",
        money_topic="earning",
    ),
    Skill(
        "g6-discount",
        6,
        "money",
        "Discount",
        "تخفیف",
        f"{_G6} Financial arithmetic",
        money_topic="prices-change",
    ),
    Skill(
        "g6-records",
        6,
        "money",
        "Keeping a money record",
        "د پیسو حساب",
        f"{_G6} Integers",
        money_topic="records",
    ),
    Skill(
        "g6-budget",
        6,
        "money",
        "Planning a budget",
        "د لګښت پلان",
        f"{_G6} Financial arithmetic",
        money_topic="planning",
    ),
)

BY_KEY: dict[str, Skill] = {s.key: s for s in SKILLS}


def skills_for(grade: int | None = None, strand: str | None = None) -> list[Skill]:
    return [
        s
        for s in SKILLS
        if (grade is None or s.grade == grade) and (strand is None or s.strand == strand)
    ]


def strands_for(grade: int) -> list[str]:
    return [k for k in STRANDS if any(s.grade == grade and s.strand == k for s in SKILLS)]
