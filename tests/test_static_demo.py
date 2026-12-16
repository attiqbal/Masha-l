import re

from mashal.core.static_demo import _out_path, build_static_demo


def test_out_path_turns_queries_into_folders():
    assert _out_path("/teacher/content?status=published") == "teacher/content/_status-published/"
    assert _out_path("/library/") == "library/"


def test_static_demo_is_self_contained(tmp_path):
    out = tmp_path / "site"
    n = build_static_demo(out, base="/Masha-l/")
    assert n > 50
    for page in (
        "index.html",
        "library/index.html",
        "teacher/content/index.html",
        "reading-check/index.html",
        "admin/index.html",
        "ai/status/index.html",
        "static/fonts/NotoNaskhArabic-Regular.subset.woff2",
        ".nojekyll",
    ):
        assert (out / page).exists(), page
    for html in out.rglob("*.html"):
        text = html.read_text(encoding="utf-8")
        assert "testserver" not in text, html
        assert "static-demo-note" in text, html  # every page says it is a static copy
        # Every link inside the hub points under the base path.
        for url in re.findall(r'(?:href|src|action)="(/[^"]*)"', text):
            assert url.startswith("/Masha-l/"), (html, url)
    assert not (out / "library" / "sw.js").exists()

    # The web app manifest stays a file, not a page.
    assert (out / "manifest.webmanifest").is_file()
    # The language switch is not followed: the teacher pages stay in one language.
    assert not (out / "reading-check" / "lang").exists()
    for html in (out / "reading-check").rglob("index.html"):
        text = html.read_text(encoding="utf-8")
        assert "/reading-check/lang" not in text, html
        assert '<html lang="en"' in text, html
    # Every page link leads somewhere that exists in the copy.
    missing = set()
    for html in out.rglob("*.html"):
        for url in re.findall(r'href="/Masha-l/([^"#?]*)', html.read_text(encoding="utf-8")):
            target = out / url
            if not (target.is_file() or (target / "index.html").is_file()):
                missing.add(url)
    assert not missing, sorted(missing)[:20]
