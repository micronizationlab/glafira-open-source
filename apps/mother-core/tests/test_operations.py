from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.operations import (
    OperationConflict,
    OperationJournal,
    OperationNotFound,
    OperationNotReplayable,
)


class OperationJournalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "core.sqlite3")
        self.database.initialize()
        self.journal = OperationJournal(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def record(self, **overrides):
        values = {
            "operation_id": "op-1",
            "idempotency_key": "idem-1",
            "owner_id": "owner-1",
            "device_id": "device-1",
            "session_id": "session-1",
            "domain": "notes",
            "aggregate_id": "note-1",
            "operation_type": "note.create",
            "schema_version": 1,
            "payload": {"text": "hello", "labels": ["work"]},
            "base_version": 0,
        }
        values.update(overrides)
        return self.journal.record(**values)

    def test_schema_v9(self) -> None:
        self.assertEqual(SCHEMA_VERSION, 9)
        with self.database.connection() as connection:
            tables = {
                row["name"]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        self.assertTrue({"operation_log", "operation_tombstones"} <= tables)

    def test_pending_record_and_payload_hash(self) -> None:
        operation = self.record()
        self.assertEqual(operation.status, "pending")
        self.assertEqual(
            operation.payload_sha256,
            hashlib.sha256(b'{"labels":["work"],"text":"hello"}').hexdigest(),
        )
        self.assertTrue(self.database.check_ready())

    def test_idempotent_replay_returns_original(self) -> None:
        first = self.record()
        second = self.record(operation_id="op-retry")
        self.assertEqual(first.operation_id, second.operation_id)
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM operation_log").fetchone()[0], 1
            )

    def test_changed_content_for_same_key_conflicts(self) -> None:
        self.record()
        with self.assertRaises(OperationConflict):
            self.record(operation_id="op-2", payload={"text": "changed"})

    def test_idempotent_retry_survives_session_renewal(self) -> None:
        first = self.record()
        replay = self.record(operation_id="op-retry", session_id="session-renewed")
        self.assertEqual(replay.operation_id, first.operation_id)
        self.assertEqual(replay.session_id, "session-1")

    def test_operation_id_cannot_be_reassigned(self) -> None:
        self.record()
        with self.assertRaises(OperationConflict):
            self.record(idempotency_key="idem-2")

    def test_domain_write_and_receipt_commit_together(self) -> None:
        operation = self.record()

        def handler(connection, record):
            connection.execute(
                "CREATE TABLE notes(note_id TEXT PRIMARY KEY, body TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO notes VALUES(?, ?)",
                (record.aggregate_id, record.payload["text"]),
            )
            return {"note_id": record.aggregate_id, "version": 1}

        applied = self.journal.apply(operation.operation_id, handler)
        self.assertEqual(applied.status, "applied")
        self.assertEqual(applied.result, {"note_id": "note-1", "version": 1})
        self.assertIsNotNone(applied.committed_at)

    def test_apply_replay_does_not_repeat_handler(self) -> None:
        operation = self.record()
        calls = []

        def handler(connection, record):
            calls.append(record.operation_id)
            return {"ok": True}

        first = self.journal.apply(operation.operation_id, handler)
        second = self.journal.apply(operation.operation_id, handler)
        self.assertEqual(first, second)
        self.assertEqual(calls, ["op-1"])

    def test_handler_failure_rolls_back_and_keeps_pending(self) -> None:
        operation = self.record()

        def fail(connection, record):
            connection.execute("CREATE TABLE transient(value TEXT)")
            connection.execute("INSERT INTO transient VALUES('x')")
            raise RuntimeError("failed")

        with self.assertRaises(RuntimeError):
            self.journal.apply(operation.operation_id, fail)
        self.assertEqual(self.journal.get(operation.operation_id).status, "pending")
        with self.database.connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='transient'"
                ).fetchone()
            )

    def test_tombstone_is_atomic_with_receipt(self) -> None:
        operation = self.record(operation_type="note.delete")

        def delete(connection, record):
            OperationJournal.add_tombstone(
                connection,
                domain=record.domain,
                aggregate_id=record.aggregate_id,
                operation_id=record.operation_id,
            )
            return {"deleted": True}

        self.journal.apply(operation.operation_id, delete)
        self.assertTrue(self.journal.is_tombstoned(domain="notes", aggregate_id="note-1"))

    def test_quarantine_is_terminal(self) -> None:
        operation = self.record()
        quarantined = self.journal.quarantine(operation.operation_id, "permission_denied")
        self.assertEqual(quarantined.status, "quarantined")
        with self.assertRaises(OperationNotReplayable):
            self.journal.apply(operation.operation_id, lambda connection, record: {})

    def test_unknown_operation(self) -> None:
        with self.assertRaises(OperationNotFound):
            self.journal.get("missing")

    def test_payload_rejects_nan_and_oversize(self) -> None:
        with self.assertRaises(ValueError):
            self.record(payload={"n": float("nan")})
        with self.assertRaises(ValueError):
            self.record(payload={"x": "x" * (64 * 1024)})


if __name__ == "__main__":
    unittest.main()
