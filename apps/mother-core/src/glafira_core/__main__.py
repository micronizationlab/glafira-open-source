"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import json
import os
import socket
import sys

import uvicorn

from .app import create_app
from .config import load_settings


def _read_bootstrap_secret() -> bytearray:
    buffer = bytearray(65)
    read_count = 0
    while read_count < len(buffer):
        received = sys.stdin.buffer.readinto(memoryview(buffer)[read_count:])
        if not received:
            break
        read_count += received
    if (
        read_count != 65
        or buffer[64] != 10
        or not all(byte in b"0123456789abcdefABCDEF" for byte in buffer[:64])
    ):
        for index in range(len(buffer)):
            buffer[index] = 0
        raise RuntimeError("Desktop supervisor bootstrap channel is invalid")
    secret = bytearray(64)
    secret[:] = memoryview(buffer)[:64]
    for index in range(len(buffer)):
        buffer[index] = 0
    return secret


def _clear_secret(secret: bytearray | None) -> None:
    if secret is None:
        return
    for index in range(len(secret)):
        secret[index] = 0
    secret.clear()


def main() -> None:
    settings = load_settings()
    setup_token: bytearray | None = None
    bridge_secret: bytearray | None = None
    if os.environ.pop("GLAFIRA_CORE_BOOTSTRAP_STDIN", "") == "1":
        try:
            setup_token = _read_bootstrap_secret()
            bridge_secret = _read_bootstrap_secret()
        except Exception as error:
            _clear_secret(setup_token)
            _clear_secret(bridge_secret)
            raise RuntimeError("Desktop supervisor bootstrap channel failed") from error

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
            app = create_app(
                settings=settings,
                setup_token=setup_token,
                bridge_secret=bridge_secret,
            )
        except Exception:
            _clear_secret(setup_token)
            _clear_secret(bridge_secret)
            raise
        # The app factory copies both values into mutable process-local state.
        # Zeroize the stdin buffers before the HTTP server starts accepting work.
        _clear_secret(setup_token)
        _clear_secret(bridge_secret)
        setup_token = None
        bridge_secret = None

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
        _clear_secret(setup_token)
        _clear_secret(bridge_secret)
        listener.close()

if __name__ == "__main__":
    main()
