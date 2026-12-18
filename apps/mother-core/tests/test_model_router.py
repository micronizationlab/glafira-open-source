from __future__ import annotations

import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from glafira_core.app import create_app
from glafira_core.config import Settings, load_settings
from glafira_core.model_router import (
    DisabledModelRouter,
    MAX_RESPONSE_BYTES,
    ModelAdapterFailure,
    ModelErrorCode,
    LlamaCppRouter,
    OllamaRouter,
    OLLAMA_APPROVED_PROFILES,
    validate_ollama_url,
    ModelInvalidResponse,
    ModelMessage,
    ModelPolicyDenied,
    ModelRequest,
    ModelRequestTooLarge,
    ModelResult,
    ModelRouter,
    ModelRouterError,
    ModelTimeout,
    ModelUnavailable,
)


class ModelRouterContractTests(unittest.TestCase):
    def test_app_defaults_to_disabled_router_and_accepts_injected_router(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            self.assertIsInstance(app.state.model_router, DisabledModelRouter)

            class FakeRouter:
                async def generate(self, request: ModelRequest) -> ModelResult:
                    del request
                    return ModelResult(content="ok", profile="test", model_id="fake")

            fake = FakeRouter()
            injected = create_app(settings=settings, model_router=fake)
            self.assertIs(injected.state.model_router, fake)

    def test_disabled_router_is_the_stage_one_default_and_fails_closed(self) -> None:
        router = DisabledModelRouter()
        request = ModelRequest(
            purpose="assistant_reply",
            messages=(ModelMessage(role="user", content="Hello"),),
        )
        with self.assertRaises(ModelUnavailable) as raised:
            asyncio.run(router.generate(request))
        self.assertEqual(raised.exception.code, ModelErrorCode.UNAVAILABLE.value)
        self.assertFalse(raised.exception.retryable)
        self.assertIn("without an LLM", str(raised.exception))

    def test_request_rejects_invalid_or_unbounded_input(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one message"):
            ModelRequest(purpose="chat", messages=())
        with self.assertRaisesRegex(ValueError, "max_output_tokens"):
            ModelRequest(
                purpose="chat",
                messages=(ModelMessage(role="user", content="Hello"),),
                max_output_tokens=0,
            )
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            ModelMessage(role="user", content=" ")
        with self.assertRaisesRegex(ValueError, "role"):
            ModelMessage(role=[], content="Hello")  # type: ignore[arg-type]

    def test_request_rejects_oversized_message_without_encoding_unbounded_text(self) -> None:
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            ModelMessage(role="user", content="x" * (64 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            ModelMessage(role="user", content="я" * (64 * 1024))
        with self.assertRaisesRegex(ValueError, "valid UTF-8"):
            ModelMessage(role="user", content="\ud800")
        with self.assertRaisesRegex(ValueError, "invalid message list"):
            ModelRequest(
                purpose="chat",
                messages=tuple(
                    ModelMessage(role="user", content="x") for _ in range(129)
                ),
            )

    def test_router_protocol_is_runtime_checkable(self) -> None:
        self.assertIsInstance(DisabledModelRouter(), ModelRouter)

    def test_model_result_validates_normalized_usage_metadata(self) -> None:
        result = ModelResult(
            content="Hello",
            profile="general",
            model_id="test/fake",
            input_tokens=3,
            output_tokens=1,
            latency_ms=5,
        )
        self.assertEqual(result.content, "Hello")
        self.assertEqual(result.model_id, "test/fake")
        for field_name in ("input_tokens", "output_tokens", "latency_ms"):
            with self.subTest(field=field_name, value=-1):
                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    ModelResult(
                        content="Hello",
                        profile="general",
                        model_id="test/fake",
                        **{field_name: -1},
                    )
            with self.subTest(field=field_name, value=True):
                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    ModelResult(
                        content="Hello",
                        profile="general",
                        model_id="test/fake",
                        **{field_name: True},
                    )

    def test_model_result_enforces_utf8_byte_limit(self) -> None:
        accepted = ModelResult(
            content="x" * MAX_RESPONSE_BYTES,
            profile="general",
            model_id="fake",
        )
        self.assertEqual(len(accepted.content), MAX_RESPONSE_BYTES)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            ModelResult(
                content="я" * (MAX_RESPONSE_BYTES // 2 + 1),
                profile="general",
                model_id="fake",
            )
        with self.assertRaisesRegex(ValueError, "valid UTF-8"):
            ModelResult(
                content="\ud800",
                profile="general",
                model_id="fake",
            )

    def test_model_result_rejects_empty_or_oversized_identity_fields(self) -> None:
        with self.assertRaisesRegex(ValueError, "content"):
            ModelResult(content=" ", profile="general", model_id="fake")
        with self.assertRaisesRegex(ValueError, "profile"):
            ModelResult(content="ok", profile="", model_id="fake")
        with self.assertRaisesRegex(ValueError, "model_id"):
            ModelResult(content="ok", profile="general", model_id="")

    def test_normalized_errors_expose_stable_code_and_retryability(self) -> None:
        timeout = ModelTimeout()
        denied = ModelPolicyDenied()
        retryable_failure = ModelAdapterFailure(retryable=True)
        self.assertEqual(timeout.code, ModelErrorCode.TIMEOUT.value)
        self.assertTrue(timeout.retryable)
        self.assertEqual(denied.code, ModelErrorCode.POLICY_DENIED.value)
        self.assertFalse(denied.retryable)
        self.assertEqual(retryable_failure.code, ModelErrorCode.ADAPTER_FAILURE.value)
        self.assertTrue(retryable_failure.retryable)
        self.assertIsInstance(timeout, ModelRouterError)

    def test_normalized_error_rejects_unbounded_or_invalid_metadata(self) -> None:
        with self.assertRaisesRegex(ValueError, "ModelErrorCode"):
            ModelRouterError("timeout", "timed out")  # type: ignore[arg-type]
        with self.assertRaisesRegex(ValueError, "retryable"):
            ModelRouterError(ModelErrorCode.TIMEOUT, "timed out", retryable=1)  # type: ignore[arg-type]




class _FakeLlamaHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        del format, args

    def _send(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if status in (301, 302, 303, 307, 308):
            self.send_header("Location", "http://example.com/redirect")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            # Expected when a timeout test closes the client socket first.
            pass

    def do_GET(self) -> None:
        if self.path != "/health":
            self._send(404, b"{}")
            return
        self._send(self.server.health_status, b'{"status":"ok"}')

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.server.request_body = self.rfile.read(length)
        self.server.chat_started.set()
        if self.server.chat_delay:
            time.sleep(self.server.chat_delay)
        self._send(self.server.chat_status, self.server.chat_response)


class LlamaCppRouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeLlamaHandler)
        self.server.daemon_threads = True
        self.server.health_status = 200
        self.server.chat_status = 200
        self.server.chat_delay = 0.0
        self.server.request_body = None
        self.server.chat_started = threading.Event()
        self.server.chat_response = json.dumps({
            "model": "Qwen2.5-14B-Instruct",
            "choices": [{"message": {"role": "assistant", "content": "Hello from local model"}}],
            "usage": {"prompt_tokens": 4, "completion_tokens": 5},
        }).encode("utf-8")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    @staticmethod
    def request(*, message: str = "Hello", max_output_tokens: int = 17) -> ModelRequest:
        return ModelRequest(
            purpose="assistant_reply",
            messages=(ModelMessage(role="user", content=message),),
            profile="general",
            max_output_tokens=max_output_tokens,
        )

    def test_local_adapter_generates_bounded_non_streaming_completion(self) -> None:
        router = LlamaCppRouter(
            self.base_url,
            model_id="Qwen2.5-14B-Instruct",
            timeout_seconds=5,
        )
        result = asyncio.run(router.generate(self.request()))
        self.assertEqual(result.content, "Hello from local model")
        self.assertEqual(result.profile, "general")
        self.assertEqual(result.model_id, "Qwen2.5-14B-Instruct")
        self.assertEqual(result.input_tokens, 4)
        self.assertEqual(result.output_tokens, 5)
        sent = json.loads(self.server.request_body)
        self.assertEqual(sent["model"], "Qwen2.5-14B-Instruct")
        self.assertEqual(sent["max_tokens"], 17)
        self.assertFalse(sent["stream"])
        self.assertEqual(sent["messages"], [{"role": "user", "content": "Hello"}])

    def test_health_check_does_not_generate_or_follow_redirects(self) -> None:
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        health = router.health_check()
        self.assertEqual(health.state, "ready")
        self.assertIsNone(self.server.request_body)
        self.assertFalse(self.server.chat_started.is_set())

        self.server.health_status = 503
        health = router.health_check()
        self.assertEqual(health.state, "not_ready")
        self.assertIsNone(self.server.request_body)
        self.assertFalse(self.server.chat_started.is_set())

        self.server.health_status = 302
        health = router.health_check()
        self.assertEqual(health.state, "error")
        self.assertIsNone(self.server.request_body)
        self.assertFalse(self.server.chat_started.is_set())


    def test_health_check_uses_a_short_bounded_timeout(self) -> None:
        router = LlamaCppRouter(self.base_url, timeout_seconds=600)
        observed: dict[str, int | None] = {}

        def capture_open(
            url: str,
            *,
            method: str,
            body: bytes | None,
            max_bytes: int,
            timeout_seconds: int | None = None,
        ) -> tuple[int, bytes]:
            observed["timeout_seconds"] = timeout_seconds
            self.assertEqual(method, "GET")
            self.assertIsNone(body)
            return 200, b"{}"

        router._open = capture_open  # type: ignore[method-assign]
        self.assertEqual(router.health_check().state, "ready")
        self.assertEqual(observed["timeout_seconds"], 5)

    def test_adapter_checks_runtime_health_before_generation(self) -> None:
        self.server.health_status = 503
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelUnavailable):
            asyncio.run(router.generate(self.request()))
        self.assertIsNone(self.server.request_body)

    def test_adapter_rejects_redirects_without_following_external_location(self) -> None:
        self.server.chat_status = 302
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(router.generate(self.request()))

    def test_adapter_normalizes_http_policy_and_server_errors(self) -> None:
        self.server.chat_status = 403
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(router.generate(self.request()))
        self.server.chat_status = 503
        with self.assertRaises(ModelAdapterFailure) as raised:
            asyncio.run(router.generate(self.request()))
        self.assertTrue(raised.exception.retryable)

    def test_adapter_normalizes_local_runtime_timeout(self) -> None:
        self.server.chat_delay = 1.5
        router = LlamaCppRouter(self.base_url, timeout_seconds=1)
        with self.assertRaises(ModelTimeout):
            asyncio.run(router.generate(self.request()))

    def test_adapter_rejects_malformed_and_oversized_responses(self) -> None:
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        self.server.chat_response = b"not-json"
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(router.generate(self.request()))
        self.server.chat_response = b"x" * (MAX_RESPONSE_BYTES + 1)
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(router.generate(self.request()))

    def test_adapter_rejects_invalid_usage_metadata(self) -> None:
        self.server.chat_response = json.dumps({
            "choices": [{"message": {"role": "assistant", "content": "Hello"}}],
            "usage": {"prompt_tokens": True},
        }).encode("utf-8")
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(router.generate(self.request()))

    def test_adapter_rejects_oversized_requests_before_posting(self) -> None:
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)
        request = ModelRequest(
            purpose="assistant_reply",
            messages=tuple(
                ModelMessage(role="user", content="x" * (64 * 1024))
                for _ in range(17)
            ),
        )
        with self.assertRaises(ModelRequestTooLarge):
            asyncio.run(router.generate(request))
        self.assertIsNone(self.server.request_body)

    def test_adapter_limits_concurrent_model_requests_to_one(self) -> None:
        self.server.chat_delay = 1.0
        router = LlamaCppRouter(self.base_url, timeout_seconds=5)

        async def run_two_requests():
            first = asyncio.create_task(router.generate(self.request()))
            started = await asyncio.to_thread(self.server.chat_started.wait, 2)
            if not started:
                raise AssertionError("first request did not reach the fake model server")
            second = asyncio.create_task(router.generate(self.request()))
            return await asyncio.gather(first, second, return_exceptions=True)

        results = asyncio.run(run_two_requests())
        self.assertEqual(sum(isinstance(item, ModelResult) for item in results), 1)
        busy = [
            item for item in results
            if isinstance(item, ModelAdapterFailure) and item.retryable
        ]
        self.assertEqual(len(busy), 1)

    def test_adapter_rejects_non_loopback_and_ambiguous_urls(self) -> None:
        for url in (
            "http://localhost:8080",
            "http://192.168.1.10:8080",
            "https://127.0.0.1:8080",
            "http://127.0.0.1:0",
            "http://user@127.0.0.1:8080",
            "http://127.0.0.1:8080/admin",
            "http://127.0.0.1:8080/v1?redirect=1",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    LlamaCppRouter(url)

    def test_app_enables_local_adapter_only_with_explicit_valid_settings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
                llama_cpp_url=self.base_url,
                llama_cpp_model="Qwen2.5-14B-Instruct",
                llama_cpp_timeout_seconds=45,
            )
            app = create_app(settings=settings)
            self.assertIsInstance(app.state.model_router, LlamaCppRouter)

    def test_settings_validate_explicit_local_model_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            environment = {
                "GLAFIRA_CORE_PROFILE": "local",
                "GLAFIRA_CORE_HOST": "127.0.0.1",
                "GLAFIRA_CORE_PORT": "0",
                "GLAFIRA_DATA_DIR": directory,
                "GLAFIRA_LLAMA_CPP_URL": self.base_url,
                "GLAFIRA_LLAMA_CPP_MODEL": "Qwen2.5-14B-Instruct",
                "GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS": "45",
            }
            with patch.dict(os.environ, environment, clear=True):
                settings = load_settings()
            self.assertEqual(settings.llama_cpp_url, self.base_url)
            self.assertEqual(settings.llama_cpp_model, "Qwen2.5-14B-Instruct")
            self.assertEqual(settings.llama_cpp_timeout_seconds, 45)

            environment["GLAFIRA_LLAMA_CPP_URL"] = "http://192.168.1.20:8080"
            with patch.dict(os.environ, environment, clear=True):
                with self.assertRaises(ValueError):
                    load_settings()



if __name__ == "__main__":
    unittest.main()


class _FakeOllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        del format, args

    def _send(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if status in (301, 302, 303, 307, 308):
            self.send_header("Location", "http://example.com/redirect")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self) -> None:
        self.server.paths.append(self.path)
        if self.path == "/api/tags":
            self._send(self.server.tags_status, self.server.tags_response)
        else:
            self._send(404, b"{}")

    def do_POST(self) -> None:
        self.server.paths.append(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        self.server.request_body = self.rfile.read(length)
        self.server.chat_started.set()
        if self.server.chat_delay:
            time.sleep(self.server.chat_delay)
        self._send(self.server.chat_status, self.server.chat_response)


class OllamaRouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllamaHandler)
        self.server.daemon_threads = True
        self.server.tags_status = 200
        self.server.chat_status = 200
        self.server.chat_delay = 0.0
        self.server.request_body = None
        self.server.chat_started = threading.Event()
        self.server.paths = []
        model_id, prefix = OLLAMA_APPROVED_PROFILES["general"]
        self.server.tags_response = json.dumps({
            "models": [{"name": model_id, "digest": prefix + ("0" * 52)}]
        }).encode("utf-8")
        self.server.chat_response = json.dumps({
            "model": model_id,
            "done": True,
            "message": {"role": "assistant", "content": "Hello from Ollama"},
            "prompt_eval_count": 4,
            "eval_count": 5,
        }).encode("utf-8")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    @staticmethod
    def request(profile: str = "general") -> ModelRequest:
        return ModelRequest(
            purpose="assistant_reply",
            messages=(ModelMessage(role="user", content="Hello"),),
            profile=profile,
            max_output_tokens=17,
        )

    def test_url_is_loopback_only_and_requires_explicit_port(self) -> None:
        self.assertEqual(validate_ollama_url(self.base_url + "/"), self.base_url)
        for value in (
            "http://localhost:11434",
            "http://192.168.1.5:11434",
            "https://127.0.0.1:11434",
            "http://127.0.0.1",
            "http://user:pass@127.0.0.1:11434",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_ollama_url(value)

    def test_generates_only_approved_profile_and_normalizes_usage(self) -> None:
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        result = asyncio.run(router.generate(self.request()))
        self.assertEqual(result.content, "Hello from Ollama")
        self.assertEqual(result.profile, "general")
        self.assertEqual(result.model_id, OLLAMA_APPROVED_PROFILES["general"][0])
        self.assertEqual(result.input_tokens, 4)
        self.assertEqual(result.output_tokens, 5)
        sent = json.loads(self.server.request_body)
        self.assertEqual(sent["model"], OLLAMA_APPROVED_PROFILES["general"][0])
        self.assertEqual(sent["options"]["num_predict"], 17)
        self.assertFalse(sent["stream"])
        self.assertEqual(self.server.paths, ["/api/tags", "/api/chat"])
        self.assertNotIn("/api/pull", self.server.paths)

    def test_all_three_owner_selected_qwen_profiles_route_to_their_pinned_tags(self) -> None:
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        for profile, (model_id, digest_prefix) in OLLAMA_APPROVED_PROFILES.items():
            with self.subTest(profile=profile):
                self.server.tags_response = json.dumps({
                    "models": [{"name": model_id, "digest": digest_prefix + ("0" * 52)}]
                }).encode("utf-8")
                self.server.chat_response = json.dumps({
                    "model": model_id,
                    "done": True,
                    "message": {"role": "assistant", "content": f"response for {profile}"},
                    "prompt_eval_count": 2,
                    "eval_count": 3,
                }).encode("utf-8")
                result = asyncio.run(router.generate(self.request(profile)))
                self.assertEqual(result.profile, profile)
                self.assertEqual(result.model_id, model_id)
                self.assertEqual(result.content, f"response for {profile}")
                self.assertEqual(json.loads(self.server.request_body)["model"], model_id)

    def test_rejects_unapproved_profile_and_model_digest(self) -> None:
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(router.generate(self.request("unapproved")))
        self.assertIsNone(self.server.request_body)

        self.server.tags_response = json.dumps({
            "models": [{
                "name": OLLAMA_APPROVED_PROFILES["general"][0],
                "digest": "f" * 64,
            }]
        }).encode("utf-8")
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(router.generate(self.request()))
        self.assertIsNone(self.server.request_body)

    def test_missing_approved_model_is_unavailable_and_health_is_not_ready(self) -> None:
        self.server.tags_response = b'{"models":[]}'
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        self.assertEqual(router.health_check().state, "not_ready")
        with self.assertRaises(ModelUnavailable):
            asyncio.run(router.generate(self.request()))
        self.assertIsNone(self.server.request_body)

    def test_health_check_does_not_generate_or_pull(self) -> None:
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        self.assertEqual(router.health_check().state, "ready")
        self.assertEqual(self.server.paths, ["/api/tags"])
        self.assertIsNone(self.server.request_body)

    def test_redirects_are_not_followed_and_server_failures_are_normalized(self) -> None:
        self.server.chat_status = 302
        router = OllamaRouter(self.base_url, timeout_seconds=5)
        with self.assertRaises(ModelPolicyDenied):
            asyncio.run(router.generate(self.request()))
        self.assertEqual(self.server.paths, ["/api/tags", "/api/chat"])

        self.server.chat_status = 503
        with self.assertRaises(ModelAdapterFailure) as raised:
            asyncio.run(router.generate(self.request()))
        self.assertTrue(raised.exception.retryable)

    def test_timeout_and_oversized_response_are_bounded(self) -> None:
        self.server.chat_delay = 1.5
        router = OllamaRouter(self.base_url, timeout_seconds=1)
        with self.assertRaises(ModelTimeout):
            asyncio.run(router.generate(self.request()))

        self.server.chat_delay = 0.0
        self.server.chat_response = b" " * (MAX_RESPONSE_BYTES + 1)
        with self.assertRaises(ModelInvalidResponse):
            asyncio.run(router.generate(self.request()))

    def test_concurrency_limit_rejects_additional_generation(self) -> None:
        from concurrent.futures import ThreadPoolExecutor

        self.server.chat_delay = 0.8
        router = OllamaRouter(self.base_url, timeout_seconds=5, max_concurrent=1)
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(asyncio.run, router.generate(self.request()))
            self.assertTrue(self.server.chat_started.wait(timeout=2))
            with self.assertRaises(ModelAdapterFailure):
                asyncio.run(router.generate(self.request()))
            self.assertTrue(first.result(timeout=5).content)


class OllamaConfigTests(unittest.TestCase):
    def test_environment_selects_loopback_ollama_without_external_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "GLAFIRA_DATA_DIR": directory,
            "GLAFIRA_OLLAMA_URL": "http://127.0.0.1:11434",
            "GLAFIRA_OLLAMA_TIMEOUT_SECONDS": "45",
        }, clear=True):
            settings = load_settings()
        self.assertEqual(settings.ollama_url, "http://127.0.0.1:11434")
        self.assertEqual(settings.ollama_timeout_seconds, 45)
        self.assertIsNone(settings.llama_cpp_url)

    def test_ollama_and_llama_cpp_cannot_be_implicitly_combined(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "GLAFIRA_DATA_DIR": directory,
            "GLAFIRA_OLLAMA_URL": "http://127.0.0.1:11434",
            "GLAFIRA_LLAMA_CPP_URL": "http://127.0.0.1:8080/v1",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "only one Mother Core model runtime"):
                load_settings()

    def test_app_uses_injected_ollama_settings_without_network_access(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
                ollama_url="http://127.0.0.1:11434",
            )
            app = create_app(settings=settings)
            self.assertIsInstance(app.state.model_router, OllamaRouter)
            self.assertEqual(app.state.model_router.health_check().state, "unavailable")
