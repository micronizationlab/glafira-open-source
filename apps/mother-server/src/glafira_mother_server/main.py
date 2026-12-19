"""Minimal server-authoritative Mother Core application bootstrap.

The process owns the PostgreSQL connection pool. Clients remain authenticated
API consumers; this module does not provide a local/offline authority.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

import asyncpg
import structlog
from fastapi import FastAPI, HTTPException, Request
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import SpanKind

from .model_router import OllamaRouter

SERVICE_NAME = "glafira-mother-server"


def configure_observability() -> None:
    """Configure structured JSON logging and process-local OTel providers."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    resource = Resource.create({"service.name": SERVICE_NAME})
    if isinstance(trace.get_tracer_provider(), trace.ProxyTracerProvider):
        trace.set_tracer_provider(TracerProvider(resource=resource))
    metrics.set_meter_provider(MeterProvider(resource=resource))


configure_observability()
log = structlog.get_logger(SERVICE_NAME)
tracer = trace.get_tracer(SERVICE_NAME)


def create_app(
    *,
    database_url: str | None = None,
    connect_database: bool = True,
    model_router: OllamaRouter | None = None,
) -> FastAPI:
    """Build the API app; tests may disable database connection explicitly."""
    dsn = database_url if database_url is not None else os.getenv("DATABASE_URL")
    configured_model_url = os.getenv("GLAFIRA_OLLAMA_URL")
    if model_router is None and configured_model_url:
        model_router = OllamaRouter(
            configured_model_url,
            timeout_seconds=int(os.getenv("GLAFIRA_OLLAMA_TIMEOUT_SECONDS", "120")),
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.db_pool = None
        if connect_database:
            if not dsn:
                raise RuntimeError("DATABASE_URL is required for the Mother Server")
            app.state.db_pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=10)
            log.info("database_pool_started")
        try:
            yield
        finally:
            if app.state.db_pool is not None:
                await app.state.db_pool.close()
                log.info("database_pool_stopped")

    app = FastAPI(
        title="GLAFIRA Mother Server",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.model_router = model_router

    @app.middleware("http")
    async def trace_requests(request: Request, call_next):
        with tracer.start_as_current_span(
            "http.server.request",
            kind=SpanKind.SERVER,
            attributes={"http.request.method": request.method, "url.path": request.url.path},
        ):
            return await call_next(request)

    @app.get("/health/live", tags=["health"])
    async def liveness() -> dict[str, str]:
        return {"status": "alive", "service": SERVICE_NAME}

    @app.get("/health/ready", tags=["health"])
    async def readiness(request: Request) -> dict[str, str]:
        pool = getattr(request.app.state, "db_pool", None)
        if pool is None:
            raise HTTPException(status_code=503, detail="database_not_ready")
        async with pool.acquire() as connection:
            await connection.execute("SELECT 1")
        return {"status": "ready", "service": SERVICE_NAME}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    uvicorn.run("glafira_mother_server.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    run()
