from __future__ import annotations

import asyncio
import base64
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.identity_api import RequestBodyLimitMiddleware
from glafira_core.model_router import (
    ModelAdapterFailure,
    ModelHealth,
    ModelInvalidResponse,
    ModelMessage,
    ModelPolicyDenied,
    ModelRequest,
    ModelRequestCancelled,
    ModelRequestTooLarge,
    ModelResult,
    ModelTimeout,
    ModelUnavailable,
)


class FakeModelRouter:
    def __init__(self, *, error: Exception | None = None, delay: float = 0.0) -> None:
        self.error = error
        self.delay = delay
        self.calls = 0
        self.last_request: ModelRequest | None = None
        self.started = threading.Event()
        self.health = ModelHealth("ready", "Local model runtime is ready.")

    def health_check(self) -> ModelHealth:
        return self.health

    async def generate(self, request: ModelRequest) -> ModelResult:
        self.calls += 1
        self.last_request = request
        self.started.set()
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return ModelResult(
            content="Local answer",
            profile=request.profile or "general",
            model_id="fake-local-model",
            input_tokens=3,
            output_tokens=2,
            latency_ms=7,
        )


class OwnerModelGenerationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.router = FakeModelRouter()
        self.app = create_app(settings=settings, model_router=self.router)
        self.client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        )
        self.client.__enter__()
        self.store = IdentityStore(self.app.state.database)
        self.store.setup_owner("a sufficiently long owner password")
        self.owner_token = self.store.authenticate("a sufficiently long owner password")

        # Create a real, owner-approved device session to prove that a device
        # bearer token cannot cross into the owner-only model route.
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Test Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.store.approve_device(claim["device_id"], self.owner_token)
        challenge = self.store.start_device_session_challenge(claim["device_id"])
        issued = self.store.issue_device_session(
            challenge["challenge_id"],
            base64.b64encode(
                private_key.sign(challenge["signing_message"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_token = issued["access_token"]

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    @staticmethod
    def body(**overrides):
        value = {
            "purpose": "assistant_reply",
            "messages": [{"role": "user", "content": "Hello"}],
            "profile": "general",
            "max_output_tokens": 64,
        }
        value.update(overrides)
        return value

    def post(self, body=None, token=None):
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return self.client.post(
            "/owner/v1/model/generate",
            json=self.body() if body is None else body,
            headers=headers,
        )

    def test_model_health_route_requires_owner_session_and_returns_no_store_status(self):
        self.assertEqual(self.client.get("/owner/v1/model/health").status_code, 401)
        self.assertEqual(
            self.client.get(
                "/owner/v1/model/health",
                headers={"Authorization": f"Bearer {self.device_token}"},
            ).status_code,
            401,
        )
        response = self.client.get(
            "/owner/v1/model/health",
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {
            "state": "ready",
            "message": "Local model runtime is ready.",
        })
        self.assertEqual(self.router.calls, 0)

    def test_model_health_route_distinguishes_disabled_unavailable_not_ready_and_error(self):
        for health, expected in (
            (ModelHealth("disabled", "Local model adapter is disabled."), "disabled"),
            (ModelHealth("unavailable", "Local model runtime is not reachable."), "unavailable"),
            (ModelHealth("not_ready", "Local model runtime is not ready."), "not_ready"),
            (ModelHealth("error", "Local model health check failed."), "error"),
        ):
            with self.subTest(state=expected):
                self.router.health = health
                response = self.client.get(
                    "/owner/v1/model/health",
                    headers={"Authorization": f"Bearer {self.owner_token}"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["state"], expected)
        self.assertEqual(self.router.calls, 0)

    def test_owner_session_reaches_injected_model_router_and_returns_normalized_result(self):
        response = self.post(token=self.owner_token)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {
            "content": "Local answer",
            "profile": "general",
            "model_id": "fake-local-model",
            "input_tokens": 3,
            "output_tokens": 2,
            "latency_ms": 7,
        })
        self.assertEqual(self.router.calls, 1)
        self.assertEqual(self.router.last_request.messages, (ModelMessage("user", "Hello"),))

    def test_missing_invalid_and_device_only_sessions_are_rejected(self):
        self.assertEqual(self.post().status_code, 401)
        self.assertEqual(self.post(token="invalid-owner-session").status_code, 401)
        self.assertEqual(self.post(token=self.device_token).status_code, 401)
        self.assertEqual(self.router.calls, 0)

    def test_device_only_session_is_rejected_before_middleware_reads_request_body(self):
        received = []
        sent = []

        async def downstream(scope, receive, send):
            raise AssertionError("device-only request must not reach downstream app")

        async def receive():
            received.append(True)
            return {"type": "http.request", "body": b'{"messages":[]}', "more_body": False}

        async def send(message):
            sent.append(message)

        scope = {
            "type": "http",
            "method": "POST",
            "path": "/owner/v1/model/generate",
            "headers": [(b"authorization", f"Bearer {self.device_token}".encode("ascii"))],
            "app": self.app,
        }
        asyncio.run(RequestBodyLimitMiddleware(downstream)(scope, receive, send))

        self.assertEqual(received, [])
        self.assertEqual(sent[0]["status"], 401)
        self.assertTrue(
            any(name.lower() == b"cache-control" and value == b"no-store"
                for name, value in sent[0]["headers"])
        )

    def test_owner_generation_route_remains_loopback_only(self):
        remote = TestClient(
            self.app, base_url="http://127.0.0.1", client=("192.0.2.44", 23456)
        )
        response = remote.post(
            "/owner/v1/model/generate",
            json=self.body(),
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.router.calls, 0)

    def test_invalid_extra_fields_and_oversized_messages_are_rejected_before_inference(self):
        extra = self.body()
        extra["provider_api_key"] = "must-not-echo"
        response = self.post(extra, self.owner_token)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("must-not-echo", response.text)
        self.assertEqual(self.router.calls, 0)

        oversized = self.body(messages=[{"role": "user", "content": "x" * (64 * 1024 + 1)}])
        response = self.post(oversized, self.owner_token)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.router.calls, 0)

    def test_rejects_invalid_roles_output_budgets_and_utf8_oversize_before_inference(self):
        invalid_role = self.body(messages=[{"role": "tool", "content": "not allowed"}])
        self.assertEqual(self.post(invalid_role, self.owner_token).status_code, 422)

        excessive_budget = self.body(max_output_tokens=8193)
        self.assertEqual(self.post(excessive_budget, self.owner_token).status_code, 422)

        oversized_utf8 = self.body(
            messages=[{"role": "user", "content": "é" * (32 * 1024 + 1)}]
        )
        self.assertEqual(self.post(oversized_utf8, self.owner_token).status_code, 422)
        self.assertEqual(self.router.calls, 0)

    def test_router_error_is_sanitized_and_never_exposes_provider_text(self):
        self.router.error = ModelAdapterFailure("private provider exception: secret")
        response = self.post(token=self.owner_token)
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("private provider exception", response.text)
        self.assertNotIn("secret", response.text)
        self.assertEqual(response.json()["detail"]["code"], "model_adapter_failure")

    def test_unavailable_model_returns_normalized_error_without_cloud_fallback(self):
        self.router.error = ModelUnavailable()
        response = self.post(token=self.owner_token)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "model_unavailable")
        self.assertEqual(self.router.calls, 1)

    def test_timeout_policy_invalid_response_and_cancellation_errors_are_normalized(self):
        cases = (
            (ModelTimeout(), 504, "model_timeout"),
            (ModelPolicyDenied(), 403, "model_policy_denied"),
            (ModelInvalidResponse(), 502, "model_invalid_response"),
            (ModelRequestTooLarge(), 413, "model_request_too_large"),
            (ModelRequestCancelled(), 409, "model_cancelled"),
        )
        for error, status, code in cases:
            with self.subTest(code=code):
                self.router.error = error
                response = self.post(token=self.owner_token)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json()["detail"]["code"], code)
                self.assertNotIn(str(error), response.text)

    def test_concurrent_request_is_rejected_without_unbounded_queueing(self):
        self.router.delay = 0.3
        first = {}
        worker = threading.Thread(
            target=lambda: first.setdefault("response", self.post(token=self.owner_token)),
            daemon=True,
        )
        worker.start()
        self.assertTrue(self.router.started.wait(2))
        second = self.post(token=self.owner_token)
        self.assertEqual(second.status_code, 429)
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(first["response"].status_code, 200)
        self.assertEqual(self.router.calls, 1)

    def test_deadline_keeps_slot_until_inference_really_finishes(self):
        self.router.delay = 0.3
        with patch("glafira_core.model_api.MODEL_OPERATION_DEADLINE_SECONDS", 0.05):
            first = self.post(token=self.owner_token)
            self.assertEqual(first.status_code, 504)
            second = self.post(token=self.owner_token)
            self.assertEqual(second.status_code, 429)
        time.sleep(0.4)
        third = self.post(token=self.owner_token)
        self.assertEqual(third.status_code, 200)


    def test_request_body_is_bounded_before_json_parsing_and_authentication_precedes_buffering(self):
        oversized = b"x" * (1024 * 1024 + 1)
        response = self.client.post(
            "/owner/v1/model/generate",
            content=oversized,
            headers={
                "Authorization": f"Bearer {self.owner_token}",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.router.calls, 0)

        unauthenticated = self.client.post(
            "/owner/v1/model/generate",
            content=oversized,
            headers={"Authorization": "Bearer invalid-owner-session", "Content-Type": "application/json"},
        )
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(unauthenticated.headers["cache-control"], "no-store")
        self.assertEqual(self.router.calls, 0)


if __name__ == "__main__":
    unittest.main()
