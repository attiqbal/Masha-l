"""Run the hub's website: plain HTTP on the school Wi-Fi always, and HTTPS beside it when the
hub has its own certificate (`mashal-ops tls init`). HTTP stays on so a tablet can still be set
up, and so nothing breaks for a tablet that does not trust the hub yet.

    mashal-ops serve [--port 8000] [--https-port 8443]

The start-at-boot jobs (ops/service/) run this command.
"""

from __future__ import annotations

import asyncio

from . import tls
from .config import Paths


def configs(p: Paths, host: str, port: int, https_port: int, https: bool = True) -> list:
    import uvicorn

    from mashal.main import create_app

    app = create_app()  # one app, one database engine, served on both ports
    common = {"host": host, "proxy_headers": False, "log_level": "info"}
    out = [uvicorn.Config(app, port=port, **common)]
    if https and tls.enabled(p):
        out.append(
            uvicorn.Config(
                app,
                port=https_port,
                lifespan="off",  # start-up work runs once, in the HTTP server
                ssl_certfile=str(p.tls / "server.crt"),
                ssl_keyfile=str(p.tls / "server.key"),
                **common,
            )
        )
    return out


async def _serve_all(cfgs: list) -> None:
    import uvicorn

    servers = [uvicorn.Server(c) for c in cfgs]
    await asyncio.gather(*(s.serve() for s in servers))


def run(p: Paths, host: str, port: int, https_port: int, https: bool = True) -> None:
    asyncio.run(_serve_all(configs(p, host, port, https_port, https)))
