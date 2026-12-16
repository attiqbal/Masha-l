"""A static, click-through copy of the demo hub, for hosting on GitHub Pages.

    uv run mashal demo --static site --base /Masha-l/

Builds the demo school in a temporary folder, signs in as the head teacher, opens the "tablet"
for Grade 5 with one pupil signed in, then follows every same-site link from the start pages
and saves each page as ``<path>/index.html``. Links, scripts and styles are rewritten to work
under ``--base``. Nothing that changes data works in the copy: every form shows a note
pointing to ``uv run mashal demo`` for the real hub.
"""

import re
import shutil
import tempfile
from collections import deque
from html import escape, unescape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit

from fastapi.testclient import TestClient
from sqlalchemy import select

from mashal.config import Settings
from mashal.core.demo import DEMO_PIN, build_demo_hub
from mashal.core.models import Pupil, SchoolClass, Teacher

START = [
    "/",
    "/teacher",
    "/teacher/content",
    "/admin",
    "/reading-check/",
    "/library/",
    "/library/letters",
    "/library/practice",
    "/library/api/deck",
    "/ops/health",
    "/ai/status",
    "/signin",
    "/pupil",
    "/teacher/signin",
]
# The teacher-page language switch sets a cookie; following it would turn the rest of the copy
# into a mix of languages. The copy stays in English and the switch links back to the same page.
LANG_SWITCH = re.compile(r"^/reading-check/lang\b")
SKIP = re.compile(r"^/(library/sw\.js|healthz|docs|redoc|openapi\.json|reading-check/lang\b)")
PREFIXES = (
    "library",
    "static",
    "reading-check",
    "teacher",
    "admin",
    "ai",
    "ops",
    "signin",
    "pupil",
    "signout",
)
MAX_PAGES = 3000

BANNER = """<div id="static-demo-note" style="position:sticky;top:0;z-index:99;background:#1f2933;
color:#fff;padding:.5rem 1rem;font:15px/1.4 system-ui,sans-serif;direction:ltr;text-align:left">
<strong>Masha'l demo, static copy.</strong> Invented school and data; you can click around, but
buttons that save don't work here. For the real hub: <code>uv run mashal demo</code>.
<a href="{base}" style="color:#fde68a">Start</a> ·
<a href="https://github.com/attiqbal/Masha-l" style="color:#fde68a">Source</a>
<span id="static-demo-msg" style="color:#fde68a"></span></div>
<script>document.addEventListener("submit",function(e){e.preventDefault();
document.getElementById("static-demo-msg").textContent=" (Saving is off in this static copy.)";
},true);</script>
"""

