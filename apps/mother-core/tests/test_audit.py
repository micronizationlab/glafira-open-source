from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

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

    def _append_expired_event(self, connection, event_id, *, metadata=None, occurred_at="2024-01-01T00:00:00Z"):
        AuditJournal.append(
            connection, event_id=event_id, event_class="SECURITY",
            event_type="security.test_event",
            metadata=metadata or {"actor_type": "OWNER", "action": "test.event"},
            occurred_at=occurred_at,
        )

    def test_purge_expired_respects_active_hold_and_exact_retention_deadline(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._append_expired_event(connection, "evt-held")
            self._append_expired_event(connection, "evt-expired")
            self._append_expired_event(
                connection, "evt-recent", occurred_at="2026-12-16T00:00:00Z"
            )
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-purge-1", selector={"event_id": "evt-held"},
                actor_type="OWNER", actor_ref="owner-1",
            )
            exact_expiry = connection.execute(
                "SELECT retention_until FROM audit_events WHERE event_id='evt-expired'"
            ).fetchone()["retention_until"]
            purged = AuditJournal.purge_expired(
                connection, purge_id="purge-run-1", now=exact_expiry
            )
            self.assertEqual(purged, 1)
            held = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-held'"
            ).fetchone()
            expired = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-expired'"
            ).fetchone()
            recent = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-recent'"
            ).fetchone()
            trigger = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='audit_events_no_delete'"
            ).fetchone()
            purge_event = connection.execute(
                "SELECT metadata_json FROM audit_events WHERE event_id='audit-retention-purge:purge-run-1'"
            ).fetchone()
            self.assertIsNotNone(held)
            self.assertIsNone(expired)
            self.assertIsNotNone(recent)
            self.assertIsNotNone(trigger)
            self.assertEqual(
                json.loads(purge_event["metadata_json"])["reason_code"], "expired_records:1"
            )

        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self.assertTrue(AuditJournal.release_legal_hold(
                connection, hold_id="hold-purge-1",
                actor_type="OWNER", actor_ref="owner-1",
                released_at="2026-12-17T00:00:00Z",
            ))
            purged = AuditJournal.purge_expired(
                connection, purge_id="purge-run-2", now=exact_expiry
            )
            self.assertEqual(purged, 1)
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-held'"
            ).fetchone())

    def test_purge_matches_active_hold_opaque_reference_and_time_range(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._append_expired_event(
                connection, "evt-opaque-held",
                metadata={"actor_type": "OWNER", "actor_ref": "actor-1", "action": "test.event"},
            )
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-opaque-1",
                selector={
                    "from": "2024-01-01T00:00:00Z",
                    "to": "2024-01-02T00:00:00Z",
                    "opaque_ref": {"actor_ref": "actor-1"},
                },
                actor_type="OWNER", actor_ref="owner-1",
            )
            purged = AuditJournal.purge_expired(
                connection, purge_id="purge-opaque-1", now="2026-12-17T00:00:00Z"
            )
            self.assertEqual(purged, 0)
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-opaque-held'"
            ).fetchone())

    def test_purge_respects_distinct_security_and_authority_retention_periods(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            AuditJournal.append(
                connection, event_id="evt-security-366d", event_class="SECURITY",
                event_type="security.expired", metadata={"actor_type": "OWNER"},
                occurred_at="2025-12-16T00:00:00Z",
            )
            AuditJournal.append(
                connection, event_id="evt-authority-six-years", event_class="AUTHORITY",
                event_type="authority.not_expired", metadata={"actor_type": "OWNER"},
                occurred_at="2020-12-17T00:00:00Z",
            )
            purged = AuditJournal.purge_expired(
                connection, purge_id="purge-retention-class-check",
                now="2026-12-17T00:00:00Z",
            )
            self.assertEqual(purged, 1)
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-security-366d'"
            ).fetchone())
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-authority-six-years'"
            ).fetchone())

    def test_purge_fails_closed_on_corrupt_active_hold_selector(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._append_expired_event(connection, "evt-corrupt-hold")
            connection.execute(
                "INSERT INTO audit_legal_holds VALUES(?,?,?,?,?,?)",
                ("hold-corrupt", '{"unknown":"value"}', "2026-12-17T00:00:00Z", None, "owner-1", None),
            )
            with self.assertRaises(ValueError):
                AuditJournal.purge_expired(
                    connection, purge_id="purge-corrupt-hold",
                    now="2026-12-17T00:00:00Z",
                )
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-corrupt-hold'"
            ).fetchone())

    def test_purge_rejects_naive_or_invalid_clock_values(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(ValueError, "timezone-aware"):
                AuditJournal.purge_expired(
                    connection, purge_id="purge-naive-time", now="2026-12-17T00:00:00"
                )
            with self.assertRaisesRegex(ValueError, "purge_id"):
                AuditJournal.purge_expired(
                    connection, purge_id="", now="2026-12-17T00:00:00Z"
                )
            with self.assertRaisesRegex(ValueError, "ISO-8601"):
                AuditJournal.purge_expired(
                    connection, purge_id="purge-empty-time", now=""
                )

    def test_purge_requires_caller_transaction_and_purge_id_is_idempotent(self):
        with self.db.connection() as connection:
            self._append_expired_event(connection, "evt-idempotent-purge")
            connection.commit()
            with self.assertRaisesRegex(RuntimeError, "caller-owned transaction"):
                AuditJournal.purge_expired(
                    connection, purge_id="purge-idempotent-1", now="2026-12-17T00:00:00Z"
                )
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self.assertEqual(AuditJournal.purge_expired(
                connection, purge_id="purge-idempotent-1", now="2026-12-17T00:00:00Z"
            ), 1)
        with self.db.connection() as connection:
            self._append_expired_event(connection, "evt-added-after-purge")
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self.assertEqual(AuditJournal.purge_expired(
                connection, purge_id="purge-idempotent-1", now="2026-12-17T00:00:00Z"
            ), 0)
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-added-after-purge'"
            ).fetchone())

    def test_purge_delete_failure_rolls_back_rows_and_restores_append_only_trigger(self):
        with self.db.connection() as connection:
            self._append_expired_event(connection, "evt-delete-failure")
            connection.execute("""
                CREATE TRIGGER fail_audit_purge_delete
                BEFORE DELETE ON audit_events
                BEGIN SELECT RAISE(ABORT, 'injected purge delete failure'); END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected purge delete failure"):
            with self.db.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                AuditJournal.purge_expired(
                    connection, purge_id="purge-delete-failure", now="2026-12-17T00:00:00Z"
                )
        with self.db.connection() as connection:
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-delete-failure'"
            ).fetchone())
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='audit-retention-purge:purge-delete-failure'"
            ).fetchone())
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='audit_events_no_delete'"
            ).fetchone())
            connection.execute("DROP TRIGGER fail_audit_purge_delete")
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self.assertEqual(AuditJournal.purge_expired(
                connection, purge_id="purge-delete-retry", now="2026-12-17T00:00:00Z"
            ), 1)

    def test_purge_audit_append_failure_rolls_back_deletion_and_trigger_state(self):
        with self.db.connection() as connection:
            self._append_expired_event(connection, "evt-audit-failure")
        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected purge audit append failure"),
        ):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "injected purge audit append failure"):
                with self.db.connection() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    AuditJournal.purge_expired(
                        connection, purge_id="purge-audit-failure", now="2026-12-17T00:00:00Z"
                    )
        with self.db.connection() as connection:
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-audit-failure'"
            ).fetchone())
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='audit-retention-purge:purge-audit-failure'"
            ).fetchone())
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='audit_events_no_delete'"
            ).fetchone())



    def test_purge_fails_closed_when_persisted_legal_hold_selector_is_corrupt(self):
        with self.db.connection() as connection:
            AuditJournal.append(
                connection, event_id="evt-corrupt-hold-preserved", event_class="SECURITY",
                event_type="security.test_event", metadata={"action": "test.event"},
                occurred_at="2024-01-01T00:00:00Z",
            )
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-corrupt-selector",
                selector={"event_class": "SECURITY"},
                actor_type="OWNER", actor_ref="owner-1",
            )
        with self.db.connection() as connection:
            connection.execute(
                "UPDATE audit_legal_holds SET selector_json=? WHERE hold_id=?",
                ('{"unsupported":"value"}', "hold-corrupt-selector"),
            )
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            with self.db.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                AuditJournal.purge_expired(
                    connection, purge_id="purge-corrupt-selector",
                    now="2026-01-01T00:00:00Z",
                )
        with self.db.connection() as connection:
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-corrupt-hold-preserved'"
            ).fetchone()
            trigger = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='audit_events_no_delete'"
            ).fetchone()
        self.assertIsNotNone(event)
        self.assertIsNotNone(trigger)



    def test_purge_uses_inclusive_retention_deadline_boundary(self):
        with self.db.connection() as connection:
            AuditJournal.append(
                connection, event_id="evt-retention-boundary", event_class="DELIVERY",
                event_type="delivery.test_event", metadata={"action": "delivery.test"},
                occurred_at="2025-01-01T00:00:00Z",
            )
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            before = AuditJournal.purge_expired(
                connection, purge_id="purge-before-boundary",
                now="2025-03-31T23:59:59.999Z",
            )
            self.assertEqual(before, 0)
            remains = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-retention-boundary'"
            ).fetchone()
            self.assertIsNotNone(remains)
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            removed = AuditJournal.purge_expired(
                connection, purge_id="purge-at-boundary",
                now="2025-04-01T00:00:00Z",
            )
            self.assertEqual(removed, 1)
            remains = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-retention-boundary'"
            ).fetchone()
            self.assertIsNone(remains)



    def test_purge_preserves_events_matching_any_active_hold(self):
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            AuditJournal.append(
                connection, event_id="evt-held-by-class", event_class="SECURITY",
                event_type="security.test_event",
                metadata={"actor_type": "OWNER", "actor_ref": "actor-class", "action": "test.event"},
                occurred_at="2024-01-01T00:00:00Z",
            )
            AuditJournal.append(
                connection, event_id="evt-held-by-reference", event_class="OPERATION",
                event_type="operation.test_event",
                metadata={"actor_type": "OWNER", "actor_ref": "actor-reference", "action": "test.event"},
                occurred_at="2024-01-01T00:00:00Z",
            )
            AuditJournal.append(
                connection, event_id="evt-not-held", event_class="DELIVERY",
                event_type="delivery.test_event",
                metadata={"actor_type": "OWNER", "actor_ref": "other-actor", "action": "test.event"},
                occurred_at="2024-01-01T00:00:00Z",
            )
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-by-class",
                selector={"event_class": "SECURITY"},
                actor_type="OWNER", actor_ref="owner-1",
            )
            AuditJournal.place_legal_hold(
                connection, hold_id="hold-by-reference",
                selector={"opaque_ref": {"actor_ref": "actor-reference"}},
                actor_type="OWNER", actor_ref="owner-1",
            )
            purged = AuditJournal.purge_expired(
                connection, purge_id="purge-multiple-holds",
                now="2026-12-17T00:00:00Z",
            )
            self.assertEqual(purged, 1)
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-held-by-class'"
            ).fetchone())
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-held-by-reference'"
            ).fetchone())
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id='evt-not-held'"
            ).fetchone())



if __name__ == "__main__":
    unittest.main()

    def test_bridge_tls_operation_audit_metadata_is_bounded_and_allowlisted(self):
        metadata = {
            "operation_id": "a" * 32,
            "action": "bridge.tls.activate",
            "prior_generation": "b" * 32,
            "target_generation": "c" * 32,
            "request_fingerprint": "d" * 64,
            "outcome": "intent",
            "reason_code": None,
            "policy_revision": 1,
        }
        with self.db.connection() as connection:
            AuditJournal.append(
                connection,
                event_id=f"bridge-tls:{metadata['operation_id']}:intent",
                event_class="OPERATION",
                event_type="bridge.tls.operation.intent",
                metadata=metadata,
                policy_revision=1,
            )
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT metadata_json FROM audit_events WHERE event_id=?",
                (f"bridge-tls:{metadata['operation_id']}:intent",),
            ).fetchone()
            self.assertEqual(json.loads(row["metadata_json"]), metadata)

        for forbidden in ("bind_host", "bind_port", "private_key_pem", "certificate_pem", "raw_exception"):
            with self.subTest(forbidden=forbidden):
                with self.db.connection() as connection:
                    with self.assertRaises(ValueError):
                        AuditJournal.append(
                            connection,
                            event_id=f"bridge-tls:forbidden:{forbidden}",
                            event_class="OPERATION",
                            event_type="bridge.tls.operation.intent",
                            metadata={**metadata, forbidden: "must-not-be-stored"},
                        )
