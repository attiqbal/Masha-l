"""Plugs the security middleware into the app (see mashal/main.py: feature packages).

Also turns two kinds of failure into plain answers instead of a server error page:

- a number too large for the database (``/library/read/99999999999999999999``) is "not found";
- a hub too busy to take a write within ``mashal.db.BUSY_TIMEOUT_S`` answers 503 with
  Retry-After. Tablets keep their outbox on any 5xx and send it again later, so nothing is lost.
"""

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from mashal.security.middleware import SecurityMiddleware
from mashal.security.throttle import for_app

router = APIRouter()

RETRY_AFTER_S = 5


def _busy() -> PlainTextResponse:
    return PlainTextResponse(
        "The hub is busy. Try again in a moment.",
        status_code=503,
        headers={"Retry-After": str(RETRY_AFTER_S)},
    )


async def _too_large_number(request: Request, exc: OverflowError) -> PlainTextResponse:
    return PlainTextResponse("Not found.", status_code=404)


async def _database_error(request: Request, exc: OperationalError) -> PlainTextResponse:
    if "locked" in str(exc.orig) or "busy" in str(exc.orig):
        return _busy()
    raise exc


async def _pool_timeout(request: Request, exc: PoolTimeout) -> PlainTextResponse:
    return _busy()


def setup(app: FastAPI) -> None:
    for_app(app)
    app.add_middleware(SecurityMiddleware)
    app.add_exception_handler(OverflowError, _too_large_number)
    app.add_exception_handler(OperationalError, _database_error)
    app.add_exception_handler(PoolTimeout, _pool_timeout)
