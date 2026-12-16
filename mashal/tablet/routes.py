"""Hub pages for tablets (docs/TABLET.md).

- /manifest.webmanifest: lets a tablet add Masha'l to its home screen as an app.
- /tablet/hub.json: who this hub is, for the kiosk app. Public facts only, no pupil data.
- /tablet/display-test: a page to judge a tablet's screen (Pashto text, contrast, touch).
"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from mashal import __version__
from mashal.ops import tls
from mashal.ops.config import paths_from_settings
from mashal.web import templates

router = APIRouter(tags=["tablet"])

THEME = "#b45309"
BACKGROUND = "#fffbf5"
HTTPS_PORT = 8443


def manifest() -> dict:
    icons = "/static/tablet"
    return {
        "id": "/",
        "name": "مشعل · Masha'l",
        "short_name": "مشعل",
        "description": "Pashto reading at school, on the school's own hub.",
        "lang": "ps",
        "dir": "rtl",
        # Pupils start at the class sign-in; the library's service worker keeps their pages
        # once the hub serves HTTPS.
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "any",
        "background_color": BACKGROUND,
        "theme_color": THEME,
        "categories": ["education"],
        "icons": [
            {"src": f"{icons}/icon.svg", "sizes": "any", "type": "image/svg+xml"},
            {"src": f"{icons}/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": f"{icons}/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {
                "src": f"{icons}/icon-maskable-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }


@router.get("/manifest.webmanifest")
def web_manifest() -> JSONResponse:
    return JSONResponse(
        manifest(),
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/tablet/hub.json")
def hub_identity(request: Request) -> JSONResponse:
    """The kiosk app reads this over HTTPS after enrolment, to check it reached a Masha'l hub
    signed by the authority it was set up with. Never pupil or school data."""
    p = paths_from_settings(request.app.state.settings)
    on = tls.enabled(p)
    body = {
        "app": "mashal",
        "api": 1,
        "hub": tls.hub_names()[0],
        "version": __version__,
        "https": on,
        "https_port": HTTPS_PORT if on else None,
        "ca_sha256": tls.fingerprint(p) if on else None,
    }
    return JSONResponse(body, headers={"Cache-Control": "no-store"})


@router.get("/tablet/display-test", response_class=HTMLResponse)
def display_test(request: Request) -> HTMLResponse:
    sizes = [14, 16, 18, 22, 28, 36]
    greys = [0, 34, 68, 102, 136, 170, 204, 238]
    return templates.TemplateResponse(
        request,
        "tablet/display_test.html",
        {"sizes": sizes, "greys": greys, "lang": "en", "dir": "ltr"},
    )
