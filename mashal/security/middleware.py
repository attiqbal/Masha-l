"""One ASGI middleware for the checks every request gets.

- **Cross-site requests**: a form post, upload or API call must come from a page the hub served.
  Session cookies are already SameSite=Strict; this also refuses any state-changing request
  whose Origin (or, failing that, Referer) names another site, which covers old tablet
  browsers that ignore SameSite. Requests with neither header (scripts, the tests) pass.
- **Request size**: bodies larger than ``MASHAL_MAX_UPLOAD_MB`` (default 70 MB, a little more
  than the largest elder recording) are refused before they are read into memory or onto disk.
- **Response headers**: no framing, no MIME sniffing (so an uploaded file is never run as a
  page), a content security policy that keeps every page on the hub, no referrer to other sites,
  and ``no-store`` on teacher pages so the next person on a shared tablet cannot go Back into them.
- **Idle sign-out**: each page a signed-in teacher opens moves their idle clock on
  (``mashal.core.auth.TEACHER_IDLE_MINUTES``); the 8-hour limit never moves.
"""

from __future__ import annotations

import os
import time
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

from starlette.responses import PlainTextResponse, Response

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
DEFAULT_MAX_UPLOAD_MB = 70
REFRESH_AFTER_S = 60

CSP = "; ".join(
    [
        "default-src 'self'",
        # Some pages have small inline scripts (print buttons, the reading-check timer).
        "script-src 'self' 'unsafe-inline'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",
        "font-src 'self'",
        "connect-src 'self'",
        "worker-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "same-origin",
    "content-security-policy": CSP,
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    # The elder-story recorder needs the microphone; nothing needs the camera or location.
    "permissions-policy": "camera=(), geolocation=(), microphone=(self)",
}


def max_upload_bytes() -> int:
    mb = int(os.environ.get("MASHAL_MAX_UPLOAD_MB", DEFAULT_MAX_UPLOAD_MB))
    return mb * 1024 * 1024


def _origin_of(url: str, default_scheme: str) -> str | None:
    parts = urlsplit(url)
    if not parts.scheme or not parts.hostname:
        return None
    return _normal(parts.scheme, parts.hostname, parts.port)


def _normal(scheme: str, host: str, port: int | None) -> str:
    scheme = scheme.lower()
    default = {"http": 80, "https": 443}.get(scheme)
    port_part = "" if port in (None, default) else f":{port}"
    return f"{scheme}://{host.lower()}{port_part}"


def _own_origin(scope: dict, headers: dict[str, str]) -> str | None:
    host = headers.get("host")
    if not host:
        return None
    parts = urlsplit(f"//{host}")
    if not parts.hostname:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    return _normal(scope.get("scheme", "http"), parts.hostname, port)


def cross_site(scope: dict, headers: dict[str, str]) -> bool:
    """True if a state-changing request plainly came from a page on another site."""
    # Browsers since about 2020 say where a request comes from, even when a page has hidden
    # its Origin and Referer (referrerpolicy="no-referrer").
    if headers.get("sec-fetch-site") == "cross-site":
        return True
    own = _own_origin(scope, headers)
    origin = headers.get("origin")
    if origin is not None:
        if origin == "null":
            return True
        return own is None or _origin_of(origin, scope.get("scheme", "http")) != own
    referer = headers.get("referer")
    if referer:
        return own is None or _origin_of(referer, scope.get("scheme", "http")) != own
    return False


def _cookie_header(response: Response) -> bytes | None:
    for name, value in response.raw_headers:
        if name == b"set-cookie":
            return value
    return None


def _refreshed_teacher_cookie(scope: dict, headers: dict[str, str]) -> bytes | None:
    from mashal.core import auth
    from mashal.core.security import unsign

    raw = headers.get("cookie")
    if not raw:
        return None
    jar = SimpleCookie()
    try:
        jar.load(raw)
    except Exception:  # noqa: BLE001 - a malformed cookie header just means no refresh
        return None
    morsel = jar.get(auth.TEACHER_COOKIE)
    if morsel is None:
        return None
    app = scope.get("app")
    secret = getattr(getattr(app, "state", None), "secret_key", None)
    if not secret:
        return None
    data = unsign(secret, morsel.value)
    now = time.time()
    if not auth.teacher_session_live(data, now) or now - data["seen"] < REFRESH_AFTER_S:
        return None
    data = {k: v for k, v in data.items() if k != "exp"}
    data["seen"] = int(now)
    token, max_age = auth.teacher_token(secret, data)
    response = Response()
    response.set_cookie(
        auth.TEACHER_COOKIE,
        token,
        max_age=max_age,
        httponly=True,
        samesite="strict",
        secure=scope.get("scheme") == "https",
    )
    return _cookie_header(response)


class SecurityMiddleware:
    def __init__(self, app, max_body: int | None = None) -> None:  # type: ignore[no-untyped-def]
        self.app = app
        self.max_body = max_body

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        method = scope["method"].upper()
        limit = self.max_body if self.max_body is not None else max_upload_bytes()

        if method in UNSAFE_METHODS and cross_site(scope, headers):
            await PlainTextResponse("Cross-site request refused.", 403)(scope, receive, send)
            return
        length = headers.get("content-length")
        if length is not None:
            try:
                too_big = int(length) > limit
            except ValueError:
                too_big = True
            if too_big:
                await PlainTextResponse("Request too large.", 413)(scope, receive, send)
                return

        received = 0
        exceeded = False
        started = False

        async def counted_receive():  # type: ignore[no-untyped-def]
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    return {"type": "http.disconnect"}
            return message

        path = scope.get("path", "")
        refresh = None if path.startswith("/static/") else _refreshed_teacher_cookie(scope, headers)
        teacher_request = refresh is not None or "mashal_teacher=" in headers.get("cookie", "")

        async def send_with_headers(message):  # type: ignore[no-untyped-def]
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                out = list(message.get("headers", []))
                present = {k.lower() for k, _ in out}
                for name, value in SECURITY_HEADERS.items():
                    if name.encode() not in present:
                        out.append((name.encode(), value.encode()))
                content_type = dict(out).get(b"content-type", b"")
                if (
                    teacher_request
                    and content_type.startswith(b"text/html")
                    and b"cache-control" not in present
                ):
                    out.append((b"cache-control", b"no-store"))
                sets_teacher = any(
                    k.lower() == b"set-cookie" and v.startswith(b"mashal_teacher=") for k, v in out
                )
                if refresh is not None and not sets_teacher:
                    out.append((b"set-cookie", refresh))
                message = dict(message, headers=out)
            await send(message)

        try:
            await self.app(scope, counted_receive, send_with_headers)
        except Exception:
            if exceeded and not started:
                await PlainTextResponse("Request too large.", 413)(scope, receive, send)
                return
            raise
        if exceeded and not started:
            await PlainTextResponse("Request too large.", 413)(scope, receive, send)