LANDING = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Masha'l demo</title><link rel="stylesheet" href="{base}static/base.css">
<link rel="stylesheet" href="{base}static/fonts/fonts.css"></head>
<body>{banner}<main>
<h1>Masha'l <span lang="ps">مشعل</span></h1>
<p>Community-owned, offline Pashto reading for village schools. This is a static copy of the
demo hub: an invented school, Demo Primary School, with two classes.</p>
<ul class="stack">
<li><a class="button" href="{base}library/">Pupil tablet: the Pashto library</a></li>
<li><a class="button" href="{base}signin/">Pupil tablet: tap your name</a></li>
<li><a class="button" href="{base}pupil/">Pupil home: Pashto reading and the other subjects</a></li>
<li><a class="button" href="{base}teacher/">Teacher home</a></li>
<li><a class="button" href="{base}teacher/content/">Content waiting for teacher approval</a></li>
<li><a class="button" href="{base}reading-check/">One-minute reading checks and progress</a></li>
<li><a class="button" href="{base}admin/">Head teacher: classes, pupils, consent</a></li>
<li><a class="button" href="{base}ops/health/">Hub health page</a></li>
<li><a class="button" href="{base}ai/status/">AI status: all off until tested</a></li>
</ul>
<p class="muted">Pashto sample text is not yet checked by a native speaker.</p>
</main></body></html>
"""


def _out_path(url: str) -> str:
    """'/a/b?x=1' -> 'a/b/_x-1/'. Static hosts ignore queries, so they become folders."""
    parts = urlsplit(url)
    path = parts.path.strip("/")
    if parts.query:
        q = "_" + re.sub(r"[^A-Za-z0-9_-]+", "-", urlencode(sorted(parse_qsl(parts.query))))
        path = f"{path}/{q}" if path else q
    return f"{path}/" if path else ""


def _is_file(url: str) -> bool:
    last = urlsplit(url).path.rsplit("/", 1)[-1]
    return "." in last  # css, js, woff2, mp3, json ...


def _local(url: str, page_url: str) -> str | None:
    """The hub path a link points to, or None if it leaves the hub."""
    url = unescape(url).strip()
    if url.startswith("http://testserver"):
        url = url.removeprefix("http://testserver") or "/"
    if not url or url.startswith(("#", "mailto:", "javascript:", "data:", "//")):
        return None
    if re.match(r"^[a-z]+:", url):
        return None
    return urljoin(page_url, url).split("#", 1)[0]


def _lang_switch_target(path: str) -> str:
    """'/reading-check/lang?to=ps&next=/reading-check/x' -> '/reading-check/x'."""
    nxt = dict(parse_qsl(urlsplit(path).query)).get("next", "")
    return nxt if nxt.startswith("/reading-check") and "//" not in nxt else "/reading-check/"


def _target(path: str, base: str) -> str:
    return base + (path.lstrip("/") if _is_file(path) else _out_path(path))


_ATTR = re.compile(r'\b(href|src|action)=(["\'])([^"\']*)\2')
_CSS_URL = re.compile(r'url\((["\']?)([^"\')]+)\1\)')


def _process(text: str, page_url: str, base: str, css: bool = False) -> tuple[str, list[str]]:
    """Rewrite same-hub links for the static copy; return the text and the links found."""
    found: list[str] = []

    def attr(m: re.Match) -> str:
        path = _local(m.group(3), page_url)
        if path is None:
            return m.group(0)
        if LANG_SWITCH.match(path):
            path = _lang_switch_target(path)
        found.append(path)
        return f"{m.group(1)}={m.group(2)}{escape(_target(path, base))}{m.group(2)}"

    def css_url(m: re.Match) -> str:
        path = _local(m.group(2), page_url)
        if path is None:
            return m.group(0)
        found.append(path)
        return f'url("{_target(path, base)}")'

    text = _CSS_URL.sub(css_url, text) if css else _ATTR.sub(attr, text)
    # Absolute URLs from url_for inside scripts, then absolute paths ("/library/api/deck").
    text = re.sub(r"([\"'`])http://testserver/", r"\1/", text)
    pref = "|".join(re.escape(p) for p in PREFIXES)
    text = re.sub(rf"([\"'`])/({pref})\b", lambda m: f"{m.group(1)}{base}{m.group(2)}", text)
    return text, found


def _signed_in_client(app) -> TestClient:
    client = TestClient(app, follow_redirects=False)
    with app.state.sessionmaker() as db:
        head = db.scalars(select(Teacher).where(Teacher.role == "head")).first()
        grade5 = db.scalars(select(SchoolClass).where(SchoolClass.grade == 5)).first()
        pupil = db.scalars(select(Pupil).where(Pupil.class_id == grade5.id)).first()
        ids = head.id, grade5.id, pupil.id
    form = {"teacher_id": ids[0], "pin": DEMO_PIN}
    client.post("/teacher/signin", data=form)
    client.post("/teacher/device/open", data={"class_id": ids[1]})
    client.post("/signin", data={"pupil_id": ids[2]})
    client.post("/teacher/signin", data=form)  # opening the device signed the head out
    return client


def build_static_demo(out_dir: Path, base: str = "/") -> int:
    """Write the static demo into out_dir (replacing it). Returns the number of files."""
    from mashal.main import create_app

    base = "/" + base.strip("/") + "/" if base.strip("/") else "/"
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(Settings(data_dir=Path(tmp), secret_key="static-demo"))  # noqa: S106
        with app.state.sessionmaker() as db:
            build_demo_hub(db)
        client = _signed_in_client(app)

        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
        banner = BANNER.replace("{base}", base)
        seen: set[str] = set()
        queue = deque(START)
        written = 0
        while queue and written < MAX_PAGES:
            url = queue.popleft()
            if url in seen or SKIP.match(url) or url == "/":
                seen.add(url)
                continue
            seen.add(url)
            r = client.get(url)
            if r.status_code != 200:
                continue
            ctype = r.headers.get("content-type", "")
            if "json" in ctype and "/api/" not in url and not _is_file(url):
                # A JSON page people open (e.g. /ai/status): show it as a page.
                page = f"<!doctype html><html><body><pre>{escape(r.text)}</pre></body></html>"
                target = out_dir / _out_path(url) / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(page.replace("<body>", "<body>" + banner), encoding="utf-8")
                written += 1
                continue
            if _is_file(url) or "html" not in ctype and "css" not in ctype:
                target = out_dir / (urlsplit(url).path.lstrip("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                body = r.content
                if "javascript" in ctype or "css" in ctype:
                    text, more = _process(r.text, url, base, css="css" in ctype)
                    queue.extend(u for u in more if u not in seen)
                    body = text.encode()
                target.write_bytes(body)
                written += 1
                continue
            html, more = _process(r.text, url, base)
            queue.extend(u for u in more if u not in seen)
            html = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + banner, html, count=1)
            target = out_dir / _out_path(url) / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(html, encoding="utf-8")
            written += 1

        (out_dir / "index.html").write_text(
            LANDING.replace("{banner}", banner).replace("{base}", base), encoding="utf-8"
        )
        (out_dir / ".nojekyll").write_text("")
    return written + 1
