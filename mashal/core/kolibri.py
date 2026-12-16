"""Kolibri-compatible export and import, so schools are never locked in to Masha'l.

Export writes a folder that Learning Equality's ricecooker "line-by-line" CSV chef reads to
build a Kolibri channel (https://github.com/learningequality/ricecooker):

    out/
      Channel.csv            one row: Title, Description, Domain, Source ID, Language, Thumbnail
      Content.csv            one row per folder and per file: "Path *", "Title *", ...
      mashal/                the channel folder
        grade-5/
          story-12-v1.zip    an HTML5 app: index.html (right to left) and style.css

Only published content is exported, with its licence (CC BY by default). Import reads a folder
in the same layout, Masha'l's own or another channel's, and turns each HTML5 app's text into a
**draft** made by the system. Nothing imported reaches pupils until teachers approve it.
"""

import csv
import html
import io
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from sqlalchemy.orm import Session

from mashal.core import content as wf
from mashal.core.content_models import ContentVersion

CHANNEL_DIR = "mashal"
CHANNEL_HEADER = ["Title", "Description", "Domain", "Source ID", "Language", "Thumbnail"]
CONTENT_HEADER = [
    "Path *",
    "Title *",
    "Source ID",
    "Description",
    "Author",
    "Language",
    "License ID *",
    "License Description",
    "Copyright Holder",
    "Thumbnail",
]
DEFAULT_LICENCE = "CC BY"
DEFAULT_HOLDER = "Masha'l contributors"
EXPORT_KINDS = ("story", "money_story", "passage", "knowledge_page", "exercise")
KIND_FROM_SOURCE = re.compile(r"^mashal:(?P<kind>[a-z_]+):")

_STYLE = """body{font-family:"Noto Naskh Arabic","Noto Sans Arabic",serif;font-size:1.4rem;
line-height:2;margin:1.5rem auto;max-width:40rem;padding:0 1rem;background:#fffbf5;color:#1f2933}
h1{font-size:1.8rem}ol.questions{margin-top:2rem}"""

MAX_PAGE_BYTES = 5 * 1024 * 1024


def _adults_only(version: ContentVersion) -> bool:
    """Help-desk guides for adults (docs/HELPDESK.md) are not pupil content: never exported."""
    meta = version.data.get("helpdesk") if isinstance(version.data, dict) else None
    return isinstance(meta, dict) and meta.get("audience") == "adults"


def _page(version: ContentVersion) -> str:
    lang = html.escape(version.item.language or "ps")
    paras = "\n".join(
        f"<p>{html.escape(p)}</p>" for p in re.split(r"\n\s*\n|\n", version.body or "") if p.strip()
    )
    questions = ""
    qs = (version.data or {}).get("questions") or []
    if qs:
        items = "\n".join(
            f"<li>{html.escape(q.get('ps') or q.get('text') or '')}</li>"
            for q in qs
            if isinstance(q, dict)
        )
        questions = f'<ol class="questions">\n{items}\n</ol>'
    return f"""<!doctype html>
<html lang="{lang}" dir="rtl">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(version.title)}</title><link rel="stylesheet" href="style.css"></head>
<body><article>
<h1>{html.escape(version.title)}</h1>
{paras}
{questions}
</article></body>
</html>
"""


def _html5_zip(version: ContentVersion) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("index.html", _page(version))
        z.writestr("style.css", _STYLE)
    return buf.getvalue()


def source_id(version: ContentVersion) -> str:
    return f"mashal:{version.item.kind}:{version.item_id}:v{version.version}"


