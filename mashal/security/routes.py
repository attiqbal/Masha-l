"""Plugs the security middleware into the app (see mashal/main.py: feature packages)."""

from fastapi import APIRouter, FastAPI

from mashal.security.middleware import SecurityMiddleware
from mashal.security.throttle import for_app

router = APIRouter()


def setup(app: FastAPI) -> None:
    for_app(app)
    app.add_middleware(SecurityMiddleware)
