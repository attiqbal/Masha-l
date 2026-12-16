"""CSV files that are safe to open in a spreadsheet.

Reports carry text that people typed (pupil and class names) or that came from another hub
(school names in district sync files). A cell such as ``=HYPERLINK("http://...", "Open")``
is run as a formula when the file is opened in Excel or LibreOffice. Cells that start with
``= + - @``, a tab or a carriage return, and are not plain numbers, get a leading apostrophe,
which spreadsheets show as text. Numbers, including negative ones, are left alone.
"""

from __future__ import annotations

import csv
from typing import Any

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        try:
            float(value)
        except ValueError:
            return "'" + value
    return value


class _Writer:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def writerow(self, row: Any) -> Any:
        return self._inner.writerow([cell(v) for v in row])

    def writerows(self, rows: Any) -> None:
        for row in rows:
            self.writerow(row)


def writer(fh: Any, **kw: Any) -> _Writer:
    """Like csv.writer, with every cell made safe."""
    return _Writer(csv.writer(fh, **kw))


class DictWriter(csv.DictWriter):
    """Like csv.DictWriter, with every cell made safe."""

    def writerow(self, rowdict: Any) -> Any:
        return super().writerow({k: cell(v) for k, v in rowdict.items()})

    def writerows(self, rowdicts: Any) -> None:
        for row in rowdicts:
            self.writerow(row)
