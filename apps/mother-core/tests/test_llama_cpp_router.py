from __future__ import annotations

import asyncio
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from glafira_core.llama_cpp_router import (
    MAX_MESSAGES,
    MAX_OUTPUT_TOKENS,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    LlamaCppModelRouter,
)
from glafira_core.model_router import (
    ModelAdapterFailure,
    ModelInvalidResponse,
    ModelMessage,
    ModelPolicyDenied,
    ModelRequest,
    ModelTimeout,
    ModelUnavailable,
)


class _FakeLlamaServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        self.health_status = 200
        self.health_body: bytes | dict[str, Any] = {"status": "ok"}
        self.chat_status = 200
        self.chat_body: bytes | dict[str, Any] = {
            "choices": [{"message": {"content": "local response"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
        self.health_delay = 0.0
        self.chat_delay = 0.0
        self.health_redirect = False
        self.chat_redirect = False
        self.omit_content_length = False
        self.paths: list[tuple[str, str]] = []
        self.requests: list[dict[str, Any]] = []
        super().__init__(("127.0.0.1", 0), _FakeLlamaHandler)


class _FakeLlamaHandler(BaseHTTPRequestHandler):
    server: _FakeLlamaServer

    def do_GET(self) -> None:
        self.server.paths.append(("GET", self.path))
        if self.path != "/health":
            self._send(404, b"{}")
            return
        if self.server.health_delay:
            time.sleep(self.server.health_delay)
        if self.server.health_redirect:
            self._send(302, b"{}", location="http://example.com/")
            return
        self._send(self.server.health_status, self._body(self.server.health_body))

    def do_POST(self) -> None:
        self.server.paths.append(("POST", self.path))
        raw_length = self.headers.get("Content-Length", "0")
        try:
            request_body = self.rfile.read(int(raw_length))
            parsed = json.loads(request_body)
            if isinstance(parsed, dict):
                self.server.requests.append(parsed)
        except (ValueError, json.JSONDecodeError):
            pass
        if self.server.chat_delay:
            time.sleep(self.server.chat_delay)
        if self.server.chat_redirect:
            self._send(302, b"{}", location="http://example.com/")
            return
        self._send(self.server.chat_status, self._body(self.server.chat_body))

    def _send(self, status: int, body: bytes, *, location: str | None = None) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            if location is not None:
                self.send_header("Location", location)
            if not self.server.omit_content_length:
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    @staticmethod
    def _body(value: bytes | dict[str, Any]) -> bytes:
        if isinstance(value, bytes):
            return value
        return json.dumps(value, separators=(",", ":")).encode("utf-8")

    def log_message(self, format: str, *args: object) -> None:
        del format, args


class LlamaCppModelRouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = _FakeLlamaServer()
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)

    def router(self, *, timeout_seconds: int = 3) -> LlamaCppModelRouter:
        return LlamaCppModelRouter(
            self.base_url,
            "qwen-local",
            timeout_seconds=timeout_seconds,
        )

    @staticmethod
    def request(
        *,
        messages: tuple[ModelMessage, ...] | None = None,
        max_output_tokens: int = 1024,
    ) -> ModelRequest:
        return ModelRequest(
            purpose="assistant_reply",
            messages=messages or (ModelMessage(role="user", content="Hello"),),
            profile="coding",
            max_output_tokens=max_output_tokens,
        )

    def test_health_and_non_streaming_chat_use_bounded_request(self) -> None:
        result = asyncio.run(
            self.router().generate(self.request(max_output_tokens=8192))
        )
        self.assertEqual(result.content, "local response")
        self.assertEqual(result.profile, "coding")
        self.assertEqual(result.model_id, "qwen-local")
        self.assertEqual(result.input_tokens, 7)
        self.assertEqual(result.output_tokens, 3)
        self.assertGreaterEqual(result.latency_ms or 0, 0)
        self.assertEqual(
            self.server.paths,
            [("GET", "/health"), ("POST", "/v1/chat/completions")],
        )
        sent = self.server.requests[0]
        self.assertEqual(sent["model"], "qwen-local")
        self.assertFalse(sent["stream"])
        self.assertEqual(sent["max_tokens"], MAX_OUTPUT_TOKENS)
        self.assertEqual(sent["messages"], [{"role": "user", "content": "Hello"}])
        self.assertLessEqual(len(json.dumps(sent).encode("utf-8")), MAX_REQUEST_BYTES)

    def test_optional_usage_metadata_is_allowed(self) -> None:
        self.server.chat_body = {"choices": [{"message": {"content": "answer"}}]}
        result = asyncio.run(self.router().generate(self.request()))
        self.assertIsNone(result.input_tokens)
        self.assertIsNone(result.output_tokens)

    def test_health_must_report_ready_before_chat(self) -> None:
        self.server.health_body = {"status": "loading"}
        with self.assertRaises(ModelUnavailable):
            asyncio.run(self.router().generate(self.request()))
        self.assertEqual(self.server.paths, [("GET", "/health")])

    def test_health_http_503_is_unavailable(self) -> None:
        self.server.health_status = 503
        with self.assertRaises(ModelUnavailable):
            asyncio.run(self.router().generate(self.request()))
        self.assertEqual(self.server.paths, [("GET", "/health")])

    def test_redirects_are_denied(self) -> None:
        self.server.health_redirect = True
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(self.router().generate(self.request()))
        self.assertEqual(self.server.paths, [("GET", "/health")])

    def test_chat_redirects_are_denied(self) -> None:
        self.server.chat_redirect = True
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(self.router().generate(self.request()))
        self.assertEqual(
            self.server.paths,
            [("GET", "/health"), ("POST", "/v1/chat/completions")],
        )

    def test_http_policy_and_server_failures_are_normalized(self) -> None:
        cases = (
            (403, ModelPolicyDenied, None),
            (429, ModelAdapterFailure, True),
            (500, ModelAdapterFailure, True),
            (404, ModelAdapterFailure, False),
        )
        for status, error_type, retryable in cases:
            with self.subTest(status=status):
                self.server.paths.clear()
                self.server.chat_status = status
                with self.assertRaises(error_type) as raised:
                    asyncio.run(self.router().generate(self.request()))
                if retryable is not None:
                    self.assertEqual(raised.exception.retryable, retryable)

    def test_malformed_json_and_usage_metadata_fail_closed(self) -> None:
        self.server.chat_body = b"{not-json"
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(self.router().generate(self.request()))

        self.server.chat_body = {
            "choices": [{"message": {"content": "answer"}}],
            "usage": {"prompt_tokens": True},
        }
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(self.router().generate(self.request()))

    def test_empty_assistant_content_fails_closed(self) -> None:
        self.server.chat_body = {"choices": [{"message": {"content": " "}}]}
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(self.router().generate(self.request()))

    def test_oversized_response_is_rejected_from_headers(self) -> None:
        self.server.chat_body = b"x" * (MAX_RESPONSE_BYTES + 1)
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(self.router().generate(self.request()))

    def test_missing_content_length_fails_closed(self) -> None:
        self.server.omit_content_length = True
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(self.router().generate(self.request()))

    def test_request_message_count_and_encoded_size_are_bounded(self) -> None:
        too_many = tuple(
            ModelMessage(role="user", content="x") for _ in range(MAX_MESSAGES + 1)
        )
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(self.router().generate(self.request(messages=too_many)))
        self.assertEqual(self.server.paths, [])

        oversized = tuple(
            ModelMessage(role="user", content="x" * (64 * 1024)) for _ in range(5)
        )
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(self.router().generate(self.request(messages=oversized)))
        self.assertEqual(self.server.paths, [])

    def test_timeout_is_normalized(self) -> None:
        self.server.health_delay = 1.5
        with self.assertRaises(ModelTimeout):
            asyncio.run(self.router(timeout_seconds=1).generate(self.request()))

    def test_endpoint_rejects_non_loopback_and_ambiguous_urls(self) -> None:
        invalid_urls = (
            "http://localhost:8080",
            "http://192.0.2.10:8080",
            "https://127.0.0.1:8080",
            "http://user:pass@127.0.0.1:8080",
            "http://127.0.0.1:8080/path",
            "http://127.0.0.1:8080?query=1",
            "http://[::1]:8080",
            "http://127.0.0.1",
            "ftp://127.0.0.1:8080",
        )
        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ModelPolicyDenied):
                    LlamaCppModelRouter(url, "qwen-local")

    def test_model_identity_and_timeout_are_bounded(self) -> None:
        with self.assertRaises(ModelPolicyDenied):
            LlamaCppModelRouter(self.base_url, " ")
        with self.assertRaises(ModelPolicyDenied):
            LlamaCppModelRouter(self.base_url, "qwen", timeout_seconds=0)
        with self.assertRaises(ModelPolicyDenied):
            LlamaCppModelRouter(self.base_url, "qwen", timeout_seconds=31)


if __name__ == "__main__":
    unittest.main()