def export_channel(
    db: Session,
    out_dir: Path,
    *,
    school_id: int | None = None,
    title: str = "Masha'l",
    description: str = "",
    language: str = "ps",
) -> int:
    """Write published content as a ricecooker CSV channel. Returns the number of files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    chan = out_dir / CHANNEL_DIR
    chan.mkdir(exist_ok=True)
    versions = [
        v
        for v in wf.published(db, school_id=school_id)
        if v.item.kind in EXPORT_KINDS and not _adults_only(v)
    ]

    with (out_dir / "Channel.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(CHANNEL_HEADER)
        w.writerow(
            [
                title,
                description or "Pashto reading content approved by teachers.",
                "mashal.local",
                "mashal-export",
                language,
                "",
            ]
        )

    rows = []
    folders: set[str] = set()
    for v in versions:
        folder = f"grade-{v.item.grade}" if v.item.grade else "all-grades"
        if folder not in folders:
            folders.add(folder)
            (chan / folder).mkdir(exist_ok=True)
            label = f"Grade {v.item.grade}" if v.item.grade else "All grades"
            rows.append([f"{CHANNEL_DIR}/{folder}", label, "", "", "", "", "", "", "", ""])
        name = f"{v.item.kind}-{v.item_id}-v{v.version}.zip"
        (chan / folder / name).write_bytes(_html5_zip(v))
        data = v.data or {}
        rows.append(
            [
                f"{CHANNEL_DIR}/{folder}/{name}",
                v.title,
                source_id(v),
                data.get("summary_en", ""),
                data.get("author", DEFAULT_HOLDER),
                v.item.language or language,
                _licence_id(data.get("licence")),
                "",
                data.get("author", DEFAULT_HOLDER),
                "",
            ]
        )

    with (out_dir / "Content.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(CONTENT_HEADER)
        w.writerows(sorted(rows, key=lambda r: r[0]))
    return len(versions)


def _licence_id(licence: str | None) -> str:
    """Kolibri licence ids are like "CC BY", "CC BY-SA"; ours may be "CC-BY-4.0"."""
    if not licence:
        return DEFAULT_LICENCE
    m = re.match(r"CC[- ](BY(?:-(?:SA|NC|ND|NC-SA|NC-ND))?)", licence.upper())
    return f"CC {m.group(1)}" if m else licence


# --- import -----------------------------------------------------------------------------


class _TextOfPage(HTMLParser):
    """Title from <h1> (or <title>), paragraphs from <p>, questions from <ol class=questions>."""

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.paragraphs: list[str] = []
        self.questions: list[str] = []
        self._tag: str | None = None
        self._buf: list[str] = []
        self._in_questions = False

    def handle_starttag(self, tag, attrs):  # type: ignore[no-untyped-def]
        if tag == "ol" and ("class", "questions") in attrs:
            self._in_questions = True
        if tag in ("h1", "title", "p", "li"):
            self._tag, self._buf = tag, []

    def handle_endtag(self, tag):  # type: ignore[no-untyped-def]
        if tag == "ol":
            self._in_questions = False
        if tag != self._tag:
            return
        text = " ".join("".join(self._buf).split())
        if text:
            if tag == "h1" or (tag == "title" and not self.title):
                self.title = text
            elif tag == "p":
                self.paragraphs.append(text)
            elif tag == "li" and self._in_questions:
                self.questions.append(text)
        self._tag = None

    def handle_data(self, data):  # type: ignore[no-untyped-def]
        if self._tag:
            self._buf.append(data)


@dataclass
class ImportReport:
    drafts: list[ContentVersion] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def import_channel(
    db: Session, in_dir: Path, *, kind: str = "story", grade: int | None = None
) -> ImportReport:
    """Read a ricecooker CSV channel folder; make a system draft from each HTML5 app."""
    report = ImportReport()
    with (in_dir / "Content.csv").open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        path = (row.get("Path *") or "").strip()
        if not path.lower().endswith(".zip"):
            if path and "." in Path(path).name:
                report.skipped.append(f"{path}: only HTML5 apps (.zip) are imported")
            continue
        file = (in_dir / path).resolve()
        if in_dir.resolve() not in file.parents or not file.is_file():
            report.skipped.append(f"{path}: file not found")
            continue
        try:
            with zipfile.ZipFile(file) as z:
                # A tiny zip can unpack to gigabytes; a story page is never this big.
                if z.getinfo("index.html").file_size > MAX_PAGE_BYTES:
                    report.skipped.append(f"{path}: index.html is too large")
                    continue
                page = z.read("index.html").decode("utf-8")
        except (zipfile.BadZipFile, KeyError, UnicodeDecodeError):
            report.skipped.append(f"{path}: no readable index.html")
            continue
        parsed = _TextOfPage()
        parsed.feed(page)
        if not parsed.paragraphs:
            report.skipped.append(f"{path}: no text found")
            continue
        m = KIND_FROM_SOURCE.match(row.get("Source ID") or "")
        item_kind = m.group("kind") if m and m.group("kind") in EXPORT_KINDS else kind
        folder = re.search(r"grade-(\d+)", path)
        data = {
            "imported_from": row.get("Source ID") or path,
            "licence": row.get("License ID *") or "",
            "author": row.get("Author") or row.get("Copyright Holder") or "",
        }
        if parsed.questions:
            data["questions"] = [{"ps": q} for q in parsed.questions]
        report.drafts.append(
            wf.create_item(
                db,
                wf.Actor.system(),
                kind=item_kind,
                title=(row.get("Title *") or parsed.title or Path(path).stem).strip(),
                body="\n\n".join(parsed.paragraphs),
                data=data,
                grade=grade if grade is not None else (int(folder.group(1)) if folder else None),
            )
        )
    return report
