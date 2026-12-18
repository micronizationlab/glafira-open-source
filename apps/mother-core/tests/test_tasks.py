from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
import sqlite3
import threading
from types import MappingProxyType
import time
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.tasks import (
    InvalidTaskTransition,
    MAX_TASK_ATTEMPTS,
    Claimed,
    EffectState,
    NoWork,
    TaskLeaseLost,
    TaskConflict,
    TaskNotFound,
    TaskRepository,
    TaskStatus,
    RetryPolicy,
)


class TaskRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother.sqlite3")
        self.database.initialize()
        self.repository = TaskRepository(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _create(self):
        return self.repository.create(
            task_id="task-001",
            idempotency_key="idem-001",
            task_type="chat.reply",
            payload={"message": "hello", "metadata": {"source": "android"}},
        )

    def test_create_persists_pending_task_and_initial_event(self) -> None:
        task = self._create()
        self.assertEqual(task.status, TaskStatus.PENDING)
        self.assertEqual(task.attempt_count, 0)
        self.assertEqual(self.repository.get(task.task_id), task)
        events = self.repository.events(task.task_id)
        self.assertEqual(len(events), 1)
        self.assertIsNone(events[0].from_status)
        self.assertEqual(events[0].to_status, TaskStatus.PENDING)

    def test_create_is_idempotent_for_same_key_and_same_content(self) -> None:
        first = self._create()
        second = self._create()
        self.assertEqual(first, second)
        self.assertEqual(len(self.repository.events(first.task_id)), 1)

    def test_same_idempotency_key_returns_original_task_even_with_new_candidate_id(self) -> None:
        first = self._create()
        replay = self.repository.create(
            task_id="newly-generated-id",
            idempotency_key="idem-001",
            task_type="chat.reply",
            payload={"message": "hello", "metadata": {"source": "android"}},
        )
        self.assertEqual(replay.task_id, first.task_id)
        self.assertEqual(len(self.repository.events(first.task_id)), 1)

    def test_reusing_idempotency_key_with_different_content_conflicts(self) -> None:
        self._create()
        with self.assertRaises(TaskConflict):
            self.repository.create(
                task_id="task-002",
                idempotency_key="idem-001",
                task_type="chat.reply",
                payload={"message": "different"},
            )

    def test_duplicate_task_id_with_new_idempotency_key_conflicts(self) -> None:
        self._create()
        with self.assertRaises(TaskConflict):
            self.repository.create(
                task_id="task-001",
                idempotency_key="idem-002",
                task_type="chat.reply",
                payload={"message": "hello"},
            )

    def test_payload_must_be_object_with_finite_json_values(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.create(
                task_id="task-002",
                idempotency_key="idem-002",
                task_type="chat.reply",
                payload=["not", "an", "object"],  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            self.repository.create(
                task_id="task-003",
                idempotency_key="idem-003",
                task_type="chat.reply",
                payload={"value": float("nan")},
            )

    def test_full_lifecycle_retry_and_attempt_count(self) -> None:
        task = self._create()
        first_claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first_claim, Claimed)
        self.assertEqual(first_claim.attempt, 1)

        task = self.repository.fail(
            task_id=first_claim.task_id,
            lease_token=first_claim.lease_token,
            failure_code="provider.timeout",
        )
        self.assertEqual(task.failure_code, "provider.timeout")

        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.FAILED,
            new_status=TaskStatus.PENDING,
        )
        self.assertIsNone(task.failure_code)
        # Advance the persisted retry deadline; backoff itself is covered separately.
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id=?",
                (task.task_id,),
            )

        second_claim = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second_claim, Claimed)
        self.assertEqual(second_claim.attempt, 2)

        task = self.repository.complete(
            task_id=second_claim.task_id, lease_token=second_claim.lease_token
        )
        self.assertEqual(task.status, TaskStatus.COMPLETED)
        self.assertEqual(len(self.repository.events(task.task_id)), 6)



    def test_stale_expected_status_is_rejected_without_event(self) -> None:
        task = self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(TaskConflict):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.CANCELLED,
            )
        self.assertEqual(len(self.repository.events(task.task_id)), 2)

    def test_invalid_transition_is_rejected(self) -> None:
        task = self._create()
        with self.assertRaises(InvalidTaskTransition):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.COMPLETED,
            )

    def test_completed_and_cancelled_are_terminal(self) -> None:
        task = self._create()
        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.PENDING,
            new_status=TaskStatus.CANCELLED,
        )
        with self.assertRaises(InvalidTaskTransition):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.CANCELLED,
                new_status=TaskStatus.PENDING,
            )
        self.assertEqual(task.status, TaskStatus.CANCELLED)

    def test_failure_code_is_bounded_and_only_used_for_failure(self) -> None:
        task = self._create()
        with self.assertRaises(InvalidTaskTransition):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.RUNNING,
            )
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(ValueError):
            self.repository.fail(
                task_id=claim.task_id, lease_token=claim.lease_token,
                failure_code="Contains spaces or details",
            )
        failed = self.repository.fail(
            task_id=claim.task_id, lease_token=claim.lease_token,
            failure_code="provider.timeout",
        )
        self.assertEqual(failed.status, TaskStatus.FAILED)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT lease_token_hash, lease_expires_at, worker_id FROM tasks WHERE task_id='task-001'"
            ).fetchone()
        self.assertIsNone(row["lease_token_hash"])
        self.assertIsNone(row["lease_expires_at"])
        self.assertIsNone(row["worker_id"])


    def test_claim_returns_opaque_lease_and_increments_attempt(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        self.assertIsInstance(claim, Claimed)
        assert isinstance(claim, Claimed)
        self.assertEqual(claim.task_id, "task-001")
        self.assertEqual(claim.attempt, 1)
        self.assertTrue(claim.lease_token)
        with self.database.connection() as connection:
            stored = connection.execute("SELECT lease_token_hash FROM tasks WHERE task_id='task-001'").fetchone()["lease_token_hash"]
        self.assertNotEqual(stored, claim.lease_token)
        self.assertEqual(stored, hashlib.sha256(claim.lease_token.encode("utf-8")).hexdigest())
        self.assertEqual(len(stored), 64)
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(task_id=claim.task_id, lease_token=claim.lease_token + "-wrong")
        renewed = self.repository.heartbeat(
            task_id=claim.task_id, lease_token=claim.lease_token, lease_duration_seconds=45
        )
        self.assertEqual(renewed.generation, 1)

    def test_claim_returns_no_work_for_empty_or_unexpired_queue(self) -> None:
        self.assertIsInstance(self.repository.claim(worker_id="worker-a"), NoWork)
        self._create()
        self.assertIsInstance(self.repository.claim(worker_id="worker-a"), Claimed)
        self.assertIsInstance(self.repository.claim(worker_id="worker-b"), NoWork)

    def test_claim_rejects_invalid_worker_and_lease_duration(self) -> None:
        for worker_id, duration in [("", 60), ("worker-a", 0), ("worker-a", 3601), ("worker-a", True)]:
            with self.subTest(worker_id=worker_id, duration=duration):
                with self.assertRaises(ValueError):
                    self.repository.claim(worker_id=worker_id, lease_duration_seconds=duration)

    def test_expired_lease_is_reissued_with_new_fencing_generation(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        with self.database.connection() as connection:
            connection.execute("UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'")
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        self.assertIsInstance(second, Claimed)
        assert isinstance(second, Claimed)
        self.assertNotEqual(first.lease_token, second.lease_token)
        self.assertEqual(second.attempt, 2)
        with self.database.connection() as connection:
            row = connection.execute("SELECT lease_generation, worker_id FROM tasks WHERE task_id='task-001'").fetchone()
        self.assertEqual(row["lease_generation"], 2)
        self.assertEqual(row["worker_id"], "worker-b")

    def test_v2_database_migrates_lease_columns_to_v3(self) -> None:
        path = Path(self.directory.name) / "legacy-v2.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '2')")
            connection.execute("PRAGMA user_version = 2")
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0, failure_code TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE task_state_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                from_status TEXT, to_status TEXT NOT NULL, occurred_at TEXT NOT NULL)""")
            connection.execute(
                """INSERT INTO tasks(task_id, idempotency_key, task_type, payload_json,
                   status, attempt_count, created_at, updated_at)
                   VALUES ('legacy-running', 'legacy-key', 'chat.reply', '{}',
                   'running', 1, '2026-01-01T00:00:00.000Z', '2026-01-01T00:00:00.000Z')"""
            )
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES ('legacy-running', NULL, 'pending', '2026-01-01T00:00:00.000Z')"""
            )
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES ('legacy-running', 'pending', 'running', '2026-01-01T00:00:01.000Z')"""
            )
            connection.commit()
        with closing(sqlite3.connect(path)) as verification:
            self.assertEqual(verification.execute("PRAGMA user_version").fetchone()[0], 2)
        migrated = Database(path)
        migrated.initialize()
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(tasks)")}
            migrated_task = connection.execute(
                "SELECT status, lease_token_hash FROM tasks WHERE task_id='legacy-running'"
            ).fetchone()
            event_count = connection.execute(
                "SELECT COUNT(*) FROM task_state_events WHERE task_id='legacy-running'"
            ).fetchone()[0]
        self.assertTrue({"lease_generation", "lease_token_hash", "lease_expires_at", "worker_id"} <= columns)
        self.assertEqual(migrated_task["status"], "pending")
        self.assertIsNone(migrated_task["lease_token_hash"])
        self.assertEqual(event_count, 3)


    def test_heartbeat_renews_only_the_current_active_lease(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        renewed = self.repository.heartbeat(
            task_id=claim.task_id, lease_token=claim.lease_token, lease_duration_seconds=45
        )
        self.assertEqual(renewed.task_id, claim.task_id)
        self.assertEqual(renewed.generation, 1)
        self.assertGreater(renewed.lease_expires_at, claim.lease_expires_at)
        with self.database.connection() as connection:
            stored_expiry = connection.execute(
                "SELECT lease_expires_at FROM tasks WHERE task_id=?",
                (claim.task_id,),
            ).fetchone()["lease_expires_at"]
        self.assertEqual(stored_expiry, renewed.lease_expires_at)

    def test_heartbeat_rejects_wrong_expired_and_superseded_tokens(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(task_id=first.task_id, lease_token="wrong-token")
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(task_id=first.task_id, lease_token=first.lease_token)
        renewed = self.repository.heartbeat(task_id=second.task_id, lease_token=second.lease_token)
        self.assertEqual(renewed.generation, 2)

    def test_heartbeat_rejects_expired_lease_without_reclaim(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(task_id=claim.task_id, lease_token=claim.lease_token)


    def test_checkpoint_is_persisted_and_returned_after_worker_reclaim(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        saved_at = self.repository.save_checkpoint(
            task_id=first.task_id,
            lease_token=first.lease_token,
            checkpoint={"phase": "download", "offset": 128},
            revision=1,
        )
        self.assertTrue(saved_at.endswith("Z"))
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        self.assertIsInstance(second, Claimed)
        assert isinstance(second, Claimed)
        self.assertEqual(second.checkpoint, {"phase": "download", "offset": 128})

    def test_stale_worker_cannot_overwrite_checkpoint(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.save_checkpoint(
            task_id=first.task_id, lease_token=first.lease_token,
            checkpoint={"phase": "original"}, revision=1,
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        self.assertEqual(second.checkpoint, {"phase": "original"})
        self.assertEqual(second.checkpoint_revision, 1)
        with self.assertRaises(TaskLeaseLost):
            self.repository.save_checkpoint(
                task_id=first.task_id, lease_token=first.lease_token, checkpoint={"phase": "stale"}, revision=2
            )
        with self.database.connection() as connection:
            persisted = connection.execute(
                "SELECT checkpoint_json FROM tasks WHERE task_id='task-001'"
            ).fetchone()["checkpoint_json"]
        self.assertEqual(json.loads(persisted), {"phase": "original"})
        self.repository.save_checkpoint(
            task_id=second.task_id, lease_token=second.lease_token,
            checkpoint={"phase": "current"}, revision=2,
        )

    def test_checkpoint_rejects_non_object_and_non_finite_values(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(ValueError):
            self.repository.save_checkpoint(
                task_id=claim.task_id, lease_token=claim.lease_token, checkpoint=["not-object"], revision=1  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            self.repository.save_checkpoint(
                task_id=claim.task_id, lease_token=claim.lease_token, checkpoint={"bad": float("inf")}, revision=1
            )

    def test_v3_database_migrates_checkpoint_columns_to_v4(self) -> None:
        path = Path(self.directory.name) / "legacy-v3.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '3')")
            connection.execute("PRAGMA user_version = 3")
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0, failure_code TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                lease_generation INTEGER NOT NULL DEFAULT 0, lease_token_hash TEXT,
                lease_expires_at TEXT, worker_id TEXT)""")
            connection.commit()
        with closing(sqlite3.connect(path)) as verification:
            self.assertEqual(verification.execute("PRAGMA user_version").fetchone()[0], 3)
        migrated = Database(path)
        migrated.initialize()
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(tasks)")}
        self.assertTrue({"checkpoint_json", "checkpoint_updated_at"} <= columns)


    def test_retry_clears_stale_reconciliation_metadata(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-stale-evidence", idempotency_key="stale-evidence-key",
            effect_type="provider.write", request_fingerprint="d" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-stale-evidence",
        )
        self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-stale-evidence", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        self.repository.reconcile_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-stale-evidence", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.absent:old-ref",
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE task_effects SET provider_reference=? WHERE effect_id=?",
                ("stale-provider-ref", "effect-stale-evidence"),
            )
        retried = self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-stale-evidence",
        )
        self.assertEqual(retried.status, EffectState.IN_FLIGHT)
        self.assertIsNone(retried.provider_reference)
        self.assertIsNone(retried.reconciliation_evidence)

    def test_legacy_effect_without_fingerprint_cannot_start(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-legacy", idempotency_key="legacy-key",
            effect_type="provider.write", request_fingerprint="e" * 64,
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE task_effects SET request_fingerprint=NULL WHERE effect_id=?",
                ("effect-legacy",),
            )
        with self.assertRaisesRegex(TaskConflict, "no request fingerprint"):
            self.repository.start_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="effect-legacy",
            )

    def test_claimed_repr_redacts_lease_token(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        rendered = repr(claim)
        self.assertNotIn(claim.lease_token, rendered)
        self.assertIn("<redacted>", rendered)
        checkpointed = Claimed(
            task_id=claim.task_id,
            lease_token=claim.lease_token,
            lease_expires_at=claim.lease_expires_at,
            attempt=claim.attempt,
            checkpoint={"api_key": "private-checkpoint-secret"},
        )
        self.assertNotIn("private-checkpoint-secret", repr(checkpointed))
        self.assertIn("checkpoint=<redacted>", repr(checkpointed))

    def test_owner_request_is_cooperative_and_idempotent(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        requested = self.repository.request_cancellation(claim.task_id)
        replay = self.repository.request_cancellation(claim.task_id)
        self.assertEqual(requested.status, TaskStatus.CANCEL_REQUESTED)
        self.assertEqual(replay.status, TaskStatus.CANCEL_REQUESTED)
        self.assertEqual(len(self.repository.events(claim.task_id)), 3)
        self.assertTrue(self.repository.cancellation_requested(
            task_id=claim.task_id, lease_token=claim.lease_token
        ))
        self.repository.heartbeat(task_id=claim.task_id, lease_token=claim.lease_token)
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="cancelled-new-effect", idempotency_key="cancelled-new-key",
                effect_type="provider.write", request_fingerprint="e" * 64,
            )
        cancelled = self.repository.acknowledge_cancellation(
            task_id=claim.task_id, lease_token=claim.lease_token
        )
        self.assertEqual(cancelled.status, TaskStatus.CANCELLED)
        with self.assertRaises(TaskLeaseLost):
            self.repository.cancellation_requested(
                task_id=claim.task_id, lease_token=claim.lease_token
            )

    def test_cancellation_waits_for_unknown_effect_reconciliation(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-effect", idempotency_key="cancel-effect-key",
            effect_type="provider.write", request_fingerprint="f" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-effect",
        )
        self.repository.request_cancellation(claim.task_id)
        with self.assertRaisesRegex(TaskConflict, "requiring reconciliation"):
            self.repository.acknowledge_cancellation(
                task_id=claim.task_id, lease_token=claim.lease_token
            )
        self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-effect", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        self.repository.reconcile_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-effect", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-accepted:cancel-effect",
        )
        cancelled = self.repository.acknowledge_cancellation(
            task_id=claim.task_id, lease_token=claim.lease_token
        )
        self.assertEqual(cancelled.status, TaskStatus.CANCELLED)

    def test_expired_cancellation_lease_is_reclaimed_for_reconciliation(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=1)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-recovery-effect", idempotency_key="cancel-recovery-key",
            effect_type="provider.write", request_fingerprint="d" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="cancel-recovery-effect",
        )
        self.repository.request_cancellation(claim.task_id)
        future = datetime.now(timezone.utc) + timedelta(seconds=5)
        with patch("glafira_core.tasks._utc_now_datetime", return_value=future):
            replacement = self.repository.claim(
                worker_id="worker-b", lease_duration_seconds=30
            )
        assert isinstance(replacement, Claimed)
        self.assertEqual(replacement.task_id, claim.task_id)
        self.assertEqual(replacement.attempt, claim.attempt)
        self.assertTrue(self.repository.cancellation_requested(
            task_id=claim.task_id, lease_token=replacement.lease_token
        ))
        self.assertEqual(self.repository.effects(claim.task_id)[0].status, EffectState.OUTCOME_UNKNOWN)
        with self.assertRaises(TaskLeaseLost):
            self.repository.acknowledge_cancellation(
                task_id=claim.task_id, lease_token=claim.lease_token
            )
        self.repository.reconcile_effect(
            task_id=claim.task_id, lease_token=replacement.lease_token,
            effect_id="cancel-recovery-effect", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-accepted:recovered",
        )
        cancelled = self.repository.acknowledge_cancellation(
            task_id=claim.task_id, lease_token=replacement.lease_token
        )
        self.assertEqual(cancelled.status, TaskStatus.CANCELLED)

    def test_cancellation_schema_migration_is_applied(self) -> None:
        with self.database.connection() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(tasks)")
            }
        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(SCHEMA_VERSION, 24)
        self.assertIn("cancel_requested_at", columns)

    def test_running_task_can_be_cancelled_under_current_lease(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        cancelled = self.repository.cancel_running(
            task_id=claim.task_id, lease_token=claim.lease_token
        )
        self.assertEqual(cancelled.status, TaskStatus.CANCELLED)
        with self.database.connection() as connection:
            generation = connection.execute(
                "SELECT lease_generation FROM tasks WHERE task_id=?",
                (claim.task_id,),
            ).fetchone()["lease_generation"]
        self.assertEqual(generation, 2)
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(
                task_id=claim.task_id, lease_token=claim.lease_token
            )
        events = self.repository.events(claim.task_id)
        self.assertEqual(events[-2].to_status, TaskStatus.CANCEL_REQUESTED)
        self.assertEqual(events[-1].from_status, TaskStatus.CANCEL_REQUESTED)
        self.assertEqual(events[-1].to_status, TaskStatus.CANCELLED)

    def test_running_task_with_unresolved_effect_cannot_be_cancelled(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-cancel-block", idempotency_key="cancel-block-key",
            effect_type="provider.write", request_fingerprint="f" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-cancel-block",
        )
        with self.assertRaisesRegex(TaskConflict, "requiring reconciliation"):
            self.repository.cancel_running(
                task_id=claim.task_id, lease_token=claim.lease_token
            )

    def test_confirmed_non_commit_can_retry_same_idempotent_effect(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        effect = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-retry", idempotency_key="send-retry",
            effect_type="message.send", request_fingerprint="b" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token, effect_id=effect.effect_id
        )
        self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id=effect.effect_id, outcome=EffectState.OUTCOME_UNKNOWN,
        )
        resolved = self.repository.reconcile_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id=effect.effect_id, outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-accepted:ref-77",
        )
        self.assertEqual(resolved.status, EffectState.NOT_COMMITTED)
        with self.assertRaises(TaskConflict):
            self.repository.complete(task_id=claim.task_id, lease_token=claim.lease_token)
        replay = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id=effect.effect_id, idempotency_key="send-retry",
            effect_type="message.send", request_fingerprint="b" * 64,
        )
        self.assertEqual(replay.status, EffectState.NOT_COMMITTED)
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token, effect_id=effect.effect_id
        )
        committed = self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id=effect.effect_id, outcome=EffectState.COMMITTED,
            provider_reference="provider-message-88",
        )
        self.assertEqual(committed.status, EffectState.COMMITTED)
        self.repository.complete(task_id=claim.task_id, lease_token=claim.lease_token)


    def test_effect_journal_records_commit_and_prevents_duplicate_prepare(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        effect = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-1", idempotency_key="provider-charge-1",
            effect_type="provider.charge",
            request_fingerprint="a" * 64,
        )
        self.assertEqual(effect.status, EffectState.PREPARED)
        replay = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-1", idempotency_key="provider-charge-1",
            effect_type="provider.charge",
            request_fingerprint="a" * 64,
        )
        self.assertEqual(replay.effect_id, effect.effect_id)
        self.repository.start_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-1")
        committed = self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-1", outcome=EffectState.COMMITTED,
            provider_reference="provider-ref-123",
        )
        self.assertEqual(committed.status, EffectState.COMMITTED)
        self.assertEqual(committed.provider_reference, "provider-ref-123")

    def test_unknown_effect_outcome_requires_reconciliation_before_retry(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-unknown", idempotency_key="send-1", effect_type="message.send",
            request_fingerprint="a" * 64,
        )
        self.repository.start_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-unknown")
        unknown = self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-unknown", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        self.assertEqual(unknown.status, EffectState.OUTCOME_UNKNOWN)
        with self.assertRaises(TaskConflict):
            self.repository.start_effect(
                task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-unknown"
            )
        resolved = self.repository.reconcile_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-unknown", outcome=EffectState.COMMITTED,
            evidence="provider.lookup.confirmed:ref-77", provider_reference="provider-msg-77",
        )
        self.assertEqual(resolved.status, EffectState.COMMITTED)
        self.assertEqual(resolved.provider_reference, "provider-msg-77")
        self.assertEqual(resolved.reconciliation_evidence, "provider.lookup.confirmed:ref-77")

    def test_effect_idempotency_conflict_and_illegal_transitions_are_rejected(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-1", idempotency_key="same-key", effect_type="mail.send",
            request_fingerprint="a" * 64,
        )
        replay = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-2", idempotency_key="same-key", effect_type="mail.send",
            request_fingerprint="a" * 64,
        )
        self.assertEqual(replay.effect_id, "effect-1")
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="effect-3", idempotency_key="same-key", effect_type="mail.send",
                request_fingerprint="b" * 64,
            )
        with self.assertRaises(TaskConflict):
            self.repository.reconcile_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="effect-1", outcome=EffectState.COMPENSATED,
                evidence="provider.lookup.not-started",
            )



    def test_stale_worker_cannot_change_effect_journal(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-stale", idempotency_key="effect-key", effect_type="tool.invoke",
            request_fingerprint="a" * 64,
        )
        with self.database.connection() as connection:
            connection.execute("UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'")
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        with self.assertRaises(TaskLeaseLost):
            self.repository.start_effect(
                task_id=first.task_id, lease_token=first.lease_token, effect_id="effect-stale"
            )

    def test_v4_database_migrates_effect_journal_to_v5(self) -> None:
        path = Path(self.directory.name) / "legacy-v4.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '4')")
            connection.execute("PRAGMA user_version = 4")
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0, failure_code TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                lease_generation INTEGER NOT NULL DEFAULT 0, lease_token_hash TEXT,
                lease_expires_at TEXT, worker_id TEXT, checkpoint_json TEXT,
                checkpoint_updated_at TEXT)""")
            connection.commit()
        with closing(sqlite3.connect(path)) as verification:
            self.assertEqual(verification.execute("PRAGMA user_version").fetchone()[0], 4)
        migrated = Database(path)
        migrated.initialize()
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            table = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='task_effects'"
            ).fetchone()
        self.assertIsNotNone(table)
        with migrated.connection() as connection:
            effect_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(task_effects)")
            }
        self.assertTrue({
            "effect_id", "task_id", "idempotency_key", "effect_type", "status",
            "provider_reference", "reconciliation_evidence", "created_at", "updated_at",
            "request_fingerprint",
        } <= effect_columns)


    def test_transition_cannot_bypass_worker_lease_for_running_tasks(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(InvalidTaskTransition):
            self.repository.transition(
                task_id=claim.task_id, expected_status=TaskStatus.RUNNING,
                new_status=TaskStatus.COMPLETED,
            )
        with self.assertRaises(TaskLeaseLost):
            self.repository.complete(task_id=claim.task_id, lease_token="wrong-token")

    def test_unresolved_effect_blocks_task_completion(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-block", idempotency_key="effect-block-key",
            effect_type="external.write",
            request_fingerprint="a" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-block"
        )
        with self.assertRaises(TaskConflict):
            self.repository.complete(task_id=claim.task_id, lease_token=claim.lease_token)

    def test_expired_lease_reclaim_marks_in_flight_effect_unknown_and_lists_it(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-recovery", idempotency_key="effect-recovery-key",
            effect_type="provider.write",
            request_fingerprint="a" * 64,
        )
        self.repository.start_effect(
            task_id=first.task_id, lease_token=first.lease_token, effect_id="effect-recovery"
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        effects = self.repository.effects(second.task_id)
        self.assertEqual(len(effects), 1)
        self.assertEqual(effects[0].status, EffectState.OUTCOME_UNKNOWN)
        with self.assertRaises(TaskLeaseLost):
            self.repository.start_effect(
                task_id=first.task_id, lease_token=first.lease_token, effect_id="effect-recovery"
            )
        resolved = self.repository.reconcile_effect(
            task_id=second.task_id, lease_token=second.lease_token,
            effect_id="effect-recovery", outcome=EffectState.COMPENSATED,
            evidence="provider.lookup.absent:ref-88",
        )
        self.assertEqual(resolved.status, EffectState.COMPENSATED)

    def test_effect_id_collision_across_tasks_is_a_domain_conflict(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="globally-unique-effect", idempotency_key="key-1",
            effect_type="provider.write",
            request_fingerprint="a" * 64,
        )
        self.repository.create(
            task_id="task-002", idempotency_key="idem-002",
            task_type="chat.reply", payload={"message": "second"},
        )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=second.task_id, lease_token=second.lease_token,
                effect_id="globally-unique-effect", idempotency_key="key-2",
                effect_type="provider.write",
            request_fingerprint="a" * 64,
            )

    def test_json_payload_rejects_non_string_nested_object_keys(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.create(
                task_id="task-002", idempotency_key="idem-002",
                task_type="chat.reply", payload={1: "not-json-key"},
            )
        with self.assertRaises(ValueError):
            self.repository.create(
                task_id="task-003", idempotency_key="idem-003",
                task_type="chat.reply", payload={"nested": {2: "not-json-key"}},
            )

    def test_checkpoint_size_is_bounded(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(ValueError):
            self.repository.save_checkpoint(
                task_id=claim.task_id, lease_token=claim.lease_token,
                checkpoint={"data": "x" * (64 * 1024)}, revision=1,
            )

    def test_reconciliation_evidence_rejects_free_text(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-evidence", idempotency_key="evidence-key",
            effect_type="provider.write",
            request_fingerprint="a" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-evidence"
        )
        self.repository.record_effect_outcome(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-evidence", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        with self.assertRaises(ValueError):
            self.repository.reconcile_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="effect-evidence", outcome=EffectState.COMPENSATED,
                evidence="provider says it never happened",
            )

    def test_heartbeat_checks_expiry_after_waiting_for_sqlite_write_lock(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=1)
        assert isinstance(claim, Claimed)
        lock_connection = sqlite3.connect(self.database.path, timeout=5)
        lock_connection.execute("BEGIN IMMEDIATE")
        outcome: list[BaseException | None] = []

        def heartbeat() -> None:
            try:
                self.repository.heartbeat(
                    task_id=claim.task_id, lease_token=claim.lease_token,
                    lease_duration_seconds=30,
                )
                outcome.append(None)
            except BaseException as error:
                outcome.append(error)

        worker = threading.Thread(target=heartbeat)
        worker.start()
        time.sleep(1.2)
        lock_connection.rollback()
        lock_connection.close()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(outcome), 1)
        self.assertIsInstance(outcome[0], TaskLeaseLost)


    def test_checkpoint_rejects_lease_expired_while_waiting_for_sqlite_lock(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=1)
        assert isinstance(claim, Claimed)
        lock_connection = sqlite3.connect(self.database.path, timeout=5)
        lock_connection.execute("BEGIN IMMEDIATE")
        outcome: list[BaseException | None] = []

        def save() -> None:
            try:
                self.repository.save_checkpoint(
                    task_id=claim.task_id, lease_token=claim.lease_token,
                    checkpoint={"phase": "must-not-save"}, revision=1,
                )
                outcome.append(None)
            except BaseException as error:
                outcome.append(error)

        worker = threading.Thread(target=save)
        worker.start()
        time.sleep(1.2)
        lock_connection.rollback()
        lock_connection.close()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(outcome), 1)
        self.assertIsInstance(outcome[0], TaskLeaseLost)


    def test_v5_database_migrates_checkpoint_revision_and_effect_fingerprint_to_v6(self) -> None:
        path = Path(self.directory.name) / "legacy-v5.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '5')")
            connection.execute("PRAGMA user_version = 5")
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0, failure_code TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                lease_generation INTEGER NOT NULL DEFAULT 0, lease_token_hash TEXT,
                lease_expires_at TEXT, worker_id TEXT, checkpoint_json TEXT,
                checkpoint_updated_at TEXT)""")
            connection.execute("""CREATE TABLE task_effects (
                effect_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, idempotency_key TEXT NOT NULL,
                effect_type TEXT NOT NULL, status TEXT NOT NULL, provider_reference TEXT,
                reconciliation_evidence TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                UNIQUE(task_id, idempotency_key))""")
            connection.commit()
        with closing(sqlite3.connect(path)) as verification:
            self.assertEqual(verification.execute("PRAGMA user_version").fetchone()[0], 5)
        migrated = Database(path)
        migrated.initialize()
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            task_columns = {row["name"] for row in connection.execute("PRAGMA table_info(tasks)")}
            effect_columns = {row["name"] for row in connection.execute("PRAGMA table_info(task_effects)")}
        self.assertIn("checkpoint_revision", task_columns)
        self.assertIn("request_fingerprint", effect_columns)


    def test_v6_database_migrates_effect_journal_to_allow_confirmed_non_commit(self) -> None:
        path = Path(self.directory.name) / "legacy-v6.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute(
                "CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('schema_version', '6')"
            )
            connection.execute("PRAGMA user_version = 6")
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL, payload_json TEXT NOT NULL, status TEXT NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0, failure_code TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                lease_generation INTEGER NOT NULL DEFAULT 0, lease_token_hash TEXT,
                lease_expires_at TEXT, worker_id TEXT, checkpoint_json TEXT,
                checkpoint_updated_at TEXT, checkpoint_revision INTEGER NOT NULL DEFAULT 0)""")
            connection.execute("""CREATE TABLE task_effects (
                effect_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                idempotency_key TEXT NOT NULL, effect_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN
                    ('PREPARED', 'IN_FLIGHT', 'COMMITTED', 'OUTCOME_UNKNOWN', 'COMPENSATED')),
                provider_reference TEXT, reconciliation_evidence TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                request_fingerprint TEXT, UNIQUE(task_id, idempotency_key))""")
            connection.execute(
                """INSERT INTO tasks(task_id, idempotency_key, task_type, payload_json,
                   status, created_at, updated_at) VALUES
                   ('legacy-task', 'legacy-idem', 'mail.send', '{}', 'completed',
                    '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"""
            )
            connection.execute(
                """INSERT INTO task_effects(effect_id, task_id, idempotency_key, effect_type,
                   status, provider_reference, reconciliation_evidence, created_at, updated_at,
                   request_fingerprint) VALUES
                   ('legacy-effect', 'legacy-task', 'legacy-effect-key', 'mail.send',
                    'COMMITTED', 'provider-123', NULL, '2026-01-01T00:00:00Z',
                    '2026-01-01T00:00:00Z', ?)""",
                ("c" * 64,),
            )
            connection.commit()

        Database(path).initialize()
        with Database(path).connection() as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 24)
            effect = connection.execute(
                "SELECT * FROM task_effects WHERE effect_id='legacy-effect'"
            ).fetchone()
            self.assertEqual(effect["status"], "COMMITTED")
            self.assertEqual(effect["provider_reference"], "provider-123")
            self.assertEqual(effect["request_fingerprint"], "c" * 64)
            table_sql = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='task_effects'"
            ).fetchone()["sql"]
            self.assertIn("NOT_COMMITTED", table_sql)
            self.assertEqual(
                connection.execute("PRAGMA foreign_key_check").fetchall(), []
            )
            foreign_keys = connection.execute(
                "PRAGMA foreign_key_list(task_effects)"
            ).fetchall()
            self.assertTrue(
                any(row["table"] == "tasks" and row["from"] == "task_id"
                    and row["to"] == "task_id" for row in foreign_keys),
                "task_effects.task_id must declare a foreign key to tasks.task_id",
            )


    def test_checkpoint_revision_prevents_out_of_order_overwrite(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.save_checkpoint(task_id=claim.task_id, lease_token=claim.lease_token, checkpoint={"step": 2}, revision=2)
        with self.assertRaises(TaskConflict):
            self.repository.save_checkpoint(task_id=claim.task_id, lease_token=claim.lease_token, checkpoint={"step": 1}, revision=1)
        with self.assertRaises(TaskConflict):
            self.repository.save_checkpoint(task_id=claim.task_id, lease_token=claim.lease_token, checkpoint={"step": "different"}, revision=2)
        saved_at = self.repository.save_checkpoint(task_id=claim.task_id, lease_token=claim.lease_token, checkpoint={"step": 2}, revision=2)
        self.assertTrue(saved_at.endswith("Z"))

    def test_checkpoint_round_trips_mapping_proxy_and_unpaired_surrogate(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        checkpoint = MappingProxyType({"message": "bad-surrogate-\ud800"})
        self.repository.save_checkpoint(task_id=claim.task_id, lease_token=claim.lease_token, checkpoint=checkpoint, revision=1)
        with self.database.connection() as connection:
            raw = connection.execute("SELECT checkpoint_json FROM tasks WHERE task_id='task-001'").fetchone()["checkpoint_json"]
        self.assertIn("\\ud800", raw)
        self.assertEqual(json.loads(raw), {"message": "bad-surrogate-\ud800"})

    def test_malformed_unicode_lease_token_maps_to_task_lease_lost(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        with self.assertRaises(TaskLeaseLost):
            self.repository.heartbeat(task_id=claim.task_id, lease_token="bad-\ud800-token")

    def test_effect_replay_requires_matching_request_fingerprint(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-fingerprint", idempotency_key="fingerprint-key", effect_type="provider.write", request_fingerprint="a" * 64)
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-fingerprint", idempotency_key="fingerprint-key", effect_type="provider.write", request_fingerprint="b" * 64)

    def test_effect_outcome_requires_enum_value_not_plain_string(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-outcome-type", idempotency_key="outcome-type-key", effect_type="provider.write", request_fingerprint="c" * 64)
        self.repository.start_effect(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-outcome-type")
        with self.assertRaises(ValueError):
            self.repository.record_effect_outcome(task_id=claim.task_id, lease_token=claim.lease_token, effect_id="effect-outcome-type", outcome="COMMITTED", provider_reference="provider-ref")  # type: ignore[arg-type]

    def test_unknown_task_is_reported(self) -> None:
        with self.assertRaises(TaskNotFound):
            self.repository.get("missing")
        with self.assertRaises(TaskNotFound):
            self.repository.events("missing")

    def test_existing_v1_database_migrates_to_v21_without_losing_metadata(self) -> None:
        path = Path(self.directory.name) / "legacy-v1.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute(
                "CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('schema_version', '1')"
            )
            connection.execute("PRAGMA user_version = 1")
            connection.commit()
        with closing(sqlite3.connect(path)) as verification:
            self.assertEqual(verification.execute("PRAGMA user_version").fetchone()[0], 1)

        migrated = Database(path)
        migrated.initialize()
        self.assertEqual(SCHEMA_VERSION, 24)
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            self.assertEqual(
                connection.execute("PRAGMA user_version").fetchone()[0], 24
            )
            self.assertEqual(
                connection.execute(
                    "SELECT value FROM core_metadata WHERE key='schema_version'"
                ).fetchone()["value"],
                "24",
            )
            owner_scope_id = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_scope_id'"
            ).fetchone()["value"]
            self.assertRegex(owner_scope_id, r"^owner_[A-Za-z0-9_-]{32}$")
            self.assertIsNotNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='operation_log'"
                ).fetchone()
            )
            self.assertIsNotNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
                ).fetchone()
            )
            auth_session_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(auth_sessions)")
            }
            self.assertIn("client_id", auth_session_columns)


    def test_v7_migration_preserves_event_id_sequence_high_water_mark(self) -> None:
        path = Path(self.directory.name) / "legacy-v7.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute(
                "CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('schema_version', '7')"
            )
            connection.execute("PRAGMA user_version = 7")
            connection.execute(
                "CREATE TABLE tasks (task_id TEXT PRIMARY KEY)"
            )
            connection.execute(
                """CREATE TABLE task_state_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                    from_status TEXT,
                    to_status TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                )"""
            )
            connection.execute("INSERT INTO tasks(task_id) VALUES ('legacy-task')")
            connection.execute(
                """INSERT INTO task_state_events(
                    event_id, task_id, from_status, to_status, occurred_at
                ) VALUES (1, 'legacy-task', NULL, 'pending', '2026-01-01T00:00:00Z')"""
            )
            connection.execute(
                "UPDATE sqlite_sequence SET seq=99 WHERE name='task_state_events'"
            )
            connection.commit()

        migrated = Database(path)
        migrated.initialize()
        with migrated.connection() as connection:
            connection.execute(
                """INSERT INTO task_state_events(
                    task_id, from_status, to_status, occurred_at
                ) VALUES ('legacy-task', 'running', 'cancel_requested', '2026-01-02T00:00:00Z')"""
            )
            next_id = connection.execute(
                "SELECT MAX(event_id) FROM task_state_events"
            ).fetchone()[0]
        self.assertEqual(next_id, 100)


    def test_migration_preserves_existing_task_table_on_reinitialize(self) -> None:
        task = self._create()
        self.database.initialize()
        self.assertEqual(self.repository.get(task.task_id), task)
        self.assertEqual(len(self.repository.events(task.task_id)), 1)


    def test_failed_task_retries_use_backoff_and_stop_at_maximum_attempts(self) -> None:
        self._create()
        self.assertEqual(MAX_TASK_ATTEMPTS, 5)
        for expected_attempt in range(1, 6):
            claim = self.repository.claim(worker_id=f"worker-{expected_attempt}", lease_duration_seconds=30)
            assert isinstance(claim, Claimed)
            self.assertEqual(claim.attempt, expected_attempt)
            failed = self.repository.fail(
                task_id=claim.task_id, lease_token=claim.lease_token,
                failure_code="provider.timeout",
            )
            if expected_attempt < MAX_TASK_ATTEMPTS:
                pending = self.repository.transition(
                    task_id=failed.task_id, expected_status=TaskStatus.FAILED,
                    new_status=TaskStatus.PENDING,
                )
                with self.database.connection() as connection:
                    retry_at = connection.execute(
                        "SELECT lease_expires_at FROM tasks WHERE task_id=?",
                        (pending.task_id,),
                    ).fetchone()["lease_expires_at"]
                retry_seconds = (
                    datetime.fromisoformat(retry_at.replace("Z", "+00:00"))
                    - datetime.fromisoformat(pending.updated_at.replace("Z", "+00:00"))
                ).total_seconds()
                expected_delay = float(2 ** (expected_attempt - 1))
                self.assertAlmostEqual(retry_seconds, expected_delay, delta=0.01)
                poll_now = (
                    datetime.fromisoformat(pending.updated_at.replace("Z", "+00:00"))
                    + timedelta(milliseconds=100)
                )
                with patch("glafira_core.tasks._utc_now_datetime", return_value=poll_now):
                    no_work = self.repository.claim(worker_id="poller")
                self.assertIsInstance(no_work, NoWork)
                assert isinstance(no_work, NoWork)
                expected_remaining = expected_delay - 0.1
                self.assertGreater(no_work.retry_after, 0.0)
                self.assertAlmostEqual(no_work.retry_after, expected_remaining, delta=0.001)
                with self.database.connection() as connection:
                    connection.execute(
                        "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id=?",
                        (pending.task_id,),
                    )
            else:
                with self.assertRaises(TaskConflict):
                    self.repository.transition(
                        task_id=failed.task_id, expected_status=TaskStatus.FAILED,
                        new_status=TaskStatus.PENDING,
                    )
        final = self.repository.get("task-001")
        self.assertEqual(final.status, TaskStatus.FAILED)
        self.assertEqual(final.attempt_count, MAX_TASK_ATTEMPTS)
        self.assertEqual(final.failure_code, "provider.timeout")



    def test_expired_leases_stop_after_max_attempts_without_unresolved_effects(self) -> None:
        self._create()
        self.assertEqual(MAX_TASK_ATTEMPTS, 5)
        claim = self.repository.claim(worker_id="worker-1", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.assertEqual(claim.attempt, 1)

        for expected_attempt in range(2, MAX_TASK_ATTEMPTS + 1):
            with self.database.connection() as connection:
                connection.execute(
                    "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
                )
            reclaimed = self.repository.claim(
                worker_id=f"worker-{expected_attempt}", lease_duration_seconds=30
            )
            if expected_attempt > 2:
                self.assertIsInstance(reclaimed, NoWork)
                assert isinstance(reclaimed, NoWork)
                self.assertGreater(reclaimed.retry_after, 0.0)
                self.assertLessEqual(reclaimed.retry_after, 60.0)
                with self.database.connection() as connection:
                    deferred = connection.execute(
                        "SELECT lease_token_hash, lease_expires_at FROM tasks WHERE task_id='task-001'"
                    ).fetchone()
                self.assertIsNone(deferred["lease_token_hash"])
                self.assertGreater(deferred["lease_expires_at"], "2000-01-01T00:00:00.000Z")
                with self.database.connection() as connection:
                    connection.execute(
                        "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
                    )
                reclaimed = self.repository.claim(
                    worker_id=f"worker-{expected_attempt}", lease_duration_seconds=30
                )
            assert isinstance(reclaimed, Claimed)
            self.assertEqual(reclaimed.attempt, expected_attempt)

        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        exhausted = self.repository.claim(worker_id="worker-after-limit")
        self.assertIsInstance(exhausted, NoWork)
        final = self.repository.get("task-001")
        self.assertEqual(final.status, TaskStatus.FAILED)
        self.assertEqual(final.attempt_count, MAX_TASK_ATTEMPTS)
        self.assertEqual(final.failure_code, "worker.max_attempts_exceeded")



    def test_pending_work_is_not_starved_by_repeated_expired_lease_reclaims(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.create(
            task_id="task-002", idempotency_key="idem-002",
            task_type="chat.reply", payload={"message": "newer pending work"},
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' "
                "WHERE task_id=?",
                (first.task_id,),
            )
        reclaimed = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(reclaimed, Claimed)
        self.assertEqual(reclaimed.task_id, first.task_id)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' "
                "WHERE task_id=?",
                (reclaimed.task_id,),
            )
        next_claim = self.repository.claim(worker_id="worker-c", lease_duration_seconds=30)
        assert isinstance(next_claim, Claimed)
        self.assertEqual(next_claim.task_id, "task-002")



    def test_effect_replay_returns_original_record_with_new_effect_id(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        original = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-original", idempotency_key="stable-provider-key",
            effect_type="provider.write", request_fingerprint="d" * 64,
        )
        replay = self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-regenerated", idempotency_key="stable-provider-key",
            effect_type="provider.write", request_fingerprint="d" * 64,
        )
        self.assertEqual(replay, original)
        self.assertEqual(replay.effect_id, "effect-original")
        self.assertEqual(len(self.repository.effects(claim.task_id)), 1)

    def test_unicode_payload_replay_is_canonical_across_mapping_order(self) -> None:
        first = self.repository.create(
            task_id="task-unicode-1", idempotency_key="idem-unicode",
            task_type="chat.reply",
            payload={"message": "Привет, мир 🌍", "metadata": {"город": "Санкт-Петербург", "язык": "русский"}},
        )
        replay = self.repository.create(
            task_id="new-unicode-id", idempotency_key="idem-unicode",
            task_type="chat.reply",
            payload={"metadata": {"язык": "русский", "город": "Санкт-Петербург"}, "message": "Привет, мир 🌍"},
        )
        self.assertEqual(replay, first)
        self.assertEqual(replay.payload["message"], "Привет, мир 🌍")
        self.assertEqual(len(self.repository.events(first.task_id)), 1)

    def test_confirmed_non_commit_does_not_exempt_expired_task_from_attempt_limit(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-confirmed-no-commit", idempotency_key="confirmed-no-commit",
            effect_type="provider.write", request_fingerprint="d" * 64,
        )
        self.repository.start_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-confirmed-no-commit",
        )
        self.repository.record_effect_outcome(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-confirmed-no-commit", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        self.repository.reconcile_effect(
            task_id=second.task_id, lease_token=second.lease_token,
            effect_id="effect-confirmed-no-commit", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-committed",
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET attempt_count=5, lease_expires_at='2000-01-01T00:00:00.000Z' "
                "WHERE task_id='task-001'"
            )
        result = self.repository.claim(worker_id="worker-after-limit")
        self.assertIsInstance(result, NoWork)
        final = self.repository.get("task-001")
        self.assertEqual(final.status, TaskStatus.FAILED)
        self.assertEqual(final.failure_code, "worker.max_attempts_exceeded")



    def test_running_task_can_be_cancelled_after_confirmed_non_commit(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-cancel-confirmed-no-commit", idempotency_key="cancel-confirmed-no-commit",
            effect_type="provider.write", request_fingerprint="e" * 64,
        )
        self.repository.start_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-cancel-confirmed-no-commit",
        )
        self.repository.record_effect_outcome(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-cancel-confirmed-no-commit", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='task-001'"
            )
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        self.repository.reconcile_effect(
            task_id=second.task_id, lease_token=second.lease_token,
            effect_id="effect-cancel-confirmed-no-commit", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-committed",
        )
        cancelled = self.repository.cancel_running(
            task_id=second.task_id, lease_token=second.lease_token
        )
        self.assertEqual(cancelled.status, TaskStatus.CANCELLED)



    def test_expired_unknown_effect_backoff_is_capped_without_overflow(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-overflow", idempotency_key="overflow-key",
            effect_type="provider.write", request_fingerprint="b" * 64,
        )
        self.repository.start_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-overflow",
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET attempt_count=100, lease_expires_at='2000-01-01T00:00:00.000Z' "
                "WHERE task_id='task-001'"
            )
        result = self.repository.claim(worker_id="worker-recovery")
        self.assertIsInstance(result, NoWork)
        assert isinstance(result, NoWork)
        self.assertAlmostEqual(result.retry_after, 60.0, delta=0.1)
        with self.database.connection() as connection:
            deferred = connection.execute(
                "SELECT lease_token_hash, lease_expires_at FROM tasks WHERE task_id='task-001'"
            ).fetchone()
        self.assertIsNone(deferred["lease_token_hash"])
        self.assertGreater(
            datetime.fromisoformat(deferred["lease_expires_at"].replace("Z", "+00:00")),
            datetime.now(timezone.utc),
        )


    def test_pending_task_at_attempt_limit_is_failed_before_claim(self) -> None:
        self._create()
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET attempt_count=5 WHERE task_id='task-001'"
            )
        result = self.repository.claim(worker_id="worker-after-limit")
        self.assertIsInstance(result, NoWork)
        final = self.repository.get("task-001")
        self.assertEqual(final.status, TaskStatus.FAILED)
        self.assertEqual(final.attempt_count, 5)
        self.assertEqual(final.failure_code, "worker.max_attempts_exceeded")

    def test_no_work_wait_includes_previously_deferred_running_tasks(self) -> None:
        self._create()
        self.repository.create(
            task_id="task-002", idempotency_key="idem-002",
            task_type="chat.reply", payload={"message": "later recovery"},
        )
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        second = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        assert isinstance(second, Claimed)
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE tasks SET attempt_count=2, lease_token_hash=NULL,
                   worker_id=NULL, lease_expires_at=? WHERE task_id=?""",
                ((datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat(
                    timespec="milliseconds").replace("+00:00", "Z"), first.task_id),
            )
            connection.execute(
                """UPDATE tasks SET attempt_count=7, lease_expires_at='2000-01-01T00:00:00.000Z'
                   WHERE task_id=?""",
                (second.task_id,),
            )
        result = self.repository.claim(worker_id="worker-poller")
        self.assertIsInstance(result, NoWork)
        assert isinstance(result, NoWork)
        self.assertAlmostEqual(result.retry_after, 5.0, delta=0.25)


    def test_attempt_six_can_reconcile_but_cannot_start_new_external_effect(self) -> None:
        self._create()
        first = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        self.repository.prepare_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-attempt-six", idempotency_key="attempt-six-key",
            effect_type="provider.write", request_fingerprint="f" * 64,
        )
        self.repository.start_effect(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-attempt-six",
        )
        self.repository.record_effect_outcome(
            task_id=first.task_id, lease_token=first.lease_token,
            effect_id="effect-attempt-six", outcome=EffectState.OUTCOME_UNKNOWN,
        )
        with self.database.connection() as connection:
            connection.execute(
                """UPDATE tasks SET status='pending', attempt_count=5,
                   lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL
                   WHERE task_id='task-001'"""
            )
        sixth = self.repository.claim(worker_id="worker-six", lease_duration_seconds=30)
        assert isinstance(sixth, Claimed)
        self.assertEqual(sixth.attempt, 6)
        self.repository.reconcile_effect(
            task_id=sixth.task_id, lease_token=sixth.lease_token,
            effect_id="effect-attempt-six", outcome=EffectState.NOT_COMMITTED,
            evidence="provider.lookup.not-committed",
        )
        with self.assertRaises(TaskConflict):
            self.repository.start_effect(
                task_id=sixth.task_id, lease_token=sixth.lease_token,
                effect_id="effect-attempt-six",
            )
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=sixth.task_id, lease_token=sixth.lease_token,
                effect_id="effect-attempt-six-new", idempotency_key="attempt-six-new-key",
                effect_type="provider.write", request_fingerprint="a" * 64,
            )
        failed = self.repository.fail(
            task_id=sixth.task_id, lease_token=sixth.lease_token,
            failure_code="provider.not_committed",
        )
        self.assertEqual(failed.status, TaskStatus.FAILED)

    def test_effect_replay_rejects_id_already_owned_by_another_effect(self) -> None:
        self._create()
        claim = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-occupied-id", idempotency_key="effect-key-one",
            effect_type="provider.write", request_fingerprint="1" * 64,
        )
        self.repository.prepare_effect(
            task_id=claim.task_id, lease_token=claim.lease_token,
            effect_id="effect-original-two", idempotency_key="effect-key-two",
            effect_type="provider.write", request_fingerprint="2" * 64,
        )
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=claim.task_id, lease_token=claim.lease_token,
                effect_id="effect-occupied-id", idempotency_key="effect-key-two",
                effect_type="provider.write", request_fingerprint="2" * 64,
            )


    def test_effect_id_collision_across_tasks_is_a_domain_conflict(self) -> None:
        self._create()
        claim_a = self.repository.claim(worker_id="worker-a", lease_duration_seconds=30)
        assert isinstance(claim_a, Claimed)
        self.repository.prepare_effect(
            task_id=claim_a.task_id, lease_token=claim_a.lease_token,
            effect_id="effect-global-collision", idempotency_key="shared-key",
            effect_type="provider.write", request_fingerprint="a" * 64,
        )
        self.repository.create(
            task_id="task-002", idempotency_key="idem-002",
            task_type="chat.reply", payload={"message": "second task"},
        )
        claim_b = self.repository.claim(worker_id="worker-b", lease_duration_seconds=30)
        assert isinstance(claim_b, Claimed)
        with self.assertRaises(TaskConflict):
            self.repository.prepare_effect(
                task_id=claim_b.task_id, lease_token=claim_b.lease_token,
                effect_id="effect-global-collision", idempotency_key="shared-key",
                effect_type="provider.write", request_fingerprint="a" * 64,
            )


    def test_retry_policy_overrides_are_selected_by_task_type(self) -> None:
        policy = RetryPolicy(
            max_attempts=2,
            backoff_base_seconds=3.0,
            backoff_max_seconds=12.0,
        )
        repository = TaskRepository(
            self.database,
            retry_policies={"mail.send": policy},
        )
        repository.create(
            task_id="mail-task", idempotency_key="mail-idem",
            task_type="mail.send", payload={"recipient": "opaque"},
        )
        first = repository.claim(worker_id="mail-worker-1", lease_duration_seconds=30)
        assert isinstance(first, Claimed)
        failed = repository.fail(
            task_id=first.task_id, lease_token=first.lease_token,
            failure_code="provider.timeout",
        )
        pending = repository.transition(
            task_id=failed.task_id, expected_status=TaskStatus.FAILED,
            new_status=TaskStatus.PENDING,
        )
        with self.database.connection() as connection:
            retry_row = connection.execute(
                "SELECT lease_expires_at, updated_at FROM tasks WHERE task_id='mail-task'"
            ).fetchone()
        retry_delay = (
            datetime.fromisoformat(retry_row["lease_expires_at"].replace("Z", "+00:00"))
            - datetime.fromisoformat(retry_row["updated_at"].replace("Z", "+00:00"))
        ).total_seconds()
        self.assertAlmostEqual(retry_delay, 3.0, delta=0.1)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00.000Z' WHERE task_id='mail-task'"
            )
        second = repository.claim(worker_id="mail-worker-2", lease_duration_seconds=30)
        assert isinstance(second, Claimed)
        self.assertEqual(second.attempt, 2)
        failed_again = repository.fail(
            task_id=second.task_id, lease_token=second.lease_token,
            failure_code="provider.timeout",
        )
        with self.assertRaises(TaskConflict):
            repository.transition(
                task_id=failed_again.task_id, expected_status=TaskStatus.FAILED,
                new_status=TaskStatus.PENDING,
            )

    def test_claim_bounds_exhausted_pending_scan_and_still_claims_ready_work(self) -> None:
        for index in range(20):
            task_id = f"exhausted-{index:02d}"
            self.repository.create(
                task_id=task_id, idempotency_key=f"exhausted-idem-{index:02d}",
                task_type="chat.reply", payload={"index": index},
            )
        self.repository.create(
            task_id="ready-task", idempotency_key="ready-idem",
            task_type="chat.reply", payload={"message": "ready"},
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET attempt_count=5 WHERE task_id LIKE 'exhausted-%'"
            )
        claim = self.repository.claim(worker_id="ready-worker", lease_duration_seconds=30)
        assert isinstance(claim, Claimed)
        self.assertEqual(claim.task_id, "ready-task")
        with self.database.connection() as connection:
            failed_count = connection.execute(
                "SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'exhausted-%' AND status='failed'"
            ).fetchone()[0]
        self.assertEqual(failed_count, 16)


    def test_fallback_scan_retires_exhausted_pending_batch_before_later_work(self) -> None:
        for index in range(16):
            task_id = f"expired-running-{index:02d}"
            self.repository.create(
                task_id=task_id,
                idempotency_key=f"expired-running-idem-{index:02d}",
                task_type="chat.reply",
                payload={"index": index},
            )
            claim = self.repository.claim(
                worker_id=f"expired-worker-{index}", lease_duration_seconds=30
            )
            assert isinstance(claim, Claimed)

        with self.database.connection() as connection:
            connection.execute(
                """UPDATE tasks SET attempt_count=2,
                   lease_expires_at='2000-01-01T00:00:00.000Z',
                   updated_at='2000-01-01T00:00:00.000Z'
                   WHERE task_id LIKE 'expired-running-%'"""
            )

        for index in range(3):
            task_id = f"exhausted-pending-{index:02d}"
            self.repository.create(
                task_id=task_id,
                idempotency_key=f"exhausted-pending-idem-{index:02d}",
                task_type="chat.reply",
                payload={"index": index},
            )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE tasks SET attempt_count=5 WHERE task_id LIKE 'exhausted-pending-%'"
            )

        self.repository.create(
            task_id="ready-after-exhausted-batch",
            idempotency_key="ready-after-exhausted-batch-idem",
            task_type="chat.reply",
            payload={"ready": True},
        )

        with patch("glafira_core.tasks.MAX_PENDING_SCAN_ROWS_PER_CLAIM", 3):
            first = self.repository.claim(worker_id="bounded-fallback")
            self.assertIsInstance(first, NoWork)
            with self.database.connection() as connection:
                exhausted = connection.execute(
                    """SELECT status, failure_code FROM tasks
                       WHERE task_id LIKE 'exhausted-pending-%'
                       ORDER BY task_id"""
                ).fetchall()
            self.assertEqual([row["status"] for row in exhausted], ["failed"] * 3)
            self.assertEqual(
                [row["failure_code"] for row in exhausted],
                ["worker.max_attempts_exceeded"] * 3,
            )
            for index in range(3):
                events = self.repository.events(f"exhausted-pending-{index:02d}")
                self.assertEqual(
                    [event.to_status for event in events],
                    [TaskStatus.PENDING, TaskStatus.FAILED],
                )

            second = self.repository.claim(worker_id="ready-after-batch")
        assert isinstance(second, Claimed)
        self.assertEqual(second.task_id, "ready-after-exhausted-batch")

    def test_expired_lease_recovery_scan_is_bounded_per_claim(self) -> None:
        claims = []
        for index in range(17):
            task_id = f"task-batch-{index:02d}"
            self.repository.create(
                task_id=task_id, idempotency_key=f"idem-batch-{index:02d}",
                task_type="chat.reply", payload={"index": index},
            )
            claim = self.repository.claim(
                worker_id=f"worker-{index}", lease_duration_seconds=30
            )
            assert isinstance(claim, Claimed)
            claims.append(claim)
        with self.database.connection() as connection:
            for claim in claims:
                connection.execute(
                    """UPDATE tasks SET attempt_count=2,
                       lease_expires_at='2000-01-01T00:00:00.000Z'
                       WHERE task_id=?""",
                    (claim.task_id,),
                )
        result = self.repository.claim(worker_id="bounded-recovery")
        self.assertIsInstance(result, NoWork)
        with self.database.connection() as connection:
            remaining = connection.execute(
                """SELECT COUNT(*) FROM tasks
                   WHERE status='running' AND lease_token_hash IS NOT NULL
                     AND lease_expires_at <= '2000-01-01T00:00:00.000Z'"""
            ).fetchone()[0]
        self.assertEqual(remaining, 1)


    def test_claim_only_leases_tasks_owned_by_allowlisted_handlers(self) -> None:
        self.repository.create(
            task_id="a-unsupported", idempotency_key="idem-unsupported",
            task_type="desktop.update", payload={"must_not_run": True},
        )
        self.repository.create(
            task_id="z-supported", idempotency_key="idem-supported",
            task_type="chat.reply", payload={"message": "safe"},
        )

        claim = self.repository.claim(
            worker_id="chat-worker", allowed_task_types=frozenset({"chat.reply"})
        )
        self.assertIsInstance(claim, Claimed)
        assert isinstance(claim, Claimed)
        self.assertEqual(claim.task_id, "z-supported")
        self.assertEqual(self.repository.get("a-unsupported").status, TaskStatus.PENDING)
        self.assertEqual(self.repository.get("a-unsupported").attempt_count, 0)

        other_claim = self.repository.claim(
            worker_id="update-worker", allowed_task_types=("desktop.update",)
        )
        self.assertIsInstance(other_claim, Claimed)
        assert isinstance(other_claim, Claimed)
        self.assertEqual(other_claim.task_id, "a-unsupported")

    def test_claim_rejects_empty_or_unbounded_task_type_allowlists(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.claim(worker_id="worker-empty", allowed_task_types=())
        with self.assertRaises(ValueError):
            self.repository.claim(
                worker_id="worker-large",
                allowed_task_types=tuple(f"type.{index}" for index in range(33)),
            )

if __name__ == "__main__":
    unittest.main()
