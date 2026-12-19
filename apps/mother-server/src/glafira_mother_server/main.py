"""Server-authoritative Mother Core application bootstrap."""
from __future__ import annotations

import ipaddress
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI, HTTPException, Request
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import SpanKind

from .model_router import OllamaRouter
from .postgres_runtime import PostgresRuntime, PostgresSettings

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
    postgres_runtime: PostgresRuntime | None = None,
) -> FastAPI:
    """Build the API app; tests may inject a fake runtime or disable DB startup."""
    configured_model_url = os.getenv("GLAFIRA_OLLAMA_URL")
    if model_router is None and configured_model_url:
        model_router = OllamaRouter(
            configured_model_url,
            timeout_seconds=int(os.getenv("GLAFIRA_OLLAMA_TIMEOUT_SECONDS", "120")),
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        runtime = postgres_runtime
        app.state.db_pool = None
        app.state.postgres_runtime = None
        if connect_database:
            if runtime is None:
                dsn = database_url if database_url is not None else os.getenv("DATABASE_URL")
                settings = PostgresSettings.from_dsn(dsn) if dsn else PostgresSettings.from_env()
                runtime = PostgresRuntime(settings)
            await runtime.start()
            try:
                await runtime.apply_migrations()
                app.state.postgres_runtime = runtime
                app.state.db_pool = runtime.pool
                log.info("postgres_runtime_started", migrations_applied=True)
            except Exception:
                await runtime.close()
                raise
        try:
            yield
        finally:
            if runtime is not None and runtime.is_started:
                await runtime.close()
                log.info("postgres_runtime_stopped")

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
        runtime = getattr(request.app.state, "postgres_runtime", None)
        if runtime is None or not await runtime.health_check():
            raise HTTPException(status_code=503, detail="database_not_ready")
        return {"status": "ready", "service": SERVICE_NAME}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    host = os.getenv("GLAFIRA_SERVER_HOST", "127.0.0.1").strip()
    try:
        host_ip = ipaddress.ip_address(host)
    except ValueError as error:
        raise ValueError("GLAFIRA_SERVER_HOST must be a literal loopback IP address") from error
    if not host_ip.is_loopback:
        raise ValueError("GLAFIRA_SERVER_HOST must remain loopback until the authenticated TLS Bridge is integrated")
    try:
        port = int(os.getenv("GLAFIRA_SERVER_PORT", os.getenv("PORT", "8000")))
    except ValueError as error:
        raise ValueError("GLAFIRA_SERVER_PORT must be an integer") from error
    if not 1 <= port <= 65535:
        raise ValueError("GLAFIRA_SERVER_PORT must be between 1 and 65535")
    uvicorn.run("glafira_mother_server.main:app", host=host, port=port)


if __name__ == "__main__":
    run()
