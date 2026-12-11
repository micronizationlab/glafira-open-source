from __future__ import annotations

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
