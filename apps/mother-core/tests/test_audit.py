from pathlib import Path
import sqlite3
import json
import tempfile
import unittest

from glafira_core.database import Database
from glafira_core.audit import AuditJournal


class AuditJournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "core.sqlite3")
        self.db.initialize()
        self.journal = AuditJournal(self.db)
        self.journal.initialize()

    def test_audit_append_is_durable_and_append_only(self):
        with self.db.connection() as connection:
            AuditJournal.append(connection, event_id="evt-1", event_class="SECURITY",
                                event_type="session.created",
                                metadata={"actor_type": "OWNER", "action": "session.create"})
        with self.db.connection() as connection:
            row = connection.execute("SELECT event_class, metadata_json FROM audit_events WHERE event_id='evt-1'").fetchone()
            self.assertEqual(row["event_class"], "SECURITY")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE audit_events SET event_type='changed' WHERE event_id='evt-1'")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM audit_events WHERE event_id='evt-1'")

    def test_audit_append_rolls_back_with_the_callers_transaction(self):
        with self.assertRaises(RuntimeError):
            with self.db.connection() as connection:
                AuditJournal.append(connection, event_id="evt-rollback", event_class="SECURITY",
                                    event_type="session.created", metadata={"action": "session.create"})
                raise RuntimeError("simulated source transaction failure")
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-rollback'"
            ).fetchone()
            self.assertIsNone(row)

    def test_audit_timestamp_requires_offset_and_normalizes_to_utc(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError):
                AuditJournal.append(connection, event_id="evt-naive", event_class="SECURITY",
                                    event_type="session.created", metadata={}, occurred_at="2026-01-01T12:00:00")
            AuditJournal.append(connection, event_id="evt-offset", event_class="SECURITY",
                                event_type="session.created", metadata={},
                                occurred_at="2026-01-01T13:00:00+01:00")
            row = connection.execute(
                "SELECT occurred_at FROM audit_events WHERE event_id='evt-offset'"
            ).fetchone()
            self.assertEqual(row["occurred_at"], "2026-01-01T12:00:00.000Z")

    def test_audit_policy_revision_rejects_boolean(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError):
                AuditJournal.append(connection, event_id="evt-bool-revision", event_class="SECURITY",
                                    event_type="session.created", metadata={}, policy_revision=True)

    def test_authority_retention_is_seven_calendar_years(self):
        with self.db.connection() as connection:
            AuditJournal.append(connection, event_id="evt-authority", event_class="AUTHORITY",
                                event_type="device.key.rotated", metadata={"action": "device.key.rotate"},
                                occurred_at="2024-02-29T12:00:00Z")
            row = connection.execute("SELECT retention_until FROM audit_events WHERE event_id='evt-authority'").fetchone()
            self.assertEqual(row["retention_until"], "2031-02-28T12:00:00.000Z")

    def test_audit_rejects_unallowlisted_or_sensitive_metadata(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError):
                AuditJournal.append(connection, event_id="evt-2", event_class="SECURITY",
                                    event_type="bad", metadata={"password": "secret"})
            with self.assertRaises(ValueError):
                AuditJournal.append(connection, event_id="evt-3", event_class="SECURITY",
                                    event_type="bad", metadata={"free_text": "unsafe"})

    def test_legal_hold_is_owner_only(self):
        with self.db.connection() as connection:
            with self.assertRaises(PermissionError):
                AuditJournal.place_legal_hold(connection, hold_id="h1", selector={"event_class": "SECURITY"},
                                              actor_type="AUDITOR", actor_ref="auditor-1")


    def _append_access_fixture(self, connection):
        AuditJournal.append(
            connection, event_id="evt-access-fixture", event_class="SECURITY",
            event_type="session.created",
            metadata={"actor_type": "OWNER", "actor_ref": "owner-1",
                      "session_ref": "session-secret-ref", "action": "session.create"},
            occurred_at="2026-12-17T10:00:00Z",
        )

    def test_owner_can_read_audit_records_and_access_is_audited(self):
        with self.db.connection() as connection:
            self._append_access_fixture(connection)
            rows = AuditJournal.read_events(
                connection, actor_type="OWNER", actor_ref="owner-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
            )
            self.assertEqual([row["event_id"] for row in rows], ["evt-access-fixture"])
            access = connection.execute(
                "SELECT event_type FROM audit_events WHERE event_type='audit.records.read'"
            ).fetchone()
            self.assertIsNotNone(access)

    def test_security_auditor_is_granted_read_only_and_revocation_is_enforced(self):
        with self.db.connection() as connection:
            self._append_access_fixture(connection)
            AuditJournal.grant_security_auditor(
                connection, actor_type="OWNER", actor_ref="owner-1", auditor_ref="auditor-1",
            )
            rows = AuditJournal.read_events(
                connection, actor_type="SECURITY_AUDITOR", actor_ref="auditor-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
            )
            self.assertTrue(any(row["event_id"] == "evt-access-fixture" for row in rows))
            with self.assertRaises(PermissionError):
                AuditJournal.grant_security_auditor(
                    connection, actor_type="SECURITY_AUDITOR", actor_ref="auditor-1",
                    auditor_ref="auditor-2",
                )
            with self.assertRaises(PermissionError):
                AuditJournal.export_redacted(
                    connection, actor_type="SECURITY_AUDITOR", actor_ref="auditor-1",
                    start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                    event_classes=("SECURITY",),
                )
            self.assertTrue(AuditJournal.revoke_security_auditor(
                connection, actor_type="OWNER", actor_ref="owner-1", auditor_ref="auditor-1",
            ))
            with self.assertRaises(PermissionError):
                AuditJournal.read_events(
                    connection, actor_type="SECURITY_AUDITOR", actor_ref="auditor-1",
                    start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                )

    def test_audit_export_is_owner_only_bounded_and_redacts_opaque_references(self):
        with self.db.connection() as connection:
            self._append_access_fixture(connection)
            AuditJournal.append(
                connection, event_id="evt-access-fixture-2", event_class="SECURITY",
                event_type="session.renewed",
                metadata={"actor_type": "OWNER", "actor_ref": "owner-1", "action": "session.renew"},
                occurred_at="2026-12-17T10:01:00Z",
            )
            exported = AuditJournal.export_redacted(
                connection, actor_type="OWNER", actor_ref="owner-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",), limit=1,
            )
            records = json.loads(exported)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["event_id"], "evt-access-fixture")
            self.assertEqual(records[0]["metadata"]["actor_ref"], "[REDACTED]")
            self.assertEqual(records[0]["metadata"]["session_ref"], "[REDACTED]")
            self.assertNotIn("session-secret-ref", exported)
            with self.assertRaises(PermissionError):
                AuditJournal.export_redacted(
                    connection, actor_type="SECURITY_AUDITOR", actor_ref="auditor-1",
                    start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                    event_classes=("SECURITY",),
                )

    def test_unrecognized_audit_reader_role_fails_closed(self):
        with self.db.connection() as connection:
            with self.assertRaises(PermissionError):
                AuditJournal.read_events(
                    connection, actor_type="DEVICE", actor_ref="device-1",
                    start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                )


    def test_empty_audit_export_returns_empty_allowlisted_document_and_audits_export(self):
        with self.db.connection() as connection:
            exported = AuditJournal.export_redacted(
                connection, actor_type="OWNER", actor_ref="owner-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",), limit=10,
            )
            self.assertEqual(json.loads(exported), [])
            row = connection.execute(
                "SELECT event_type FROM audit_events WHERE event_type='audit.records.exported'"
            ).fetchone()
            self.assertIsNotNone(row)


    def test_audit_read_rejects_naive_time_range(self):
        with self.db.connection() as connection:
            with self.assertRaisesRegex(ValueError, "timezone-aware"):
                AuditJournal.read_events(
                    connection, actor_type="OWNER", actor_ref="owner-1",
                    start="2026-12-17T00:00:00", end="2026-12-18T00:00:00Z",
                )


    def test_audit_reader_applies_event_class_filter_and_row_limit(self):
        with self.db.connection() as connection:
            self._append_access_fixture(connection)
            AuditJournal.append(
                connection, event_id="evt-operation-fixture", event_class="OPERATION",
                event_type="task.updated",
                metadata={"actor_type": "OWNER", "actor_ref": "owner-1", "action": "task.update"},
                occurred_at="2026-12-17T10:00:30Z",
            )
            rows = AuditJournal.read_events(
                connection, actor_type="OWNER", actor_ref="owner-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",), limit=1,
            )
            self.assertEqual([row["event_id"] for row in rows], ["evt-access-fixture"])


    def test_audit_export_enforces_requested_time_window(self):
        with self.db.connection() as connection:
            AuditJournal.append(
                connection, event_id="evt-before-window", event_class="SECURITY",
                event_type="session.created",
                metadata={"actor_type": "OWNER", "actor_ref": "owner-1", "action": "session.create"},
                occurred_at="2026-12-16T23:59:59Z",
            )
            AuditJournal.append(
                connection, event_id="evt-inside-window", event_class="SECURITY",
                event_type="session.revoked",
                metadata={"actor_type": "OWNER", "actor_ref": "owner-1", "action": "session.revoke"},
                occurred_at="2026-12-17T12:00:00Z",
            )
            exported = AuditJournal.export_redacted(
                connection, actor_type="OWNER", actor_ref="owner-1",
                start="2026-12-17T00:00:00Z", end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",), limit=10,
            )
            records = json.loads(exported)
            self.assertEqual([row["event_id"] for row in records], ["evt-inside-window"])


if __name__ == "__main__":
    unittest.main()
