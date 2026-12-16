"""Re-spell bundled Pashto from Afghan to Peshawar spelling (mashal/orthography.py).

The content was first written in Afghan spelling. This converts it, word by word, by fixed
rules and word lists that a native speaker can check and change:

1. Word-final ي (Afghan *-i*) becomes ی, the Peshawar *-i*: کوي → کوی, ښوونځي → ښوونځی.
   Any ي inside a word becomes ی too (Pakistani keyboards type ی everywhere).
2. Word-final ی (Afghan *-ay*) becomes ے: سړی → سړے, ځای → ځاے, دی "is" → دے.
   Words in ``KEEP_FINAL_YE`` keep ی (their ی is not *-ay*).
3. Word-final ه that is said *-ə* becomes ۀ, for the words in ``SCHWA_WORDS`` only: زړه → زړۀ.
   ه said *-a* (هغه, ونه, سره) stays. Two words are spelled by meaning:
   - نه: "not" (nə) → نۀ; after له (or لۀ, تر) in the same clause it is "from" (na), kept.
   - ته: "you" (tə) → تۀ at the start of a clause; elsewhere it is "to" (ta), kept.

Parts of a word joined with a zero-width non-joiner are converted one by one.

Rule 2 cannot tell Afghan -ay from Peshawar -i (both are a final ی), so the conversion runs once:
``--write`` leaves alone any file that already has ے or ۀ, and ``--check`` reports files that
still hold the Afghan ي.

Every change is a draft for a native speaker: ``python -m mashal.respell --list`` prints the
words it changes, so a reviewer can check them and edit the lists here.

    python -m mashal.respell --check   # exit 1 if a bundled file still has the Afghan ي
    python -m mashal.respell --write   # re-spell bundled files not yet in Peshawar spelling
    python -m mashal.respell --list    # every distinct word change, with counts
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent

# Pashto letters and marks (no punctuation, digits or tatweel).
WORD = re.compile(r"[ء-غف-ٰٟ-ۓە‌]+")
CLAUSE_END = re.compile(r"[.،؟؛!?\n:۔|\"]")
ZWNJ = "‌"
AF_I = "ي"  # ي
YE = "ی"  # ی
YE_BARREE = "ے"  # ے
HEH = "ه"  # ه
HEH_YEH = "ۀ"  # ۀ

# Final ی that is not -ay: letters on their own, Arabic حتی, the English letter name "آی",
# the pronouns دوی and هغوی (-i), and words to confirm with a native speaker.
KEEP_FINAL_YE = {
    YE,
    "حتی",
    "آی",
    "دوی",
    "هغوی",
    "نهی",  # Tuesday: spelling varies by area (docs/context), left for the workshop
    "پلی",  # "applied" (pəli): not -ay
}

# Words whose final ه is said -ə, written ۀ in Peshawar spelling.
SCHWA_WORDS = {
    "زه": "زۀ",  # I
    "په": "پۀ",  # in, on
    "له": "لۀ",  # from
    "که": "کۀ",  # if
    "به": "بۀ",  # will (future)
    "څه": "څۀ",  # what, some
    "وه": "وۀ",  # was
    "مه": "مۀ",  # don't
    "شه": "شۀ",  # become!
    "ښه": "ښۀ",  # good
    "زړه": "زړۀ",  # heart
    "اوبه": "اوبۀ",  # water
    "خواړه": "خواړۀ",  # food
    "خواږه": "خواږۀ",  # sweet (plural)
    "واړه": "واړۀ",  # small (plural), all
    "دواړه": "دواړۀ",  # both
    "ساړه": "ساړۀ",  # cold
    "اوړه": "اوړۀ",  # flour
    "واښه": "واښۀ",  # grass
    "مړه": "مړۀ",  # dead (plural)
    "کاله": "کالۀ",  # years
    "پنځه": "پنځۀ",  # five
    "اووه": "اووۀ",  # seven
    "اوه": "اوۀ",  # seven
    "اته": "اتۀ",  # eight
    "نهه": "نهۀ",  # nine
}
FROM_WORDS = {"له", "لۀ", "تر"}


def _part(part: str) -> str:
    if not part or part in KEEP_FINAL_YE or part == AF_I:
        return part
    if part.endswith(AF_I):
        return part.replace(AF_I, YE)
    part = part.replace(AF_I, YE)
    if part.endswith(YE) and len(part) > 1 and part not in KEEP_FINAL_YE:
        return part[:-1] + YE_BARREE
    return SCHWA_WORDS.get(part, part)


def respell_word(word: str) -> str:
    """One word (no context): rules 1-3, without the نه/ته meaning rules."""
    return ZWNJ.join(_part(p) for p in word.split(ZWNJ))


def respell(text: str) -> str:
    """Re-spell a text from Afghan to Peshawar spelling (see the module notes)."""
    out: list[str] = []
    pos = 0
    clause_start = True
    seen_from = False
    for m in WORD.finditer(text):
        gap = text[pos : m.start()]
        if CLAUSE_END.search(gap) or pos == 0:
            clause_start, seen_from = True, False
        out.append(gap)
        word = m.group()
        if word == "نه":
            new = word if seen_from else "نۀ"
            seen_from = False
        elif word == "ته":
            new = "تۀ" if clause_start else word
        else:
            new = respell_word(word)
        if word in FROM_WORDS:
            seen_from = True
        out.append(new)
        clause_start = False
        pos = m.end()
    out.append(text[pos:])
    return "".join(out)


# Bundled files with Pashto that pupils or teachers see. The Python files hold Pashto only
# inside strings; letter tables in code are single letters or letter runs, which the rules leave
# alone (they end in other letters or are listed in KEEP_FINAL_YE).
SKIP = {
    "orthography.py",
    "respell.py",
    "content.py",  # library/content.py: look-alike letter table
    "practice.py",  # library/practice.py: letter groups
    "comprehension.py",
    "evaluate.py",
    "translation_eval.py",
}
SKIP_DIRS = {"evalsets", "__pycache__"}  # AI test sets: references are folded when scored
SUFFIXES = {".json", ".html", ".py", ".js", ".txt", ".csv"}


def bundled_files(root: Path = ROOT) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SUFFIXES or SKIP_DIRS & set(path.parts):
            continue
        if path.name in SKIP and path.suffix == ".py":
            continue
        out.append(path)
    return out


def is_peshawar(text: str) -> bool:
    """Already re-spelled: has a Peshawar-only letter."""
    return YE_BARREE in text or HEH_YEH in text


def afghan_words(text: str) -> list[str]:
    """Words with the Afghan ي (a single letter on its own is allowed: letter tables)."""
    return [w for w in WORD.findall(text) if AF_I in w and w != AF_I]


def changes(text: str) -> Counter[tuple[str, str]]:
    old = WORD.findall(text)
    new = WORD.findall(respell(text))
    return Counter((a, b) for a, b in zip(old, new, strict=True) if a != b)


def main(argv: list[str]) -> int:
    mode = argv[0] if argv else "--check"
    todo = []
    total: Counter[tuple[str, str]] = Counter()
    for path in bundled_files():
        text = path.read_text(encoding="utf-8")
        if mode == "--check":
            if afghan_words(text):
                todo.append(path)
            continue
        if is_peshawar(text):
            continue
        new = respell(text)
        if new != text:
            todo.append(path)
            total += changes(text)
            if mode == "--write":
                path.write_text(new, encoding="utf-8")
    if mode == "--list":
        for (a, b), n in sorted(total.items(), key=lambda x: (-x[1], x[0])):
            print(f"{n}\t{a}\t{b}")
        return 0
    for path in todo:
        print(path.relative_to(ROOT.parent))
    if mode == "--check" and todo:
        print(f"{len(todo)} file(s) still have the Afghan ي (see mashal/respell.py)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
