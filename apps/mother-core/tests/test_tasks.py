from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.tasks import (
    InvalidTaskTransition,
    TaskConflict,
    TaskNotFound,
    TaskRepository,
    TaskStatus,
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
        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.PENDING,
            new_status=TaskStatus.RUNNING,
        )
        self.assertEqual(task.attempt_count, 1)

        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.RUNNING,
            new_status=TaskStatus.FAILED,
            failure_code="provider.timeout",
        )
        self.assertEqual(task.failure_code, "provider.timeout")

        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.FAILED,
            new_status=TaskStatus.PENDING,
        )
        self.assertIsNone(task.failure_code)

        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.PENDING,
            new_status=TaskStatus.RUNNING,
        )
        self.assertEqual(task.attempt_count, 2)

        task = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.RUNNING,
            new_status=TaskStatus.COMPLETED,
        )
        self.assertEqual(task.status, TaskStatus.COMPLETED)
        self.assertEqual(len(self.repository.events(task.task_id)), 6)

    def test_stale_expected_status_is_rejected_without_event(self) -> None:
        task = self._create()
        self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.PENDING,
            new_status=TaskStatus.RUNNING,
        )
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
        with self.assertRaises(ValueError):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.RUNNING,
                failure_code="should-not-be-here",
            )
        with self.assertRaises(ValueError):
            self.repository.transition(
                task_id=task.task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.RUNNING,
            )
        running = self.repository.transition(
            task_id=task.task_id,
            expected_status=TaskStatus.PENDING,
            new_status=TaskStatus.RUNNING,
        )
        with self.assertRaises(ValueError):
            self.repository.transition(
                task_id=running.task_id,
                expected_status=TaskStatus.RUNNING,
                new_status=TaskStatus.FAILED,
                failure_code="Contains spaces or details",
            )

    def test_unknown_task_is_reported(self) -> None:
        with self.assertRaises(TaskNotFound):
            self.repository.get("missing")
        with self.assertRaises(TaskNotFound):
            self.repository.events("missing")

    def test_existing_v1_database_migrates_to_v2_without_losing_metadata(self) -> None:
        path = Path(self.directory.name) / "legacy-v1.sqlite3"
        with closing(sqlite3.connect(path)) as connection:
            connection.execute(
                "CREATE TABLE core_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('schema_version', '1')"
            )
            connection.execute("PRAGMA user_version = 1")

        migrated = Database(path)
        migrated.initialize()
        self.assertEqual(SCHEMA_VERSION, 2)
        self.assertTrue(migrated.check_ready())
        with migrated.connection() as connection:
            self.assertEqual(
                connection.execute("PRAGMA user_version").fetchone()[0], 2
            )
            self.assertEqual(
                connection.execute(
                    "SELECT value FROM core_metadata WHERE key='schema_version'"
                ).fetchone()["value"],
                "2",
            )
            self.assertIsNotNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
                ).fetchone()
            )

    def test_migration_preserves_existing_task_table_on_reinitialize(self) -> None:
        task = self._create()
        self.database.initialize()
        self.assertEqual(self.repository.get(task.task_id), task)
        self.assertEqual(len(self.repository.events(task.task_id)), 1)


if __name__ == "__main__":
    unittest.main()
