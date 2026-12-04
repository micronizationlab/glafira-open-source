"""FastAPI application factory for the local Mother Core."""

from __future__ import annotations

import ipaddress
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import Settings, load_settings
from .database import Database


def _is_loopback_host_header(value: str | None) -> bool:
    if not value or "," in value or "@" in value:
        return False
    try:
        parsed = urlsplit(f"//{value}")
        if parsed.path or parsed.query or parsed.fragment or not parsed.hostname:
            return False
        _ = parsed.port  # Reject malformed or out-of-range ports.
    except ValueError:
        return False

    hostname = parsed.hostname.lower()
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _is_loopback_client(value: str | None) -> bool:
    if not value:
        return False
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def create_app(
    data_dir: Path | None = None,
    *,
    settings: Settings | None = None,
) -> FastAPI:
    active_settings = settings or load_settings()
    database = Database(
        active_settings.database_path if data_dir is None else data_dir / "mother-core.sqlite3"
    )
    ready = False

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        nonlocal ready
        database.initialize()
        ready = True
        try:
            yield
        finally:
            ready = False

    app = FastAPI(
        title="GLAFIRA Mother Core",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    app.state.database = database

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        client_host = request.client.host if request.client else None
        host_header = request.headers.get("host")
        origin = request.headers.get("origin")

        if not _is_loopback_client(client_host) or not _is_loopback_host_header(host_header):
            return JSONResponse(status_code=403, content={"detail": "Local access only"})

        if origin is not None and origin not in active_settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})

        return await call_next(request)

    @app.get("/health/live")
    async def liveness():
        return {"status": "alive", "profile": "local"}

    @app.get("/health/ready")
    async def readiness():
        if not ready or not database.check_ready():
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready", "storage": "sqlite"}

    return app


app = create_app()
