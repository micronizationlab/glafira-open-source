from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from glafira_core.audit import AuditJournal
from glafira_core.database import Database


class AuditExportRedactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Database(Path(self.directory.name) / "audit-export.sqlite3")
        self.database.initialize()
        AuditJournal(self.database).initialize()

    def test_export_hashes_event_id_that_contains_session_reference(self) -> None:
        raw_session_ref = "session-opaque-reference-not-for-export"
        raw_event_id = f"owner:session-issued:{raw_session_ref}"
        with self.database.connection() as connection:
            AuditJournal.append(
                connection,
                event_id=raw_event_id,
                event_class="SECURITY",
                event_type="owner.session.issued",
                metadata={
                    "actor_type": "OWNER",
                    "session_ref": raw_session_ref,
                    "action": "owner.login",
                    "outcome": "authenticated",
                },
                occurred_at="2026-12-17T10:00:00Z",
            )
            exported = AuditJournal.export_redacted(
                connection,
                actor_type="OWNER",
                actor_ref="owner-1",
                start="2026-12-17T00:00:00Z",
                end="2026-12-18T00:00:00Z",
                event_classes=("SECURITY",),
            )
        records = json.loads(exported)
        record = next(item for item in records if item["event_type"] == "owner.session.issued")
        expected = "sha256:" + hashlib.sha256(raw_event_id.encode("utf-8")).hexdigest()
        self.assertEqual(record["event_id"], expected)
        self.assertNotIn(raw_event_id, exported)
        self.assertNotIn(raw_session_ref, exported)
        self.assertEqual(record["metadata"]["session_ref"], "[REDACTED]")


if __name__ == "__main__":
    unittest.main()
