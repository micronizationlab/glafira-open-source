from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.model_router import (
    DisabledModelRouter,
    ModelMessage,
    ModelRequest,
    ModelResult,
    ModelRouter,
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

        self.assertEqual(raised.exception.code, "model_unavailable")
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

    def test_request_rejects_oversized_message_and_message_count(self) -> None:
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            ModelMessage(role="user", content="x" * (64 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "invalid message list"):
            ModelRequest(
                purpose="chat",
                messages=tuple(
                    ModelMessage(role="user", content="x") for _ in range(129)
                ),
            )

    def test_router_protocol_is_runtime_checkable(self) -> None:
        self.assertIsInstance(DisabledModelRouter(), ModelRouter)

    def test_model_result_has_normalized_usage_metadata(self) -> None:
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
