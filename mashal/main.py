"""App factory. Feature areas plug in as routers without editing this file.

Each feature package (core, library, reading_check, ops, ai) may expose a module named
``routes`` with a FastAPI ``router`` and, optionally, a ``setup(app)`` function. The
factory includes every one it finds, so parallel work on separate packages does not
collide here.
"""

import importlib
import logging

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from mashal import __version__
from mashal.config import Settings, load_settings
from mashal.core.security import load_or_create_secret
from mashal.db import Base, get_db, make_engine, make_sessionmaker
from mashal.web import STATIC_DIR

log = logging.getLogger(__name__)

FEATURE_PACKAGES = (
    "core",
    "library",
    "reading_check",
    "ops",
    "ai",
    "security",
    "tablet",
    "subjects",
    "helpdesk",
)


__all__ = ["create_app", "get_db"]


def _feature_modules() -> list:
    modules = []
    for pkg in FEATURE_PACKAGES:
        name = f"mashal.{pkg}.routes"
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name in (name, f"mashal.{pkg}"):
                continue  # this feature is not built yet
            raise
        modules.append(module)
    return modules


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    # Import models so every table is registered before create_all.
    importlib.import_module("mashal.models")
    Base.metadata.create_all(engine)
    from mashal.core.content_models import upgrade_content_tables

    upgrade_content_tables(engine)

    # No /docs, /redoc or /openapi.json: they would list every page and form to anyone on the
    # school Wi-Fi, and nobody at a school needs them.
    app = FastAPI(
        title="Masha'l hub", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.secret_key = load_or_create_secret(settings.data_dir, settings.secret_key)

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok", "version": __version__, "ai_enabled": settings.ai_enabled}

    for module in _feature_modules():
        app.include_router(module.router)
        # Optional hook for exception handlers, middleware or startup work.
        if hasattr(module, "setup"):
            module.setup(app)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
