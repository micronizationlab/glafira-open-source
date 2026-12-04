"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import json
import socket

import uvicorn

from .app import create_app
from .config import load_settings


def main() -> None:
    settings = load_settings()
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((settings.host, settings.port))
    listener.listen()
    listener.setblocking(False)
    bound_port = int(listener.getsockname()[1])

    print(
        json.dumps(
            {"event": "mother_core_started", "host": settings.host, "port": bound_port},
            ensure_ascii=False,
        ),
        flush=True,
    )

    config = uvicorn.Config(
        create_app(settings=settings),
        host=settings.host,
        port=bound_port,
        log_level="info",
        access_log=False,
    )
    server = uvicorn.Server(config)
    try:
        server.run(sockets=[listener])
    finally:
        listener.close()


if __name__ == "__main__":
    main()
