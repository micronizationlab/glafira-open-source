"""Local-only structured diagnostics and OpenTelemetry request tracing.

No exporter or collector is configured. Only explicitly allowlisted metadata is
written to stderr; request bodies, paths, headers and user content are excluded.
"""
from __future__ import annotations

import os
import re
import sys
import threading
from typing import Any

import structlog
from opentelemetry import trace
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider

_SENSITIVE_KEY = re.compile(
    r"(password|passwd|token|secret|authorization|cookie|credential|private.?key|api.?key)",
    re.IGNORECASE,
)
_ALLOWED_FIELDS = frozenset({
    "event",
    "level",
    "timestamp",
    "logger",
    "request_id",
    "trace_id",
    "span_id",
    "span_name",
    "duration_ms",
    "http_method",
    "status_code",
    "span_status",
})
_CONFIG_LOCK = threading.Lock()
_CONFIGURED = False


def redact_and_allowlist(
    logger: Any,
    method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Keep safe diagnostic metadata only and redact secret-shaped keys."""
    del logger, method_name
    result: dict[str, Any] = {}
    for key, value in event_dict.items():
        if not isinstance(key, str):
            continue
        if _SENSITIVE_KEY.search(key):
            result[key] = "[REDACTED]"
        elif key in _ALLOWED_FIELDS:
            result[key] = value
    return result


class LocalMetadataSpanProcessor(SpanProcessor):
    """Write only safe span metadata; never export span data off-device."""

    def on_start(self, span: Any, parent_context: Any = None) -> None:
        del span, parent_context

    def on_end(self, span: Any) -> None:
        context = span.context
        if context is None or not context.is_valid:
            return
        attributes = span.attributes or {}
        request_id = attributes.get("glafira.request_id")
        method = attributes.get("http.request.method")
        status_code = attributes.get("http.response.status_code")
        logger = structlog.get_logger("glafira.trace")
        logger.info(
            "trace.span.completed",
            trace_id=f"{context.trace_id:032x}",
            span_id=f"{context.span_id:016x}",
            span_name=span.name[:96],
            duration_ms=max(0, (span.end_time - span.start_time) // 1_000_000),
            request_id=request_id if isinstance(request_id, str) else None,
            http_method=method if isinstance(method, str) else None,
            status_code=status_code if isinstance(status_code, int) else None,
            span_status=getattr(span.status.status_code, "name", "UNSET"),
        )

    def shutdown(self) -> None:
        return None

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        del timeout_millis
        return True


def _stderr_logger_factory(*args: Any, **kwargs: Any) -> structlog.PrintLogger:
    del args, kwargs
    return structlog.PrintLogger(file=sys.stderr)


def local_diagnostics_enabled() -> bool:
    """Local tracing is opt-in; invalid environment values fail closed."""
    value = os.getenv("GLAFIRA_LOCAL_DIAGNOSTICS", "0").strip().lower()
    return value in {"1", "true", "yes", "on"}


def configure_observability() -> None:
    """Configure local JSON logging and a metadata-only in-process tracer once."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    with _CONFIG_LOCK:
        if _CONFIGURED:
            return
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                redact_and_allowlist,
                structlog.processors.JSONRenderer(),
            ],
            logger_factory=_stderr_logger_factory,
            cache_logger_on_first_use=False,
        )
        provider = TracerProvider()
        provider.add_span_processor(LocalMetadataSpanProcessor())
        trace.set_tracer_provider(provider)
        _CONFIGURED = True


def get_tracer() -> trace.Tracer:
    configure_observability()
    return trace.get_tracer("glafira.mother-core")
