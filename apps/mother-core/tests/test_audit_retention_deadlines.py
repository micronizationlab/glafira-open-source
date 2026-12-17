from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from glafira_core.audit import AuditJournal
from glafira_core.database import Database


class AuditRetentionDeadlineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Database(Path(self.directory.name) / "retention.sqlite3")
        self.database.initialize()
        AuditJournal(self.database).initialize()

    def test_all_event_classes_use_owner_approved_retention_periods(self) -> None:
        cases = (
            ("SECURITY", "security", "2025-01-01T00:00:00.000Z", "2026-01-01T00:00:00.000Z"),
            ("OPERATION", "operation", "2025-01-01T00:00:00.000Z", "2026-01-01T00:00:00.000Z"),
            ("DELIVERY", "delivery", "2025-01-01T00:00:00.000Z", "2025-04-01T00:00:00.000Z"),
            ("AUTHORITY", "authority", "2025-01-01T00:00:00.000Z", "2032-01-01T00:00:00.000Z"),
        )
        with self.database.connection() as connection:
            for event_class, event_id, occurred_at, _ in cases:
                AuditJournal.append(
                    connection,
                    event_id=f"evt-retention-{event_id}",
                    event_class=event_class,
                    event_type="retention.test",
                    metadata={"action": "retention.test"},
                    occurred_at=occurred_at,
                )
            rows = connection.execute(
                "SELECT event_id,occurred_at,retention_until FROM audit_events "
                "WHERE event_id LIKE 'evt-retention-%'"
            ).fetchall()
        observed = {row["event_id"]: (row["occurred_at"], row["retention_until"]) for row in rows}
        for _, event_id, occurred_at, retention_until in cases:
            self.assertEqual(observed[f"evt-retention-{event_id}"], (occurred_at, retention_until))

    def test_offset_input_is_normalized_before_retention_deadline_calculation(self) -> None:
        with self.database.connection() as connection:
            AuditJournal.append(
                connection,
                event_id="evt-retention-offset",
                event_class="DELIVERY",
                event_type="retention.test",
                metadata={"action": "retention.test"},
                occurred_at="2025-01-01T01:00:00+01:00",
            )
            row = connection.execute(
                "SELECT occurred_at,retention_until FROM audit_events WHERE event_id='evt-retention-offset'"
            ).fetchone()
        self.assertEqual(row["occurred_at"], "2025-01-01T00:00:00.000Z")
        self.assertEqual(row["retention_until"], "2025-04-01T00:00:00.000Z")


if __name__ == "__main__":
    unittest.main()
