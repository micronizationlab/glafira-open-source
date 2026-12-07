"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import json
import os
import socket
import sys

import uvicorn

from .app import create_app
from .config import load_settings


def main() -> None:
    settings = load_settings()
    setup_token: bytearray | None = None
    setup_token_buffer: bytearray | None = None
    if os.environ.pop("GLAFIRA_CORE_SETUP_TOKEN_STDIN", "") == "1":
        setup_token_buffer = bytearray(65)
        read_count = 0
        while read_count < len(setup_token_buffer):
            received = sys.stdin.buffer.readinto(memoryview(setup_token_buffer)[read_count:])
            if not received:
                break
            read_count += received
        if (
            read_count != 65
            or setup_token_buffer[64] != 10
            or not all(byte in b"0123456789abcdefABCDEF" for byte in setup_token_buffer[:64])
        ):
            for index in range(len(setup_token_buffer)):
                setup_token_buffer[index] = 0
            raise RuntimeError("Desktop supervisor did not provide a valid bootstrap token")
        setup_token = bytearray(64)
        setup_token[:] = memoryview(setup_token_buffer)[:64]
        for index in range(len(setup_token_buffer)):
            setup_token_buffer[index] = 0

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

        try:
            app = create_app(settings=settings, setup_token=setup_token)
        except Exception:
            if setup_token is not None:
                for index in range(len(setup_token)):
                    setup_token[index] = 0
            raise
        # SetupTokenState now owns the mutable buffer and will zeroize it
        # when setup completes or an existing owner is detected.
        setup_token = None

        config = uvicorn.Config(
            app,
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
