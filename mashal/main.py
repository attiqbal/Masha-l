"""App factory. Feature areas plug in as routers without editing this file.

Each feature package (core, library, reading_check, ops, ai) may expose a module named
``routes`` with a FastAPI ``router``. The factory includes every one it finds, so parallel
work on separate packages does not collide here.
"""

import importlib
import logging
from collections.abc import Iterator

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from mashal import __version__
from mashal.config import Settings, load_settings
from mashal.db import Base, make_engine, make_sessionmaker
from mashal.web import STATIC_DIR

log = logging.getLogger(__name__)

FEATURE_PACKAGES = ("core", "library", "reading_check", "ops", "ai")


def _feature_routers() -> list:
    routers = []
    for pkg in FEATURE_PACKAGES:
        name = f"mashal.{pkg}.routes"
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name in (name, f"mashal.{pkg}"):
                continue  # this feature is not built yet
            raise
        routers.append(module.router)
    return routers


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    # Import models so every table is registered before create_all.
    importlib.import_module("mashal.models")
    Base.metadata.create_all(engine)

    app = FastAPI(title="Masha'l hub", version=__version__)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok", "version": __version__, "ai_enabled": settings.ai_enabled}

    for router in _feature_routers():
        app.include_router(router)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


def get_db(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one database session per request."""
    with request.app.state.sessionmaker() as session:
        yield session
