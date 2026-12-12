from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from glafira_core.database import Database
from glafira_core.operations import OperationConflict, OperationJournal
from glafira_core.shared_entities import apply_shared_entity_operation


class SharedEntityOperationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "core.sqlite3")
        self.database.initialize()
        self.journal = OperationJournal(self.database)
        self.sequence = 0

    def tearDown(self) -> None:
        self.directory.cleanup()

    def submit(
        self, *, domain: str, aggregate_id: str, operation_type: str,
        payload: dict, base_version: int,
    ):
        self.sequence += 1
        operation = self.journal.record(
            operation_id=f"operation-{self.sequence}",
            idempotency_key=f"idempotency-{self.sequence:04d}",
            owner_id="1",
            device_id="device-test-0123456789AB",
            session_id="s_ABCDEFGHIJKLMNOPQRSTUVWX",
            domain=domain,
            aggregate_id=aggregate_id,
            operation_type=operation_type,
            schema_version=1,
            payload=payload,
            base_version=base_version,
            device_sequence=self.sequence,
        )
        return self.journal.apply(operation.operation_id, apply_shared_entity_operation)

    def entity(self, domain: str, aggregate_id: str):
        with self.database.connection() as connection:
            return connection.execute(
                "SELECT version, payload_json FROM shared_entities WHERE domain=? AND aggregate_id=?",
                (domain, aggregate_id),
            ).fetchone()

    def test_project_and_task_create_update_delete_are_versioned(self) -> None:
        project = self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        self.assertEqual(project.result["version"], 1)
        task = self.submit(
            domain="tasks", aggregate_id="task-1", operation_type="task.create",
            payload={"title": "Ship Core", "project_id": "project-1"},
            base_version=0,
        )
        self.assertEqual(task.result["version"], 1)
        updated = self.submit(
            domain="tasks", aggregate_id="task-1", operation_type="task.update",
            payload={"status": "done"}, base_version=1,
        )
        self.assertEqual(updated.result["version"], 2)
        deleted = self.submit(
            domain="tasks", aggregate_id="task-1", operation_type="task.delete",
            payload={}, base_version=2,
        )
        self.assertEqual(deleted.result["deleted"], True)
        self.assertTrue(self.journal.is_tombstoned(domain="tasks", aggregate_id="task-1"))
        self.assertIsNone(self.entity("tasks", "task-1"))

    def test_stale_base_version_does_not_overwrite_current_entity(self) -> None:
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.update", payload={"name": "Roadmap v2"},
            base_version=1,
        )
        with self.assertRaises(OperationConflict):
            self.submit(
                domain="projects", aggregate_id="project-1",
                operation_type="project.update", payload={"name": "stale"},
                base_version=1,
            )
        row = self.entity("projects", "project-1")
        self.assertEqual(row["version"], 2)
        self.assertIn("Roadmap v2", row["payload_json"])

    def test_delete_preserves_event_types_and_invalidates_pre_delete_cursors(self) -> None:
        self.submit(
            domain="projects", aggregate_id="project-history",
            operation_type="project.create", payload={"name": "Before"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-history",
            operation_type="project.update", payload={"name": "Updated"},
            base_version=1,
        )
        self.submit(
            domain="projects", aggregate_id="project-history",
            operation_type="project.delete", payload={}, base_version=2,
        )
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT sequence, change_type, payload_json FROM shared_change_log
                   WHERE aggregate_id='project-history' ORDER BY sequence"""
            ).fetchall()
            floor = connection.execute(
                "SELECT retained_floor_sequence FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()[0]
        self.assertEqual([row["change_type"] for row in rows], ["upsert", "upsert", "delete"])
        self.assertEqual([row["payload_json"] for row in rows], ["{}", "{}", "{}"])
        # Only cursors that could observe redacted upserts are expired. The
        # delete event itself remains reachable from the immediately prior cursor.
        self.assertEqual(floor, int(rows[-2]["sequence"]) + 1)
        self.assertEqual(int(rows[-1]["sequence"]), floor)
        self.assertTrue(self.journal.is_tombstoned(domain="projects", aggregate_id="project-history"))

    def test_delete_floor_tracks_last_redacted_upsert_not_interleaved_delete_sequence(self) -> None:
        self.submit(
            domain="projects", aggregate_id="project-interleaved",
            operation_type="project.create", payload={"name": "Before"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-interleaved",
            operation_type="project.update", payload={"name": "Updated"},
            base_version=1,
        )
        self.submit(
            domain="tasks", aggregate_id="unrelated-task",
            operation_type="task.create", payload={"title": "Interleaved"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-interleaved",
            operation_type="project.delete", payload={}, base_version=2,
        )
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT sequence, change_type FROM shared_change_log
                   ORDER BY sequence"""
            ).fetchall()
            floor = int(connection.execute(
                "SELECT retained_floor_sequence FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()[0])
        self.assertEqual([row["change_type"] for row in rows], [
            "upsert", "upsert", "upsert", "delete",
        ])
        self.assertEqual(floor, int(rows[1]["sequence"]) + 1)
        self.assertLess(floor - 1, int(rows[-1]["sequence"]))

    def test_project_cannot_be_deleted_while_tasks_reference_it(self) -> None:
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        self.submit(
            domain="tasks", aggregate_id="task-1", operation_type="task.create",
            payload={"title": "Ship Core", "project_id": "project-1"},
            base_version=0,
        )
        with self.assertRaises(OperationConflict):
            self.submit(
                domain="projects", aggregate_id="project-1",
                operation_type="project.delete", payload={}, base_version=1,
            )
        self.assertIsNotNone(self.entity("projects", "project-1"))
        self.assertFalse(self.journal.is_tombstoned(
            domain="projects", aggregate_id="project-1"
        ))


    def test_old_tombstones_are_not_purged_by_unrelated_deletes(self) -> None:
        for aggregate_id in ("task-old", "task-new"):
            self.submit(
                domain="tasks", aggregate_id=aggregate_id,
                operation_type="task.create", payload={"title": aggregate_id},
                base_version=0,
            )
        self.submit(
            domain="tasks", aggregate_id="task-old",
            operation_type="task.delete", payload={}, base_version=1,
        )
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE operation_tombstones SET created_at='2000-01-01T00:00:00Z' WHERE aggregate_id='task-old'"
            )
        self.submit(
            domain="tasks", aggregate_id="task-new",
            operation_type="task.delete", payload={}, base_version=1,
        )
        self.assertTrue(self.journal.is_tombstoned(domain="tasks", aggregate_id="task-old"))
        self.assertTrue(self.journal.is_tombstoned(domain="tasks", aggregate_id="task-new"))

    def test_tombstoned_project_id_cannot_be_recreated(self) -> None:
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.delete", payload={}, base_version=1,
        )
        recreated = self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Resurrected"},
            base_version=0,
        )
        self.assertEqual(recreated.status, "quarantined")
        self.assertEqual(recreated.failure_code, "aggregate_tombstoned")
        self.assertIsNone(self.entity("projects", "project-1"))

    def test_shared_changes_are_appended_once_with_versions_and_tombstones(self) -> None:
        created = self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        replayed = self.journal.apply(created.operation_id, apply_shared_entity_operation)
        self.assertEqual(replayed.status, "applied")
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.update", payload={"name": "Roadmap v2"},
            base_version=1,
        )
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.delete", payload={}, base_version=2,
        )
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT sequence, domain, aggregate_id, change_type, version, payload_json
                   FROM shared_change_log ORDER BY sequence"""
            ).fetchall()
        self.assertEqual([row["sequence"] for row in rows], [1, 2, 3])
        self.assertEqual([row["change_type"] for row in rows], ["upsert", "upsert", "delete"])
        self.assertEqual([row["version"] for row in rows], [1, 2, 3])
        self.assertEqual([json.loads(row["payload_json"]) for row in rows], [{}, {}, {}])
        with self.database.connection() as connection:
            metadata = connection.execute(
                """SELECT retained_event_count, retained_payload_bytes
                   FROM shared_change_feed_metadata WHERE singleton_id=1"""
            ).fetchone()
        self.assertEqual(metadata["retained_event_count"], 3)
        self.assertEqual(metadata["retained_payload_bytes"], 6)

    def test_change_log_retains_a_contiguous_suffix_and_advances_floor(self) -> None:
        from unittest.mock import patch
        from glafira_core import shared_entities

        with patch.object(shared_entities, "_CHANGE_LOG_RETENTION_LIMIT", 2):
            self.submit(
                domain="projects", aggregate_id="project-1",
                operation_type="project.create", payload={"name": "One"},
                base_version=0,
            )
            self.submit(
                domain="projects", aggregate_id="project-1",
                operation_type="project.update", payload={"name": "Two"},
                base_version=1,
            )
            self.submit(
                domain="projects", aggregate_id="project-1",
                operation_type="project.update", payload={"name": "Three"},
                base_version=2,
            )
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT sequence FROM shared_change_log ORDER BY sequence"
            ).fetchall()
            floor = connection.execute(
                "SELECT retained_floor_sequence FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()[0]
        self.assertEqual([row["sequence"] for row in rows], [2, 3])
        self.assertEqual(floor, 2)

    def test_new_delete_preserves_tombstones_past_idempotency_horizon(self) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO operation_tombstones(
                       domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                   ) VALUES ('projects', 'old-project', 'old-delete', 1, 1, '2020-01-01T00:00:00Z')"""
            )
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.create", payload={"name": "Roadmap"},
            base_version=0,
        )
        self.submit(
            domain="projects", aggregate_id="project-1",
            operation_type="project.delete", payload={}, base_version=1,
        )
        with self.database.connection() as connection:
            old = connection.execute(
                "SELECT 1 FROM operation_tombstones WHERE aggregate_id='old-project'"
            ).fetchone()
            current = connection.execute(
                "SELECT 1 FROM operation_tombstones WHERE aggregate_id='project-1'"
            ).fetchone()
        self.assertIsNotNone(old)
        self.assertIsNotNone(current)

    def test_task_cannot_reference_missing_project(self) -> None:
        with self.assertRaises(OperationConflict):
            self.submit(
                domain="tasks", aggregate_id="task-1",
                operation_type="task.create",
                payload={"title": "Orphan", "project_id": "missing"},
                base_version=0,
            )
        self.assertIsNone(self.entity("tasks", "task-1"))


if __name__ == "__main__":
    unittest.main()
