from __future__ import annotations

import asyncio
import base64
import json
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.tasks import TaskRepository
from glafira_core.task_api_runtime import TaskApiRuntime, TaskApiShuttingDown
from glafira_core import tasks_api


class OwnerTaskApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings)
        self.client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        )
        self.client.__enter__()
        self.store = IdentityStore(self.app.state.database)
        self.store.setup_owner("a sufficiently long owner password")
        self.owner_token = self.store.authenticate("a sufficiently long owner password")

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
        self.repository = TaskRepository(self.app.state.database)

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    @staticmethod
    def body(**overrides):
        value = {
            "idempotency_key": "owner-task-idem-001",
            "task_type": "chat.reply",
            "payload": {"message": "private prompt"},
        }
        value.update(overrides)
        return value

    def post(self, path="/owner/v1/task-queue", body=None, token=None, client=None):
        active_client = self.client if client is None else client
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return active_client.post(
            path,
            json=self.body() if body is None else body,
            headers=headers,
        )

    def test_owner_can_create_and_idempotently_replay_without_exposing_payload(self):
        first = self.post(token=self.owner_token)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers["cache-control"], "no-store")
        replay = self.post(token=self.owner_token)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(first.json()["task_id"], replay.json()["task_id"])
        self.assertEqual(first.json()["status"], "pending")
        self.assertNotIn("payload", first.json())
        self.assertNotIn("idempotency_key", first.json())
        self.assertNotIn("lease_token", first.json())
        self.assertNotIn("worker_id", first.json())

    def test_owner_can_read_worker_readiness_without_sensitive_diagnostics(self):
        headers = {"Authorization": f"Bearer {self.owner_token}"}
        response = self.client.get("/owner/v1/task-workers/status", headers=headers)

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        body = response.json()
        self.assertEqual(body["status"], "disabled_no_handlers")
        self.assertEqual(body["registered_task_types"], [])
        self.assertEqual(body["workers_started"], 0)
        self.assertEqual(body["active_task_count"], 0)
        self.assertNotIn("lease_token", response.text)
        self.assertNotIn("payload", response.text)
        self.assertNotIn("worker_id", response.text)

    def test_device_session_cannot_read_owner_worker_diagnostics(self):
        response = self.client.get(
            "/owner/v1/task-workers/status",
            headers={"Authorization": f"Bearer {self.device_token}"},
        )
        self.assertEqual(response.status_code, 401, response.text)

        unauthenticated = self.client.get("/owner/v1/task-workers/status")
        self.assertEqual(unauthenticated.status_code, 401, unauthenticated.text)

    def test_app_lifespan_starts_and_stops_dormant_worker_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            with TestClient(app, base_url="http://127.0.0.1"):
                runtime = app.state.task_worker_runtime
                self.assertEqual(runtime.diagnostics()["status"], "disabled_no_handlers")
                self.assertEqual(runtime.diagnostics()["workers_started"], 0)

            self.assertEqual(app.state.task_worker_shutdown["status"], "stopped")
            self.assertTrue(app.state.task_worker_shutdown["drained"])

    def test_owner_can_list_get_and_read_append_only_state_events(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        listing = self.client.get("/owner/v1/task-queue", headers={"Authorization": f"Bearer {self.owner_token}"})
        detail = self.client.get(f"/owner/v1/task-queue/{task_id}", headers={"Authorization": f"Bearer {self.owner_token}"})
        events = self.client.get(f"/owner/v1/task-queue/{task_id}/events", headers={"Authorization": f"Bearer {self.owner_token}"})
        for response in (listing, detail, events):
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertNotIn("private prompt", response.text)
            self.assertNotIn("lease_token", response.text)
        self.assertEqual(len(events.json()["items"]), 1)
        self.assertEqual(events.json()["items"][0]["to_status"], "pending")

    def test_owner_cancel_of_running_task_requests_cooperative_cancellation(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        self.assertEqual(claim.task_id, task_id)
        response = self.post(
            f"/owner/v1/task-queue/{task_id}/cancel",
            body={},
            token=self.owner_token,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "cancel_requested")
        self.assertTrue(self.repository.cancellation_requested(
            task_id=task_id, lease_token=claim.lease_token
        ))
        repeated = self.post(
            f"/owner/v1/task-queue/{task_id}/cancel",
            body={},
            token=self.owner_token,
        )
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json()["status"], "cancel_requested")
        self.assertEqual(len(self.repository.events(task_id)), 3)

    def test_task_events_are_stably_paginated_with_bounded_query_parameters(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        cancelled = self.post(
            f"/owner/v1/task-queue/{task_id}/cancel",
            body={},
            token=self.owner_token,
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)

        headers = {"Authorization": f"Bearer {self.owner_token}"}
        first = self.client.get(
            f"/owner/v1/task-queue/{task_id}/events?limit=1&offset=0",
            headers=headers,
        )
        second = self.client.get(
            f"/owner/v1/task-queue/{task_id}/events?limit=1&offset=1",
            headers=headers,
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(first.json()["items"][0]["to_status"], "pending")
        self.assertEqual(second.json()["items"][0]["to_status"], "cancelled")
        self.assertLess(
            first.json()["items"][0]["event_id"],
            second.json()["items"][0]["event_id"],
        )
        self.assertEqual(
            self.client.get(
                f"/owner/v1/task-queue/{task_id}/events?limit=101",
                headers=headers,
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.get(
                f"/owner/v1/task-queue/{task_id}/events?offset=1001",
                headers=headers,
            ).status_code,
            422,
        )

    def test_device_only_session_cannot_create_list_get_cancel_retry_or_read_events(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        self.assertEqual(self.client.get(
            "/owner/v1/task-queue", headers={"Authorization": f"Bearer {self.device_token}"}
        ).status_code, 401)
        self.assertEqual(self.client.get(
            f"/owner/v1/task-queue/{task_id}", headers={"Authorization": f"Bearer {self.device_token}"}
        ).status_code, 401)
        self.assertEqual(self.client.get(
            f"/owner/v1/task-queue/{task_id}/events", headers={"Authorization": f"Bearer {self.device_token}"}
        ).status_code, 401)
        for action in ("cancel", "retry"):
            response = self.post(
                f"/owner/v1/task-queue/{task_id}/{action}",
                body={},
                token=self.device_token,
            )
            self.assertEqual(response.status_code, 401)

    def test_owner_session_revoked_during_body_read_cannot_create_task(self):
        async def read_then_revoke(_request):
            self.assertTrue(self.store.revoke_session(self.owner_token))
            return json.dumps(self.body()).encode("utf-8")

        with patch("glafira_core.tasks_api._read_bounded_body", side_effect=read_then_revoke):
            response = self.client.post(
                "/owner/v1/task-queue",
                json=self.body(),
                headers={"Authorization": f"Bearer {self.owner_token}"},
            )

        self.assertEqual(response.status_code, 401, response.text)
        self.assertEqual(self.repository.list(limit=10), ())

    def test_slow_body_read_times_out_and_releases_admission_slot(self):
        class SlowRequest:
            headers = {}
            app = SimpleNamespace(state=self.app.state)

            async def stream(self):
                await asyncio.sleep(0.05)
                yield b"{}"

        with patch("glafira_core.tasks_api._TASK_API_BODY_TIMEOUT_SECONDS", 0.001):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(tasks_api._read_bounded_body(SlowRequest()))

        self.assertEqual(raised.exception.status_code, 408)
        runtime = self.app.state.task_api_runtime
        runtime.acquire_body()
        runtime.release_body()

    def test_body_admission_does_not_consume_database_operation_slots(self):
        runtime = self.app.state.task_api_runtime
        acquired = []
        for _ in range(4):
            runtime.acquire_body()
            acquired.append(True)
        class ImmediateRequest:
            headers = {}
            app = SimpleNamespace(state=self.app.state)

            async def stream(self):
                yield b"{}"

        try:
            result = asyncio.run(tasks_api._run_bounded(SimpleNamespace(app=self.app), lambda: "database operation"))
            self.assertEqual(result, "database operation")
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(tasks_api._read_bounded_body(ImmediateRequest()))
            self.assertEqual(raised.exception.status_code, 429)
        finally:
            for _ in acquired:
                runtime.release_body()

    def test_app_lifespan_reports_incomplete_task_api_drain(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            client = TestClient(app, base_url="http://127.0.0.1")
            client.__enter__()
            started = threading.Event()
            release = threading.Event()
            future = app.state.task_api_runtime.submit(
                lambda: (started.set(), release.wait(2))
            )
            self.assertTrue(started.wait(1))
            try:
                with patch("glafira_core.app.TASK_API_SHUTDOWN_DRAIN_SECONDS", 0.01):
                    client.__exit__(None, None, None)
                self.assertEqual(
                    app.state.task_api_shutdown["status"],
                    "shutdown_incomplete",
                )
                with self.assertRaisesRegex(
                    RuntimeError,
                    "previous task API runtime is still draining",
                ):
                    TestClient(app, base_url="http://127.0.0.1").__enter__()
            finally:
                release.set()
                future.result(timeout=1)
                app.state.task_api_runtime.shutdown(timeout=1)

    def test_each_app_instance_owns_a_distinct_task_api_runtime(self):
        with (
            tempfile.TemporaryDirectory() as first_directory,
            tempfile.TemporaryDirectory() as second_directory,
        ):
            first_app = create_app(
                settings=Settings(
                    profile="local",
                    host="127.0.0.1",
                    port=0,
                    data_dir=Path(first_directory),
                    allowed_origins=("http://tauri.localhost",),
                )
            )
            second_app = create_app(
                settings=Settings(
                    profile="local",
                    host="127.0.0.1",
                    port=0,
                    data_dir=Path(second_directory),
                    allowed_origins=("http://tauri.localhost",),
                )
            )
            first_runtime = first_app.state.task_api_runtime
            second_runtime = second_app.state.task_api_runtime
            self.assertIsNot(first_runtime, second_runtime)
            self.assertIsNot(first_runtime._executor, second_runtime._executor)
            self.assertTrue(first_runtime.shutdown(timeout=1))
            self.assertTrue(second_runtime.shutdown(timeout=1))

    def test_app_lifespan_fails_closed_on_second_start_after_clean_shutdown(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            first_client = TestClient(app, base_url="http://127.0.0.1")
            first_client.__enter__()
            first_runtime = app.state.task_api_runtime
            first_client.__exit__(None, None, None)
            self.assertTrue(first_runtime.is_closed)
            self.assertTrue(first_runtime.is_drained)

            second_client = TestClient(app, base_url="http://127.0.0.1")
            with self.assertRaisesRegex(RuntimeError, "lifespan is single-use"):
                second_client.__enter__()

    def test_shutdown_waits_for_active_body_reads_and_rejects_new_reads(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1, max_body_reads=1)
        runtime.acquire_body()
        result = {}
        shutdown = threading.Thread(
            target=lambda: result.setdefault("drained", runtime.shutdown(timeout=0.01))
        )
        shutdown.start()
        shutdown.join(timeout=1)
        self.assertFalse(shutdown.is_alive())
        self.assertFalse(result["drained"])
        with self.assertRaises(TaskApiShuttingDown):
            runtime.acquire_body()
        runtime.release_body()
        self.assertTrue(runtime.shutdown(timeout=1))

    def test_task_api_capacity_remains_retryable_429(self):
        runtime = self.app.state.task_api_runtime
        started = threading.Event()
        release = threading.Event()

        def blocked_operation():
            started.set()
            release.wait(2)

        futures = [runtime.submit(blocked_operation) for _ in range(4)]
        self.assertTrue(started.wait(1))
        try:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(
                    tasks_api._run_bounded(
                        SimpleNamespace(app=self.app), lambda: "not admitted"
                    )
                )
            self.assertEqual(raised.exception.status_code, 429)
            self.assertEqual(raised.exception.headers["Retry-After"], "1")
        finally:
            release.set()
            for future in futures:
                future.result(timeout=2)

    def test_shutdown_cancellation_of_queued_request_returns_retryable_503(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()
        running = runtime.submit(lambda: (started.set(), release.wait(2)))
        self.assertTrue(started.wait(1))
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(task_api_runtime=runtime)))

        async def exercise():
            queued_request = asyncio.create_task(
                tasks_api._run_bounded(request, lambda: "must not run")
            )
            await asyncio.sleep(0.02)
            shutdown_thread = threading.Thread(
                target=lambda: runtime.shutdown(timeout=0.01)
            )
            shutdown_thread.start()
            try:
                with self.assertRaises(HTTPException) as raised:
                    await asyncio.wait_for(queued_request, timeout=1)
                self.assertEqual(raised.exception.status_code, 503)
                self.assertEqual(raised.exception.headers.get("Retry-After"), "1")
            finally:
                release.set()
                shutdown_thread.join(timeout=1)
                running.result(timeout=1)
                runtime.shutdown(timeout=1)

        asyncio.run(exercise())

    def test_body_read_does_not_consume_database_operation_admission(self):
        class ImmediateRequest:
            headers = {}
            app = SimpleNamespace(state=self.app.state)

            async def stream(self):
                yield b"{}"

        runtime = self.app.state.task_api_runtime
        started = threading.Event()
        release = threading.Event()

        def blocked_operation():
            started.set()
            release.wait(2)

        futures = [runtime.submit(blocked_operation) for _ in range(4)]
        self.assertTrue(started.wait(1))
        try:
            self.assertEqual(asyncio.run(tasks_api._read_bounded_body(ImmediateRequest())), b"{}")
        finally:
            release.set()
            for future in futures:
                future.result(timeout=2)

    def test_revoked_owner_is_rejected_before_cancel_waits_for_writer_lock(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        self.assertTrue(self.store.revoke_session(self.owner_token))

        with self.app.state.database.connection() as blocker:
            blocker.execute("BEGIN IMMEDIATE")
            response = self.post(
                f"/owner/v1/task-queue/{task_id}/cancel",
                body={},
                token=self.owner_token,
            )

        self.assertEqual(response.status_code, 401, response.text)

    def test_task_listing_uses_metadata_projection_and_chronology_index(self):
        record = self.repository.create(
            task_id="metadata-task-001",
            idempotency_key="metadata-task-idem-001",
            task_type="chat.reply",
            payload={"private": "must not be decoded by list"},
        )
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET payload_json=? WHERE task_id=?",
                ("not-json", record.task_id),
            )
            plan = connection.execute(
                """EXPLAIN QUERY PLAN
                   SELECT task_id, task_type, status, attempt_count, failure_code,
                          created_at, updated_at
                   FROM tasks
                   ORDER BY created_at DESC, task_id DESC LIMIT 50 OFFSET 0"""
            ).fetchall()

        response = self.client.get(
            "/owner/v1/task-queue",
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(record.task_id, [item["task_id"] for item in response.json()["items"]])
        self.assertNotIn("not-json", response.text)
        self.assertIn(
            "idx_tasks_created_task",
            " ".join(row["detail"] for row in plan),
        )

    def test_device_only_session_is_rejected_before_large_body_validation(self):
        response = self.client.post(
            "/owner/v1/task-queue",
            content=b"x" * (64 * 1024 + 1),
            headers={
                "Authorization": f"Bearer {self.device_token}",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_pending_task_can_be_cancelled_and_eligible_failed_task_retried(self):
        pending = self.post(token=self.owner_token)
        task_id = pending.json()["task_id"]
        cancelled = self.post(f"/owner/v1/task-queue/{task_id}/cancel", body={}, token=self.owner_token)
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        self.assertEqual(
            self.post(f"/owner/v1/task-queue/{task_id}/cancel", body={}, token=self.owner_token).json()["status"],
            "cancelled",
        )

        failed = self.repository.create(
            task_id="failed-task-001",
            idempotency_key="failed-task-idem-001",
            task_type="chat.reply",
            payload={"message": "retry me"},
        )
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        self.assertEqual(claim.task_id, failed.task_id)
        self.repository.fail(
            task_id=claim.task_id,
            lease_token=claim.lease_token,
            failure_code="provider.timeout",
        )
        retried = self.post(
            f"/owner/v1/task-queue/{failed.task_id}/retry", body={}, token=self.owner_token
        )
        self.assertEqual(retried.status_code, 200, retried.text)
        self.assertEqual(retried.json()["status"], "pending")

    def test_running_task_can_receive_cooperative_cancel_without_exposing_worker_lease(self):
        created = self.post(token=self.owner_token)
        task_id = created.json()["task_id"]
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        self.assertEqual(claim.task_id, task_id)
        response = self.post(
            f"/owner/v1/task-queue/{task_id}/cancel", body={}, token=self.owner_token
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "cancel_requested")
        self.assertTrue(self.repository.cancellation_requested(
            task_id=task_id, lease_token=claim.lease_token
        ))
        detail = self.client.get(
            f"/owner/v1/task-queue/{task_id}", headers={"Authorization": f"Bearer {self.owner_token}"}
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["status"], "cancel_requested")
        for field in ("lease_token", "lease_token_hash", "worker_id", "payload"):
            self.assertNotIn(field, detail.json())

    def test_body_and_pagination_are_bounded(self):
        headers = {"Authorization": f"Bearer {self.owner_token}", "Content-Type": "application/json"}
        oversized = self.client.post(
            "/owner/v1/task-queue",
            content=b"x" * (64 * 1024 + 1),
            headers=headers,
        )
        self.assertEqual(oversized.status_code, 413)
        invalid = self.client.post(
            "/owner/v1/task-queue", content=b"{invalid", headers=headers
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(
            self.client.get("/owner/v1/task-queue?limit=101", headers=headers).status_code,
            422,
        )
        self.assertEqual(
            self.client.get("/owner/v1/task-queue?offset=1001", headers=headers).status_code,
            422,
        )

    def test_each_app_owns_an_independent_task_api_runtime(self):
        other_app = create_app(settings=self.app.state.settings)
        try:
            self.assertIsNot(
                self.app.state.task_api_runtime,
                other_app.state.task_api_runtime,
            )
        finally:
            other_app.state.task_api_runtime.shutdown(timeout=1)

    def test_non_loopback_client_is_rejected(self):
        remote_client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("192.0.2.10", 12345)
        )
        response = self.post(token=self.owner_token, client=remote_client)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.headers["cache-control"], "no-store")
        remote_client.close()


if __name__ == "__main__":
    unittest.main()
