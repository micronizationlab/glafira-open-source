from pathlib import Path
import sqlite3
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


    def test_audit_storage_failure_propagates_without_persisted_event(self):
        with self.db.connection() as connection:
            connection.execute("""
                CREATE TRIGGER fail_audit_insert
                BEFORE INSERT ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'simulated audit storage failure');
                END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "simulated audit storage failure") as raised:
            with self.db.connection() as connection:
                AuditJournal.append(
                    connection, event_id="evt-storage-failure", event_class="SECURITY",
                    event_type="session.created", metadata={"action": "session.create"},
                )
        self.assertNotIn("session.create", str(raised.exception))
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as connection:
                AuditJournal.append(
                    connection, event_id="evt-storage-failure-retry", event_class="SECURITY",
                    event_type="session.created", metadata={"action": "session.create"},
                )
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id IN "
                "('evt-storage-failure','evt-storage-failure-retry')"
            ).fetchone()
            self.assertIsNone(row)
            total = connection.execute("SELECT COUNT(*) AS count FROM audit_events").fetchone()
            self.assertEqual(total["count"], 0)

    def test_rejected_sensitive_metadata_is_not_persisted_or_echoed(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError) as raised:
                AuditJournal.append(
                    connection, event_id="evt-sensitive-rejected", event_class="SECURITY",
                    event_type="session.created", metadata={"password": "never-store-this"},
                )
            self.assertNotIn("never-store-this", str(raised.exception))
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-sensitive-rejected'"
            ).fetchone()
            self.assertIsNone(row)


    def test_audit_writer_can_append_after_injected_storage_failure_is_removed(self):
        with self.db.connection() as connection:
            connection.execute("""
                CREATE TRIGGER fail_audit_insert_recovery
                BEFORE INSERT ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'simulated audit storage failure');
                END
            """)
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as connection:
                AuditJournal.append(
                    connection, event_id="evt-failure-then-recover",
                    event_class="SECURITY", event_type="session.created",
                    metadata={"action": "session.create"},
                )
        with self.db.connection() as connection:
            connection.execute("DROP TRIGGER fail_audit_insert_recovery")
            AuditJournal.append(
                connection, event_id="evt-after-storage-recovery",
                event_class="SECURITY", event_type="session.created",
                metadata={"action": "session.create"},
            )
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT event_id FROM audit_events WHERE event_id='evt-after-storage-recovery'"
            ).fetchone()
            self.assertEqual(row["event_id"], "evt-after-storage-recovery")


    def test_audit_append_failure_rolls_back_callers_core_lite_transaction(self):
        with self.db.connection() as connection:
            connection.execute("CREATE TABLE audit_source_marker(marker_id TEXT PRIMARY KEY)")
            connection.execute("""
                CREATE TRIGGER rollback_audit_insert
                BEFORE INSERT ON audit_events
                BEGIN
                    SELECT RAISE(ROLLBACK, 'simulated audit transaction rollback');
                END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "simulated audit transaction rollback"):
            with self.db.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "INSERT INTO audit_source_marker(marker_id) VALUES('source-change')"
                )
                AuditJournal.append(
                    connection, event_id="evt-caller-rollback",
                    event_class="SECURITY", event_type="session.created",
                    metadata={"action": "session.create"},
                )
        with self.db.connection() as connection:
            marker = connection.execute(
                "SELECT 1 FROM audit_source_marker WHERE marker_id='source-change'"
            ).fetchone()
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-caller-rollback'"
            ).fetchone()
            self.assertIsNone(marker)
            self.assertIsNone(event)


    def test_duplicate_audit_event_id_fails_without_overwriting_original(self):
        with self.db.connection() as connection:
            AuditJournal.append(
                connection, event_id="evt-duplicate-id", event_class="SECURITY",
                event_type="session.created", metadata={"action": "session.create"},
            )
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db.connection() as connection:
                AuditJournal.append(
                    connection, event_id="evt-duplicate-id", event_class="SECURITY",
                    event_type="session.revoked", metadata={"action": "session.revoke"},
                )
        with self.db.connection() as connection:
            rows = connection.execute(
                "SELECT event_type FROM audit_events WHERE event_id='evt-duplicate-id'"
            ).fetchall()
            self.assertEqual([row["event_type"] for row in rows], ["session.created"])


    def test_legal_hold_id_is_bounded_for_audit_event_identity(self):
        with self.db.connection() as connection:
            with self.assertRaisesRegex(ValueError, "hold_id must be"):
                AuditJournal.place_legal_hold(
                    connection, hold_id="h" * 116,
                    selector={"event_class": "SECURITY"},
                    actor_type="OWNER", actor_ref="owner-1",
                )

    def test_legal_hold_selector_rejects_oversized_event_id(self):
        with self.assertRaisesRegex(ValueError, "event_id must be"):
            AuditJournal._validate_hold_selector({"event_id": "e" * 129})

    def test_legal_hold_selector_validates_bounded_fields_and_normalizes_range(self):
        valid = AuditJournal._validate_hold_selector({
            "event_class": "SECURITY",
            "from": "2026-01-01T03:00:00+03:00",
            "to": "2026-01-02T00:00:00Z",
            "opaque_ref": {"device_ref": "device-1"},
        })
        self.assertEqual(valid["from"], "2026-01-01T00:00:00.000Z")
        self.assertEqual(valid["opaque_ref"], {"device_ref": "device-1"})
        invalid = [
            {},
            {"event_class": "UNKNOWN"},
            {"event_class": ["SECURITY"]},
            {"from": "2026-01-01T00:00:00Z"},
            {"from": "2026-01-01T00:00:00", "to": "2026-01-02T00:00:00Z"},
            {"from": "2026-01-02T00:00:00Z", "to": "2026-01-01T00:00:00Z"},
            {"opaque_ref": {"device_ref": "d1", "actor_ref": "a1"}},
            {"opaque_ref": {"password": "secret"}},
            {"event_id": ""},
            {"unsupported": "value"},
        ]
        for selector in invalid:
            with self.subTest(selector=selector):
                with self.assertRaises(ValueError):
                    AuditJournal._validate_hold_selector(selector)

    def test_legal_hold_release_is_owner_only_and_idempotent(self):
        with self.db.connection() as connection:
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-release-1",
                selector={"event_class": "SECURITY"},
                actor_type="OWNER", actor_ref="owner-1",
            )
        with self.db.connection() as connection:
            with self.assertRaises(PermissionError):
                AuditJournal.release_legal_hold(
                    connection, hold_id="hold-release-1",
                    actor_type="AUDITOR", actor_ref="auditor-1",
                )
        with self.db.connection() as connection:
            self.assertTrue(AuditJournal.release_legal_hold(
                connection, hold_id="hold-release-1",
                actor_type="OWNER", actor_ref="owner-1",
                released_at="2026-12-17T10:00:00+00:00",
            ))
        with self.db.connection() as connection:
            self.assertFalse(AuditJournal.release_legal_hold(
                connection, hold_id="hold-release-1",
                actor_type="OWNER", actor_ref="owner-2",
                released_at="2026-12-18T10:00:00Z",
            ))
            hold = connection.execute(
                "SELECT released_at,released_by FROM audit_legal_holds WHERE hold_id='hold-release-1'"
            ).fetchone()
            self.assertEqual(hold["released_at"], "2026-12-17T10:00:00.000Z")
            self.assertEqual(hold["released_by"], "owner-1")
            events = connection.execute(
                "SELECT event_type FROM audit_events WHERE event_id='hold-release:hold-release-1'"
            ).fetchall()
            self.assertEqual([row["event_type"] for row in events], ["audit.legal_hold.released"])

    def test_legal_hold_release_rejects_non_string_timestamp(self):
        with self.db.connection() as connection:
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-bad-time",
                selector={"event_class": "SECURITY"},
                actor_type="OWNER", actor_ref="owner-1",
            )
            with self.assertRaisesRegex(ValueError, "released_at must be"):
                AuditJournal.release_legal_hold(
                    connection, hold_id="hold-bad-time",
                    actor_type="OWNER", actor_ref="owner-1", released_at=123,
                )

    def test_legal_hold_release_rejects_unknown_hold_without_audit_event(self):
        with self.db.connection() as connection:
            with self.assertRaises(KeyError):
                AuditJournal.release_legal_hold(
                    connection, hold_id="hold-does-not-exist",
                    actor_type="OWNER", actor_ref="owner-1",
                    released_at="2026-12-17T10:00:00Z",
                )
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='hold-release:hold-does-not-exist'"
            ).fetchone()
            self.assertIsNone(event)

    def test_legal_hold_release_rolls_back_with_caller_transaction(self):
        with self.db.connection() as connection:
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-release-rollback",
                selector={"event_id": "evt-1"},
                actor_type="OWNER", actor_ref="owner-1",
            )
        with self.assertRaises(RuntimeError):
            with self.db.connection() as connection:
                self.assertTrue(AuditJournal.release_legal_hold(
                    connection, hold_id="hold-release-rollback",
                    actor_type="OWNER", actor_ref="owner-1",
                    released_at="2026-12-17T10:00:00Z",
                ))
                raise RuntimeError("rollback release")
        with self.db.connection() as connection:
            hold = connection.execute(
                "SELECT released_at FROM audit_legal_holds WHERE hold_id='hold-release-rollback'"
            ).fetchone()
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='hold-release:hold-release-rollback'"
            ).fetchone()
            self.assertIsNone(hold["released_at"])
            self.assertIsNone(event)

if __name__ == "__main__":
    unittest.main()
