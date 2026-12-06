from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.model_router import (
    DisabledModelRouter,
    MAX_RESPONSE_BYTES,\n    ModelAdapterFailure,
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
            ModelMessage(role="user", content="\\ud800")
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
                content="\\ud800",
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
