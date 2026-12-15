from __future__ import annotations

import asyncio
import unittest
from typing import Any

from glafira_core.request_context import RequestContextMiddleware, current_request_id


def _scope(headers: list[tuple[bytes, bytes]] | None = None) -> dict[str, Any]:
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/health/live",
        "raw_path": b"/health/live",
        "query_string": b"",
        "headers": headers or [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
    }


class RequestContextMiddlewareTests(unittest.TestCase):
    def test_generates_server_id_and_replaces_untrusted_response_header(self) -> None:
        observed: list[str | None] = []
        sent: list[dict[str, Any]] = []

        async def downstream(scope, receive, send):
            observed.append(current_request_id())
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"x-glafira-request-id", b"downstream-spoof")],
            })
            await send({"type": "http.response.body", "body": b"ok"})

        async def capture(message):
            sent.append(message)

        async def run() -> None:
            middleware = RequestContextMiddleware(downstream)
            await middleware(
                _scope([(b"x-glafira-request-id", b"client-controlled")]),
                lambda: None,
                capture,
            )

        asyncio.run(run())

        self.assertEqual(len(observed), 1)
        request_id = observed[0]
        self.assertIsNotNone(request_id)
        self.assertRegex(request_id or "", r"^[0-9a-f]{32}$")
        start = next(message for message in sent if message["type"] == "http.response.start")
        matching = [
            value for name, value in start["headers"]
            if name.lower() == b"x-glafira-request-id"
        ]
        self.assertEqual(matching, [request_id.encode("ascii")])
        self.assertIsNone(current_request_id())

    def test_concurrent_requests_have_isolated_contexts_and_unique_ids(self) -> None:
        observed: list[str] = []

        async def downstream(scope, receive, send):
            request_id = current_request_id()
            self.assertIsNotNone(request_id)
            await asyncio.sleep(0)
            self.assertEqual(current_request_id(), request_id)
            observed.append(request_id or "")
            await send({"type": "http.response.start", "status": 204, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        async def run() -> None:
            middleware = RequestContextMiddleware(downstream)
            await asyncio.gather(*[
                middleware(_scope(), lambda: None, _discard)
                for _ in range(12)
            ])

        async def _unused() -> None:
            return None

        async def discard(message):
            return None

        _discard = discard
        asyncio.run(run())

        self.assertEqual(len(observed), 12)
        self.assertEqual(len(set(observed)), 12)
        self.assertTrue(all(len(value) == 32 for value in observed))
        self.assertIsNone(current_request_id())

    def test_context_is_reset_when_downstream_raises(self) -> None:
        async def downstream(scope, receive, send):
            self.assertIsNotNone(current_request_id())
            raise RuntimeError("downstream failure")

        async def run() -> None:
            middleware = RequestContextMiddleware(downstream)
            with self.assertRaisesRegex(RuntimeError, "downstream failure"):
                await middleware(_scope(), lambda: None, _discard)

        async def discard(message):
            return None

        _discard = discard
        asyncio.run(run())
        self.assertIsNone(current_request_id())

    def test_non_http_scope_passes_through_without_request_context(self) -> None:
        observed: list[str | None] = []

        async def downstream(scope, receive, send):
            observed.append(current_request_id())

        async def run() -> None:
            middleware = RequestContextMiddleware(downstream)
            await middleware({"type": "lifespan"}, lambda: None, lambda message: None)

        asyncio.run(run())
        self.assertEqual(observed, [None])
        self.assertIsNone(current_request_id())


if __name__ == "__main__":
    unittest.main()
