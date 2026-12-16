"""Which subjects this hub knows about.

A subject package ``mashal/subjects/<key>/`` exports ``SUBJECT = SubjectSpec(...)`` in its
``__init__.py``. It may also have ``routes.py`` (a ``router``, optional ``setup(app)``) and
``models.py``; both are loaded automatically. Pashto reading is built in: it is the library
and the reading check.
"""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType

PACKAGE_DIR = Path(__file__).parent


@dataclass(frozen=True)
class SubjectSpec:
    key: str  # lower-case slug, also the package name and the URL part
    name_ps: str
    name_en: str
    icon: str = "📘"  # an emoji, shown on the pupil's tile
    order: int = 50  # tiles are sorted by this
    grades: tuple[int, ...] = (5, 6)
    lang: str = "ps"  # language of most of the content: "ps" (right to left) or "en"
    home_url: str | None = None  # the pupil tile's link; default /subjects/<key>
    teacher_url: str | None = None  # a teacher page of the subject's own, linked from /teacher

    @property
    def url(self) -> str:
        return self.home_url or f"/subjects/{self.key}"

    @property
    def dir(self) -> str:
        return "ltr" if self.lang == "en" else "rtl"


PASHTO = SubjectSpec(
    key="pashto",
    name_ps="پښتو لوستل",
    name_en="Pashto reading",
    icon="📚",
    order=0,
    home_url="/library/",
)


def _subject_packages() -> list[str]:
    return sorted(
        m.name
        for m in pkgutil.iter_modules([str(PACKAGE_DIR)])
        if m.ispkg and m.name.isidentifier()
    )


@cache
def subjects() -> dict[str, SubjectSpec]:
    """Every subject: Pashto reading first, then each package's SUBJECT, by order."""
    found = [PASHTO]
    for name in _subject_packages():
        module = importlib.import_module(f"mashal.subjects.{name}")
        spec = getattr(module, "SUBJECT", None)
        if not isinstance(spec, SubjectSpec):
            continue
        if spec.key != name:
            raise ValueError(f"mashal.subjects.{name}: SUBJECT.key must be {name!r}")
        found.append(spec)
    found.sort(key=lambda s: (s.order, s.key))
    return {s.key: s for s in found}


def subject_keys() -> set[str]:
    return set(subjects())


def get(key: str) -> SubjectSpec | None:
    return subjects().get(key)


def import_subject_modules(module: str) -> list[ModuleType]:
    """Import ``mashal.subjects.<key>.<module>`` for every subject package that has one."""
    loaded = []
    for name in _subject_packages():
        full = f"mashal.subjects.{name}.{module}"
        try:
            loaded.append(importlib.import_module(full))
        except ModuleNotFoundError as exc:
            if exc.name != full:
                raise
    return loaded
