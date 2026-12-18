from __future__ import annotations

import asyncio
import io
import json
import os
import unittest
from contextlib import redirect_stderr
from typing import Any
from unittest.mock import patch

from glafira_core.observability import (
    LocalMetadataSpanProcessor,
    configure_observability,
    redact_and_allowlist,
)
from glafira_core.request_context import RequestContextMiddleware


class ObservabilityRedactionTests(unittest.TestCase):
    def test_redactor_keeps_only_safe_metadata_and_redacts_secret_keys(self) -> None:
        result = redact_and_allowlist(None, "info", {
            "event": "trace.span.completed",
            "level": "info",
            "request_id": "a" * 32,
            "trace_id": "b" * 32,
            "password": "do-not-log",
            "Authorization": "Bearer do-not-log",
            "request_body": "private content",
            "user_email": "person@example.invalid",
            "custom_unknown": "drop-me",
        })
        self.assertEqual(result["event"], "trace.span.completed")
        self.assertEqual(result["request_id"], "a" * 32)
        self.assertEqual(result["password"], "[REDACTED]")
        self.assertEqual(result["Authorization"], "[REDACTED]")
        self.assertNotIn("request_body", result)
        self.assertNotIn("user_email", result)
        self.assertNotIn("custom_unknown", result)

    def test_request_span_logs_only_allowlisted_metadata_locally(self) -> None:
        sent: list[dict[str, Any]] = []
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/private/path/that-must-not-be-logged",
            "query_string": b"token=must-not-be-logged",
            "headers": [(b"authorization", b"Bearer must-not-be-logged")],
        }

        async def downstream(receive_scope, receive, send) -> None:
            await send({
                "type": "http.response.start",
                "status": 201,
                "headers": [],
            })
            await send({
                "type": "http.response.body",
                "body": b"private response body must not be logged",
            })

        async def capture(message: dict[str, Any]) -> None:
            sent.append(message)

        stderr = io.StringIO()
        with redirect_stderr(stderr), patch.dict(os.environ, {"GLAFIRA_LOCAL_DIAGNOSTICS": "1"}):
            configure_observability()
            asyncio.run(RequestContextMiddleware(downstream)(scope, None, capture))

        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0]["status"], 201)
        output = stderr.getvalue().strip().splitlines()
        self.assertEqual(len(output), 1)
        event = json.loads(output[0])
        self.assertEqual(event["event"], "trace.span.completed")
        self.assertEqual(event["http_method"], "POST")
        self.assertEqual(event["status_code"], 201)
        self.assertEqual(len(event["request_id"]), 32)
        self.assertEqual(len(event["trace_id"]), 32)
        self.assertEqual(len(event["span_id"]), 16)
        for forbidden in (
            "/private/path",
            "must-not-be-logged",
            "private response body",
            "authorization",
            "query_string",
        ):
            self.assertNotIn(forbidden, output[0])

    def test_local_diagnostics_are_disabled_by_default(self) -> None:
        sent: list[dict[str, Any]] = []

        async def downstream(scope, receive, send) -> None:
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        async def capture(message: dict[str, Any]) -> None:
            sent.append(message)

        stderr = io.StringIO()
        scope = {"type": "http", "method": "GET", "path": "/health/live"}
        with redirect_stderr(stderr), patch.dict(os.environ, {}, clear=True):
            asyncio.run(RequestContextMiddleware(downstream)(scope, None, capture))
        self.assertEqual(len(sent), 2)
        self.assertEqual(stderr.getvalue(), "")

    def test_non_http_scope_does_not_create_a_request_span(self) -> None:
        observed: list[str] = []

        async def downstream(scope, receive, send) -> None:
            del scope, receive, send
            observed.append("called")

        async def run() -> None:
            await RequestContextMiddleware(downstream)(
                {"type": "lifespan"},
                None,
                None,
            )

        asyncio.run(run())
        self.assertEqual(observed, ["called"])

    def test_span_processor_is_local_metadata_only(self) -> None:
        processor = LocalMetadataSpanProcessor()
        self.assertIsNone(processor.shutdown())
        self.assertTrue(processor.force_flush())


if __name__ == "__main__":
    unittest.main()
