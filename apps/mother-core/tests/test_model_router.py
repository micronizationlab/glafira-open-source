from __future__ import annotations

import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from glafira_core.app import create_app
from glafira_core.config import Settings, load_settings
from glafira_core.llama_cpp_router import LlamaCppModelRouter
from glafira_core.model_router import (
    DisabledModelRouter,
    MAX_RESPONSE_BYTES,
    ModelAdapterFailure,
    ModelErrorCode,
    ModelMessage,
    ModelPolicyDenied,
    ModelRequest,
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

    def test_app_uses_loopback_router_only_when_explicitly_configured(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
                model_url="http://127.0.0.1:8080",
                model_name="qwen-local",
                model_timeout_seconds=7,
            )
            app = create_app(settings=settings)
            self.assertIsInstance(app.state.model_router, LlamaCppModelRouter)
            self.assertEqual(app.state.model_router.model_name, "qwen-local")
            self.assertEqual(app.state.model_router.timeout_seconds, 7)

    def test_app_rejects_non_loopback_model_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
                model_url="http://model.example:8080",
                model_name="qwen-local",
            )
            with self.assertRaises(ModelPolicyDenied):
                create_app(settings=settings)

    def test_model_environment_is_opt_in_and_requires_complete_settings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"GLAFIRA_DATA_DIR": directory}, clear=True):
                settings = load_settings()
            self.assertIsNone(settings.model_url)
            self.assertIsNone(settings.model_name)
            self.assertEqual(settings.model_timeout_seconds, 15)

            configured = {
                "GLAFIRA_DATA_DIR": directory,
                "GLAFIRA_MODEL_URL": "http://127.0.0.1:8080",
                "GLAFIRA_MODEL_NAME": "qwen-local",
                "GLAFIRA_MODEL_TIMEOUT_SECONDS": "9",
            }
            with patch.dict(os.environ, configured, clear=True):
                settings = load_settings()
            self.assertEqual(settings.model_url, "http://127.0.0.1:8080")
            self.assertEqual(settings.model_name, "qwen-local")
            self.assertEqual(settings.model_timeout_seconds, 9)

            with patch.dict(
                os.environ,
                {"GLAFIRA_DATA_DIR": directory, "GLAFIRA_MODEL_NAME": "qwen-local"},
                clear=True,
            ):
                with self.assertRaisesRegex(ValueError, "GLAFIRA_MODEL_URL"):
                    load_settings()

            with patch.dict(
                os.environ,
                {
                    "GLAFIRA_DATA_DIR": directory,
                    "GLAFIRA_MODEL_URL": "http://127.0.0.1:8080",
                    "GLAFIRA_MODEL_NAME": "qwen-local",
                    "GLAFIRA_MODEL_TIMEOUT_SECONDS": "31",
                },
                clear=True,
            ):
                with self.assertRaisesRegex(ValueError, "between 1 and 30"):
                    load_settings()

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


if __name__ == "__main__":
    unittest.main()
