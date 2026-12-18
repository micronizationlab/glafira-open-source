from __future__ import annotations

import hashlib
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path

from glafira_core.database import Database
from glafira_core.task_worker_runtime import (
    PermanentTaskError,
    RetryableTaskError,
    TaskCancelled,
    TaskHandlerSpec,
    TaskWorkerRuntime,
)
from glafira_core.tasks import (
    Claimed,
    EffectState,
    TaskRepository,
    TaskStatus,
)


class TaskWorkerRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother.sqlite3")
        self.database.initialize()
        self.repository = TaskRepository(self.database)
        self.runtimes: list[TaskWorkerRuntime] = []

    def tearDown(self) -> None:
        for runtime in self.runtimes:
            self.assertTrue(
                runtime.shutdown(5.0),
                "worker and lease-guard threads must drain before SQLite fixture cleanup",
            )
        self.directory.cleanup()

    def _create_task(self, task_type: str = "test.local") -> str:
        task_id = uuid.uuid4().hex
        self.repository.create(
            task_id=task_id,
            idempotency_key=f"idem-{task_id}",
            task_type=task_type,
            payload={"value": "test-only"},
        )
        return task_id

    def _runtime(self, handlers, **kwargs) -> TaskWorkerRuntime:
        runtime = TaskWorkerRuntime(
            self.repository,
            handlers=handlers,
            lease_duration_seconds=kwargs.pop("lease_duration_seconds", 5.0),
            heartbeat_interval_seconds=kwargs.pop("heartbeat_interval_seconds", 0.1),
            cancellation_grace_seconds=kwargs.pop("cancellation_grace_seconds", 0.2),
            **kwargs,
        )
        self.runtimes.append(runtime)
        return runtime

    def _wait(self, predicate, timeout: float = 6.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(0.02)
        return bool(predicate())

    def _expire_lease(self, task_id: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id=?",
                (task_id,),
            )

    def test_empty_registry_is_disabled_and_never_claims_pending_work(self) -> None:
        task_id = self._create_task()
        runtime = self._runtime({})
        runtime.start()
        time.sleep(0.15)

        self.assertEqual(runtime.diagnostics()["status"], "disabled_no_handlers")
        self.assertEqual(runtime.diagnostics()["workers_started"], 0)
        self.assertEqual(self.repository.get(task_id).status, TaskStatus.PENDING)
        self.assertTrue(runtime.shutdown(0.5))

    def test_only_allowlisted_task_types_are_claimed(self) -> None:
        unsupported_id = self._create_task("test.unsupported")
        supported_id = self._create_task("test.supported")
        completed = threading.Event()

        def handler(context):
            context.raise_if_cancelled()
            completed.set()

        runtime = self._runtime({
            "test.supported": TaskHandlerSpec("test.supported", handler)
        })
        runtime.start()

        self.assertTrue(completed.wait(3.0))
        self.assertTrue(self._wait(lambda: self.repository.get(supported_id).status is TaskStatus.COMPLETED))
        self.assertEqual(self.repository.get(unsupported_id).status, TaskStatus.PENDING)
        self.assertEqual(runtime.diagnostics()["registered_task_types"], ["test.supported"])

    def test_shutdown_drains_lease_guard_threads_after_handler_completion(self) -> None:
        task_id = self._create_task()
        completed = threading.Event()

        def handler(_context):
            completed.set()

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()
        self.assertTrue(completed.wait(3.0))
        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.COMPLETED))

        self.assertTrue(runtime.shutdown(5.0))
        self.assertEqual(runtime._guard_threads, set())

    def test_duplicate_delivery_does_not_execute_same_task_twice(self) -> None:
        task_id = self._create_task()
        count = 0
        count_lock = threading.Lock()

        def handler(context):
            nonlocal count
            with count_lock:
                count += 1
            time.sleep(0.15)

        runtime = self._runtime(
            {"test.local": TaskHandlerSpec("test.local", handler)},
            max_workers=2,
        )
        runtime.start()

        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.COMPLETED))
        self.assertEqual(count, 1)

    def test_retryable_failure_leaves_lease_for_repository_backoff_and_checkpoint_resume(self) -> None:
        task_id = self._create_task()
        attempts: list[int] = []
        first_attempt = threading.Event()
        resumed = threading.Event()

        def handler(context):
            attempts.append(context.attempt)
            if context.attempt == 1:
                context.save_checkpoint({"cursor": 7})
                first_attempt.set()
                raise RetryableTaskError()
            self.assertEqual(dict(context.checkpoint or {}), {"cursor": 7})
            resumed.set()

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()
        self.assertTrue(first_attempt.wait(3.0))
        self._expire_lease(task_id)

        self.assertTrue(resumed.wait(5.0))
        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.COMPLETED))
        self.assertEqual(attempts, [1, 2])

    def test_owner_cancellation_is_cooperative_and_acknowledged(self) -> None:
        task_id = self._create_task()
        started = threading.Event()

        def handler(context):
            started.set()
            while True:
                context.raise_if_cancelled()
                time.sleep(0.01)

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()
        self.assertTrue(started.wait(3.0))
        self.repository.request_cancellation(task_id)

        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.CANCELLED))
        self.assertTrue(runtime.shutdown(2.0))

    def test_stale_lease_cannot_complete_after_fencing_generation_changes(self) -> None:
        task_id = self._create_task()
        started = threading.Event()
        release = threading.Event()

        def handler(context):
            started.set()
            release.wait(3.0)
            context.raise_if_cancelled()

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()
        self.assertTrue(started.wait(3.0))
        replacement_hash = hashlib.sha256(b"replacement-worker-token").hexdigest()
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE tasks SET lease_generation=lease_generation+1,
                   lease_token_hash=?, worker_id='replacement-worker',
                   lease_expires_at='2099-01-01T00:00:00.000Z'
                   WHERE task_id=?""",
                (replacement_hash, task_id),
            )
        time.sleep(0.2)
        release.set()

        self.assertTrue(self._wait(lambda: runtime.diagnostics()["active_task_count"] == 0))
        self.assertEqual(self.repository.get(task_id).status, TaskStatus.RUNNING)
        self.assertEqual(runtime.diagnostics()["last_error_code"], None)

    def test_unknown_effect_is_reconciled_before_task_completion(self) -> None:
        task_id = self._create_task()
        initial = self.repository.claim(worker_id="crashed-worker", lease_duration_seconds=5.0)
        self.assertIsInstance(initial, Claimed)
        effect_id = f"effect-{task_id}"
        fingerprint = hashlib.sha256(b"test-effect-request").hexdigest()
        self.repository.prepare_effect(
            task_id=task_id,
            lease_token=initial.lease_token,
            effect_id=effect_id,
            idempotency_key=f"effect-idem-{task_id}",
            effect_type="test.local-effect",
            request_fingerprint=fingerprint,
        )
        self.repository.start_effect(
            task_id=task_id, lease_token=initial.lease_token, effect_id=effect_id
        )
        self._expire_lease(task_id)
        reconciled = threading.Event()

        def handler(context):
            effects = context.effects()
            self.assertEqual(effects[0].status, EffectState.OUTCOME_UNKNOWN)
            context.reconcile_effect(
                effect_id=effect_id,
                outcome=EffectState.COMMITTED,
                evidence="test.local.confirmed",
                provider_reference="test-provider-ref",
            )
            reconciled.set()

        runtime = self._runtime({
            "test.local": TaskHandlerSpec(
                "test.local",
                handler,
                reconcilable_effect_types=frozenset({"test.local-effect"}),
            )
        })
        runtime.start()

        self.assertTrue(reconciled.wait(4.0))
        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.COMPLETED))
        self.assertEqual(self.repository.effects(task_id)[0].status, EffectState.COMMITTED)

    def test_shutdown_does_not_claim_owner_cancellation_or_force_complete(self) -> None:
        task_id = self._create_task()
        started = threading.Event()

        def handler(context):
            started.set()
            while True:
                context.raise_if_cancelled()
                time.sleep(0.01)

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()
        self.assertTrue(started.wait(3.0))

        self.assertTrue(runtime.shutdown(2.0))
        self.assertEqual(self.repository.get(task_id).status, TaskStatus.RUNNING)

    def test_permanent_failure_uses_only_bounded_failure_code(self) -> None:
        task_id = self._create_task()

        def handler(_context):
            raise PermanentTaskError("test.invalid_payload")

        runtime = self._runtime({
            "test.local": TaskHandlerSpec("test.local", handler)
        })
        runtime.start()

        self.assertTrue(self._wait(lambda: self.repository.get(task_id).status is TaskStatus.FAILED))
        self.assertEqual(self.repository.get(task_id).failure_code, "test.invalid_payload")

    def test_external_egress_and_effect_creation_are_rejected_at_registration(self) -> None:
        with self.assertRaises(ValueError):
            TaskHandlerSpec(
                "test.network",
                lambda _context: None,
                external_egress=True,
            )
        with self.assertRaises(ValueError):
            TaskHandlerSpec(
                "test.effect",
                lambda _context: None,
                external_effects=True,
            )


if __name__ == "__main__":
    unittest.main()
