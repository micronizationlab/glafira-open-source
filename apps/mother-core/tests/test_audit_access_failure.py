from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from glafira_core.audit import AuditJournal
from glafira_core.database import Database


class AuditAccessFailureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Database(Path(self.directory.name) / "audit-access.sqlite3")
        self.database.initialize()
        AuditJournal(self.database).initialize()
        with self.database.connection() as connection:
            AuditJournal.append(
                connection,
                event_id="evt-access-failure-fixture",
                event_class="SECURITY",
                event_type="session.created",
                metadata={"actor_type": "OWNER", "actor_ref": "owner-1", "action": "session.create"},
                occurred_at="2026-12-17T10:00:00Z",
            )

    def test_read_returns_no_records_when_access_event_append_fails(self) -> None:
        with self.database.connection() as connection:
            connection.execute("""
                CREATE TRIGGER fail_audit_read_access_event
                BEFORE INSERT ON audit_events
                WHEN NEW.event_type='audit.records.read'
                BEGIN
                    SELECT RAISE(ABORT, 'injected audit read-event failure');
                END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected audit read-event failure"):
            with self.database.connection() as connection:
                AuditJournal.read_events(
                    connection,
                    actor_type="OWNER",
                    actor_ref="owner-1",
                    start="2026-12-17T00:00:00Z",
                    end="2026-12-18T00:00:00Z",
                    event_classes=("SECURITY",),
                )
        with self.database.connection() as connection:
            access = connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='audit.records.read'"
            ).fetchone()[0]
        self.assertEqual(access, 0)

    def test_export_failure_rolls_back_prior_read_access_event(self) -> None:
        with self.database.connection() as connection:
            connection.execute("""
                CREATE TRIGGER fail_audit_export_event
                BEFORE INSERT ON audit_events
                WHEN NEW.event_type='audit.records.exported'
                BEGIN
                    SELECT RAISE(ABORT, 'injected audit export-event failure');
                END
            """)
        exported = None
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected audit export-event failure"):
            with self.database.connection() as connection:
                exported = AuditJournal.export_redacted(
                    connection,
                    actor_type="OWNER",
                    actor_ref="owner-1",
                    start="2026-12-17T00:00:00Z",
                    end="2026-12-18T00:00:00Z",
                    event_classes=("SECURITY",),
                )
        self.assertIsNone(exported)
        with self.database.connection() as connection:
            access = connection.execute(
                "SELECT COUNT(*) FROM audit_events "
                "WHERE event_type IN ('audit.records.read','audit.records.exported')"
            ).fetchone()[0]
        self.assertEqual(access, 0)


    def test_successful_export_commits_both_read_and_export_access_events(self) -> None:
        with self.database.connection() as connection:
            exported = AuditJournal.export_redacted(
                connection,
                actor_type="OWNER",
                actor_ref="owner-1",
                start="2026-12-17T00:00:00Z",
                end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",),
            )
            self.assertTrue(exported)
            event_types = connection.execute(
                "SELECT event_type FROM audit_events "
                "WHERE event_type IN ('audit.records.read','audit.records.exported') "
                "ORDER BY event_type"
            ).fetchall()
        self.assertEqual(
            [row["event_type"] for row in event_types],
            ["audit.records.exported", "audit.records.read"],
        )



if __name__ == "__main__":
    unittest.main()
