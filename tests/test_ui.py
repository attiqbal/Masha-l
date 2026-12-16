"""The shared design system: app bar, offline note, calm demo health page, inline maps."""

from mashal.core.demo import build_demo_hub, create_demo_school
from mashal.web import inline_map


def test_every_page_has_skip_link_brand_and_hidden_offline_note(client):
    page = client.get("/").text
    assert 'class="skip" href="#main"' in page and 'id="main"' in page
    assert 'class="brand" href="/"' in page
    # The note is hidden until display.js sees the tablet go offline; no JavaScript, no note.
    assert "data-offline-note hidden" in page


def test_health_page_is_calm_on_the_demo_hub(client, db):
    build_demo_hub(db)
    db.commit()
    page = client.get("/ops/health").text
    assert "This is the demo hub" in page
    assert "Act now" not in page and "ops-fail" not in page
    assert "Set up at install" in page


def test_health_page_keeps_real_warnings_on_a_school_hub(client, db):
    page = client.get("/ops/health").text  # an empty hub, not the demo
    assert "This is the demo hub" not in page
    assert "Act now" in page or "Check soon" in page or "OK" in page


def test_demo_school_name_is_the_marker(db):
    from mashal.core.demo import is_demo_hub

    assert not is_demo_hub(db)
    create_demo_school(db)
    db.flush()
    assert is_demo_hub(db)


def test_inline_map_only_reads_bundled_map_files():
    svg = inline_map("/static/subjects/geography/maps/world.svg")
    assert svg is not None and str(svg).startswith("<svg") and 'class="geo-map"' in svg
    for bad in (
        "/static/subjects/geography/maps/../../../base.css",
        "/static/base.css",
        "/static/subjects/geography/maps/nope.svg",
        "https://example.org/x.svg",
        "",
        None,
    ):
        assert inline_map(bad) is None
