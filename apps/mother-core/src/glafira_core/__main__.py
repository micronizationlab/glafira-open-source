"""Development entry point with an ephemeral loopback port by default."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sys

import uvicorn

from .app import TASK_API_SHUTDOWN_DRAIN_SECONDS, create_app
from .config import load_settings


class CoreUvicornServer(uvicorn.Server):
    """Close task admission as soon as Uvicorn begins graceful shutdown."""

    def __init__(self, config: uvicorn.Config, app):
        self._core_app = app
        super().__init__(config)

    async def shutdown(self, sockets=None) -> None:
        self._core_app.state.shutdown_started = True
        runtime = getattr(self._core_app.state, "task_api_runtime", None)
        if runtime is not None:
            runtime.close_admission(TASK_API_SHUTDOWN_DRAIN_SECONDS)
        await super().shutdown(sockets=sockets)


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


def _bind_local_listener(settings):
    """Bind the sole Core Lite listener to the validated loopback host."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((settings.host, settings.port))
        listener.listen()
        listener.setblocking(False)
        bound_host, bound_port = listener.getsockname()
        return listener, bound_host, int(bound_port)
    except BaseException:
        listener.close()
        raise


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
        # ADR-0011: Core Lite exposes one loopback-only control listener.
        # It never creates a second non-loopback Bridge socket or TLS server.
        listener, bound_host, bound_port = _bind_local_listener(settings)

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
        # Zeroize the stdin buffers before the HTTP server accepts work.
        _clear_secret(setup_token)
        _clear_secret(bridge_secret)
        setup_token = None
        bridge_secret = None

        app.state.local_control_port = int(bound_port)
        local_server = CoreUvicornServer(uvicorn.Config(
            app,
            host=settings.host,
            port=int(bound_port),
            log_level="info",
            access_log=False,
            proxy_headers=False,
            timeout_graceful_shutdown=int(TASK_API_SHUTDOWN_DRAIN_SECONDS),
        ), app)

        print(
            json.dumps(
                {"event": "mother_core_socket_bound", "host": bound_host, "port": int(bound_port)},
                ensure_ascii=False,
            ),
            flush=True,
        )

        async def serve() -> None:
            shutdown_requested = asyncio.Event()
            app.state.shutdown_requested = shutdown_requested
            shutdown_task = asyncio.create_task(shutdown_requested.wait())
            local_task = asyncio.create_task(local_server.serve(sockets=[listener]))
            try:
                done, _ = await asyncio.wait(
                    {local_task, shutdown_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if shutdown_task in done and not local_task.done():
                    local_server.should_exit = True
                await local_task
            finally:
                local_server.should_exit = True
                await asyncio.gather(local_task, return_exceptions=True)
                if not shutdown_task.done():
                    shutdown_task.cancel()
                await asyncio.gather(shutdown_task, return_exceptions=True)

        asyncio.run(serve())
    finally:
        _clear_secret(setup_token)
        _clear_secret(bridge_secret)
        if listener is not None:
            listener.close()


if __name__ == "__main__":
    main()
