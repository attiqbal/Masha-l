"""Browser tests: a real hub (the demo school) served by uvicorn, driven by Playwright.

    uv sync --group e2e && uv run playwright install chromium
    uv run pytest tests_e2e

Set MASHAL_SCREENSHOTS=docs/screenshots to save the README screenshots while the tests run.
"""

import os
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from mashal.config import Settings
from mashal.core.demo import build_demo_hub
from mashal.main import create_app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def hub_url(tmp_path_factory):
    data = tmp_path_factory.mktemp("hub")
    app = create_app(Settings(data_dir=data, secret_key="e2e"))
    with app.state.sessionmaker() as db:
        build_demo_hub(db)
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("hub did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    # A shared classroom tablet: portrait, touch.
    return {**browser_context_args, "viewport": {"width": 1024, "height": 1366}}


@pytest.fixture
def shot(page):
    """shot("name") saves a screenshot when MASHAL_SCREENSHOTS names a folder."""
    folder = os.environ.get("MASHAL_SCREENSHOTS")

    def take(name: str, full_page: bool = False) -> None:
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=f"{folder}/{name}.png", full_page=full_page)

    return take
