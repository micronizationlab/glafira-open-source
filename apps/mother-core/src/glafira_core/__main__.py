"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import json
import os
import socket
import sys

import uvicorn

from .app import create_app
from .config import load_settings


def _read_bootstrap_secret(raw_stdin=None) -> bytearray:
    if raw_stdin is None:
        buffered_stdin = getattr(sys.stdin, "buffer", None)
        raw_stdin = getattr(buffered_stdin, "raw", None)
    if raw_stdin is None or not callable(getattr(raw_stdin, "readinto", None)):
        raise RuntimeError("Desktop supervisor raw bootstrap pipe is unavailable")

    # Read directly from FileIO/the raw pipe. BufferedReader.readinto can retain
    # another plaintext copy in its internal buffer after this bytearray is wiped.
    secret = bytearray(65)
    read_count = 0
    try:
        while read_count < len(secret):
            source_view = memoryview(secret)
            target_view = source_view[read_count:]
            try:
                received = raw_stdin.readinto(target_view)
            finally:
                target_view.release()
                source_view.release()
            if received is None or received <= 0:
                break
            if received > len(secret) - read_count:
                raise RuntimeError("Desktop supervisor bootstrap channel is invalid")
            read_count += received
        source_view = memoryview(secret)
        hex_view = source_view[:64]
        try:
            valid_hex = all(byte in b"0123456789abcdefABCDEF" for byte in hex_view)
        finally:
            hex_view.release()
            source_view.release()
        if read_count != 65 or secret[64] != 10 or not valid_hex:
            raise RuntimeError("Desktop supervisor bootstrap channel is invalid")
        # Remove the newline in place and return the same mutable allocation.
        secret.pop()
        return secret
    except Exception:
        _clear_secret(secret)
        raise RuntimeError("Desktop supervisor bootstrap channel is invalid") from None
    except BaseException:
        _clear_secret(secret)
        raise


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
        except BaseException:
            # KeyboardInterrupt/SystemExit can arrive between the two reads.
            # Preserve the original exception while clearing any earlier secret.
            _clear_secret(setup_token)
            _clear_secret(bridge_secret)
            raise

    listener: socket.socket | None = None
    try:
        # Include socket construction in the cleanup scope: even an allocation
        # or descriptor failure must not leave bootstrap credentials in memory.
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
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
            ssl_certfile=str(settings.tls_cert_file) if settings.tls_cert_file else None,
            ssl_keyfile=str(settings.tls_key_file) if settings.tls_key_file else None,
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
        if listener is not None:
            listener.close()

if __name__ == "__main__":
    main()
