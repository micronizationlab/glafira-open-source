"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import json
import os
import socket

import uvicorn

from .app import create_app
from .config import load_settings


def main() -> None:
    settings = load_settings()
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # On Windows, reserve the endpoint exclusively. No reuse is needed for
        # an ephemeral loopback listener and would weaken endpoint ownership.
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)

        listener.bind((settings.host, settings.port))
        listener.listen()
        listener.setblocking(False)
        bound_host, bound_port = listener.getsockname()

        config = uvicorn.Config(
            create_app(settings=settings),
            host=settings.host,
            port=int(bound_port),
            log_level="info",
            access_log=False,
            proxy_headers=False,
        )
        server = uvicorn.Server(config)

        # This record confirms only that the socket is bound. Database startup
        # happens later in ASGI lifespan; readiness is reported by /health/ready.
        print(
            json.dumps(
                {"event": "mother_core_socket_bound", "host": bound_host, "port": int(bound_port)},
                ensure_ascii=False,
            ),
            flush=True,
        )
        server.run(sockets=[listener])
    finally:
        listener.close()


if __name__ == "__main__":
    main()
