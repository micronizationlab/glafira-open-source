"""Separate PostgreSQL-backed server process entry point.

This first runtime slice exposes liveness/readiness only. Core Lite's local
SQLite app remains a distinct development/test harness.
"""
from __future__ import annotations

import ipaddress
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .postgres_runtime import PostgresRuntime, PostgresSettings


def create_server_app(
    settings: PostgresSettings | None = None,
    *,
    database: Any | None = None,
) -> FastAPI:
    runtime = database if database is not None else PostgresRuntime(
        settings if settings is not None else PostgresSettings.from_env()
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ready = False
        await runtime.start()
        try:
            await runtime.apply_migrations()
            app.state.ready = True
            yield
        finally:
            app.state.ready = False
            await runtime.close()

    app = FastAPI(title="GLAFIRA Mother Core Server", lifespan=lifespan)
    app.state.ready = False
    app.state.database = runtime

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "live"}

    @app.get("/health/ready")
    async def ready():
        if not app.state.ready or not await runtime.health_check():
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "database": "unavailable"},
            )
        return {"status": "ready", "database": "ready"}

    return app


def main() -> None:
    import uvicorn

    settings = PostgresSettings.from_env()
    host = os.getenv("GLAFIRA_SERVER_HOST", "127.0.0.1").strip()
    try:
        host_ip = ipaddress.ip_address(host)
    except ValueError as error:
        raise ValueError("GLAFIRA_SERVER_HOST must be a literal loopback IP address") from error
    if not host_ip.is_loopback:
        raise ValueError("GLAFIRA_SERVER_HOST must remain loopback until the authenticated TLS Bridge is integrated")
    try:
        port = int(os.getenv("GLAFIRA_SERVER_PORT", "8765"))
    except ValueError as error:
        raise ValueError("GLAFIRA_SERVER_PORT must be an integer") from error
    if not 1 <= port <= 65535:
        raise ValueError("GLAFIRA_SERVER_PORT must be between 1 and 65535")
    uvicorn.run(create_server_app(settings), host=host, port=port)


if __name__ == "__main__":
    main()
