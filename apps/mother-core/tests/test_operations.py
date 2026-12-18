from __future__ import annotations

import hashlib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from pathlib import Path

from glafira_core.database import Database, SCHEMA_VERSION
import glafira_core.operations as operations_module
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
            "device_id": "device-0123456789ABCDEF",
            "session_id": "s_ABCDEFGHIJKLMNOPQRSTUVWX",
            "domain": "notes",
            "aggregate_id": "note-1",
            "operation_type": "note.create",
            "schema_version": 1,
            "payload": {"text": "hello", "labels": ["work"]},
            "base_version": 0,
            "device_sequence": 1,
        }
        values.update(overrides)
        return self.journal.record(**values)

    def test_schema_v19_preserves_bridge_feed_generation(self) -> None:
        self.assertEqual(SCHEMA_VERSION, 24)
        with self.database.connection() as connection:
            tables = {
                row["name"]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        self.assertTrue({
            "operation_log", "operation_tombstones", "owner_credentials", "auth_sessions",
            "device_operation_grants", "shared_entities", "shared_change_log",
            "shared_change_feed_metadata",
        } <= tables)
        with self.database.connection() as connection:
            columns = {
                row["name"] for row in connection.execute(
                    "PRAGMA table_info(shared_change_feed_metadata)"
                )
            }
            generation = connection.execute(
                "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()["feed_generation"]
        self.assertIn("feed_generation", columns)
        self.assertRegex(generation, r"^[0-9a-f]{32}$")

    def test_migrate_v16_to_v18_assigns_feed_generation(self) -> None:
        with self.database.connection() as connection:
            connection.execute("DROP TABLE owner_memory_versions")
            connection.execute("DROP TABLE owner_memory_entries")
            connection.execute("ALTER TABLE shared_change_feed_metadata DROP COLUMN feed_generation")
            connection.execute("UPDATE core_metadata SET value='16' WHERE key='schema_version'")
            connection.execute("PRAGMA user_version = 16")
        self.database.initialize()
        with self.database.connection() as connection:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            generation = connection.execute(
                "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()["feed_generation"]
        self.assertEqual(version, 23)
        self.assertRegex(generation, r"^[0-9a-f]{32}$")
        self.database.initialize()
        with self.database.connection() as connection:
            after_restart = connection.execute(
                "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()["feed_generation"]
        self.assertEqual(after_restart, generation)

    def test_identity_generated_device_and_session_identifiers_are_accepted(self) -> None:
        underscore_device = "_" + "A" * 23
        underscore_session = "s_" + "A" * 22 + "_-"
        underscore_operation = self.record(
            device_id=underscore_device,
            session_id=underscore_session,
        )
        self.assertEqual(underscore_operation.device_id, underscore_device)
        self.assertEqual(underscore_operation.session_id, underscore_session)

        hyphen_device = "-" + "B" * 23
        hyphen_operation = self.record(
            operation_id="op-hyphen",
            idempotency_key="idem-hyphen",
            device_id=hyphen_device,
            session_id="s_" + "B" * 24,
        )
        self.assertEqual(hyphen_operation.device_id, hyphen_device)

    def test_invalid_device_or_session_reference_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "device_id"):
            self.record(device_id="device-1")
        with self.assertRaisesRegex(ValueError, "session_id"):
            self.record(session_id="session-1")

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
        second = self.record()
        self.assertEqual(first.operation_id, second.operation_id)
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM operation_log").fetchone()[0], 1
            )

    def test_payload_is_deep_snapshotted_before_validation_and_serialization(self) -> None:
        payload = {"text": "safe", "labels": ["original"]}
        original_json = operations_module._json

        def mutate_caller_payload(snapshot, **kwargs):
            payload["labels"][0] = "Bearer abcdefghijklmnop"
            return original_json(snapshot, **kwargs)

        with patch("glafira_core.operations._json", side_effect=mutate_caller_payload):
            operation = self.record(payload=payload)

        self.assertEqual(payload["labels"], ["Bearer abcdefghijklmnop"])
        self.assertEqual(operation.payload, {"text": "safe", "labels": ["original"]})

    def test_legacy_idempotent_replay_precedes_current_schema_validation(self) -> None:
        legacy_payload = {"legacy_field": "previously accepted"}
        with patch("glafira_core.operations.validate_operation_payload"):
            original = self.record(payload=legacy_payload)

        replay = self.record(payload=legacy_payload)
        self.assertEqual(replay.operation_id, original.operation_id)
        self.assertEqual(replay.payload, legacy_payload)

    def test_opaque_owner_scope_binds_new_fingerprint_without_replacing_database_owner(self) -> None:
        scope = "owner_" + "A" * 32
        operation = self.record(owner_scope_id=scope)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT owner_id, request_fingerprint FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()
        self.assertEqual(row["owner_id"], "owner-1")
        self.assertEqual(row["request_fingerprint"], operation.request_fingerprint)

        replay = self.record(owner_scope_id=scope)
        self.assertEqual(replay.request_fingerprint, operation.request_fingerprint)
        with self.assertRaises(OperationConflict):
            self.record(owner_scope_id="owner_" + "B" * 32)

    def test_invalid_owner_scope_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "owner_scope_id"):
            self.record(owner_scope_id="internal-owner-id")

    def test_legacy_internal_owner_fingerprint_remains_replayable(self) -> None:
        # Simulate a row written before the authenticated opaque scope was
        # introduced. The first exact replay after upgrade returns that receipt.
        original = self.record()
        replay = self.record(owner_scope_id="owner_" + "C" * 32)
        self.assertEqual(replay.operation_id, original.operation_id)
        self.assertEqual(replay.request_fingerprint, original.request_fingerprint)

    def test_different_operation_id_for_same_key_conflicts(self) -> None:
        self.record()
        with self.assertRaises(OperationConflict):
            self.record(operation_id="op-retry")

    def test_changed_content_for_same_key_conflicts(self) -> None:
        self.record()
        with self.assertRaises(OperationConflict):
            self.record(operation_id="op-2", payload={"text": "changed"})

    def test_idempotent_retry_survives_session_renewal(self) -> None:
        first = self.record()
        replay = self.record(session_id="s_ABCDEFGHIJKLMNOPQRSTUV_-")
        self.assertEqual(replay.operation_id, first.operation_id)
        self.assertEqual(replay.session_id, "s_ABCDEFGHIJKLMNOPQRSTUVWX")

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
        with self.database.connection() as connection:
            note = connection.execute(
                "SELECT body FROM notes WHERE note_id='note-1'"
            ).fetchone()
            receipt = connection.execute(
                "SELECT status, result_json, committed_at FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()
        self.assertEqual(note["body"], "hello")
        self.assertEqual(receipt["status"], "applied")
        self.assertIsNotNone(receipt["result_json"])
        self.assertIsNotNone(receipt["committed_at"])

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
        operation = self.record(operation_type="note.delete", payload={})

        def delete(connection, record):
            OperationJournal.add_tombstone(connection, record)
            return {"deleted": True}

        applied = self.journal.apply(operation.operation_id, delete)
        self.assertEqual(applied.status, "applied")
        self.assertTrue(self.journal.is_tombstoned(domain="notes", aggregate_id="note-1"))
        with self.database.connection() as connection:
            tombstone = connection.execute(
                "SELECT operation_id, base_version, device_sequence FROM operation_tombstones "
                "WHERE domain='notes' AND aggregate_id='note-1'"
            ).fetchone()
            receipt = connection.execute(
                "SELECT status, committed_at FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()
        self.assertEqual(tombstone["operation_id"], operation.operation_id)
        self.assertEqual(tombstone["base_version"], operation.base_version)
        self.assertEqual(tombstone["device_sequence"], operation.device_sequence)
        self.assertEqual(receipt["status"], "applied")
        self.assertIsNotNone(receipt["committed_at"])

    def test_quarantine_is_terminal(self) -> None:
        operation = self.record()
        quarantined = self.journal.quarantine(operation.operation_id, "permission_denied")
        self.assertEqual(quarantined.status, "quarantined")
        with self.assertRaises(OperationNotReplayable):
            self.journal.apply(operation.operation_id, lambda connection, record: {})

    def test_apply_rejects_write_grant_when_session_scope_is_absent(self) -> None:
        device_id = "device-0123456789ABCDEF"
        session_id = "s_ABCDEFGHIJKLMNOPQRSTUVWX"
        token_hash = hashlib.sha256(b"test-device-session-token").hexdigest()
        timestamp = "2026-12-17T00:00:00.000Z"
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO owner_credentials(
                       singleton_id, password_hash, created_at, updated_at
                   ) VALUES (1, 'test-only-verifier', ?, ?)""",
                (timestamp, timestamp),
            )
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint,
                       status, created_at, approved_at
                   ) VALUES (?, 'test device', 'test-public-key', 'test-fingerprint',
                             'trusted', ?, ?)""",
                (device_id, timestamp, timestamp),
            )
            connection.execute(
                """INSERT INTO device_sessions(
                       session_id, owner_id, device_id, token_hash, scopes_json,
                       created_at, expires_at
                   ) VALUES (?, 1, ?, ?, '["device:session:self"]', ?, '2099-01-01T00:00:00.000Z')""",
                (session_id, device_id, token_hash, timestamp),
            )
            connection.execute(
                """INSERT INTO device_operation_grants(device_id, granted_at, revoked_at)
                   VALUES (?, ?, NULL)""",
                (device_id, timestamp),
            )

        operation = self.record(
            operation_id="op-missing-session-scope",
            idempotency_key="idem-missing-session-scope",
            owner_id="1",
            device_id=device_id,
            session_id=session_id,
            require_device_write_grant=False,
        )
        handler_calls = []
        result = self.journal.apply(
            operation.operation_id,
            lambda connection, record: handler_calls.append(record.operation_id) or {"applied": True},
            require_device_write_grant=True,
            authorized_session_id=session_id,
        )
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "permission_revoked")
        self.assertEqual(handler_calls, [])


    def test_apply_rejects_expired_absolute_device_session_with_live_short_ttl(self) -> None:
        device_id = "device-0123456789ABCDEF"
        session_id = "s_ABCDEFGHIJKLMNOPQRSTUVWX"
        now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
        created_at = operations_module._stamp(now - timedelta(days=7))
        expires_at = operations_module._stamp(now + timedelta(hours=1))
        absolute_expires_at = operations_module._stamp(now - timedelta(seconds=1))
        token_hash = hashlib.sha256(b"expired-family-token").hexdigest()
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO owner_credentials(
                       singleton_id, password_hash, created_at, updated_at
                   ) VALUES (1, 'test-only-verifier', ?, ?)""",
                (created_at, created_at),
            )
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint,
                       status, created_at, approved_at
                   ) VALUES (?, 'test device', 'test-public-key', 'test-fingerprint',
                             'trusted', ?, ?)""",
                (device_id, created_at, created_at),
            )
            connection.execute(
                """INSERT INTO device_sessions(
                       session_id, owner_id, device_id, token_hash, scopes_json,
                       created_at, expires_at, absolute_expires_at
                   ) VALUES (?, 1, ?, ?, '["device:operations:write"]', ?, ?, ?)""",
                (session_id, device_id, token_hash, created_at, expires_at, absolute_expires_at),
            )
            connection.execute(
                """INSERT INTO device_operation_grants(device_id, granted_at, revoked_at)
                   VALUES (?, ?, NULL)""",
                (device_id, created_at),
            )

        operation = self.record(
            operation_id="op-expired-absolute-family",
            idempotency_key="idem-expired-absolute-family",
            owner_id="1",
            device_id=device_id,
            session_id=session_id,
        )
        handler_calls = []
        with patch.object(operations_module, "_now", return_value=now):
            result = self.journal.apply(
                operation.operation_id,
                lambda connection, record: handler_calls.append(record.operation_id) or {"applied": True},
                require_device_write_grant=True,
                authorized_session_id=session_id,
            )
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "permission_revoked")
        self.assertEqual(handler_calls, [])
        self.assertIsNone(result.result)
        self.assertIsNone(result.committed_at)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT result_json, committed_at FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()
        self.assertIsNone(row["result_json"])
        self.assertIsNone(row["committed_at"])

    def test_apply_fails_closed_for_missing_or_invalid_absolute_device_deadline(self) -> None:
        device_id = "device-0123456789ABCDEF"
        now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
        created_at = operations_module._stamp(now - timedelta(days=1))
        expires_at = operations_module._stamp(now + timedelta(hours=1))
        invalid_deadlines = (None, "", "not-a-timestamp", "2026-12-18T00:00:00")
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO owner_credentials(
                       singleton_id, password_hash, created_at, updated_at
                   ) VALUES (1, 'test-only-verifier', ?, ?)""",
                (created_at, created_at),
            )
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint,
                       status, created_at, approved_at
                   ) VALUES (?, 'test device', 'test-public-key', 'test-fingerprint',
                             'trusted', ?, ?)""",
                (device_id, created_at, created_at),
            )
            connection.execute(
                """INSERT INTO device_operation_grants(device_id, granted_at, revoked_at)
                   VALUES (?, ?, NULL)""",
                (device_id, created_at),
            )
            for index, deadline in enumerate(invalid_deadlines):
                session_id = "s_" + chr(ord("A") + index) * 24
                token_hash = hashlib.sha256(f"invalid-deadline-{index}".encode()).hexdigest()
                connection.execute(
                    """INSERT INTO device_sessions(
                           session_id, owner_id, device_id, token_hash, scopes_json,
                           created_at, expires_at, absolute_expires_at
                       ) VALUES (?, 1, ?, ?, '["device:operations:write"]', ?, ?, ?)""",
                    (session_id, device_id, token_hash, created_at, expires_at, deadline),
                )

        for index, _deadline in enumerate(invalid_deadlines):
            session_id = "s_" + chr(ord("A") + index) * 24
            operation = self.record(
                operation_id=f"op-invalid-absolute-{index}",
                idempotency_key=f"idem-invalid-absolute-{index}",
                owner_id="1",
                device_id=device_id,
                session_id=session_id,
                device_sequence=index + 1,
            )
            handler_calls = []
            with self.subTest(deadline=_deadline), patch.object(
                operations_module, "_now", return_value=now
            ):
                result = self.journal.apply(
                    operation.operation_id,
                    lambda connection, record: handler_calls.append(record.operation_id) or {"applied": True},
                    require_device_write_grant=True,
                    authorized_session_id=session_id,
                )
            self.assertEqual(result.status, "quarantined")
            self.assertEqual(result.failure_code, "permission_revoked")
            self.assertEqual(handler_calls, [])
            self.assertIsNone(result.result)
            self.assertIsNone(result.committed_at)

    def test_operation_captures_current_policy_revision(self) -> None:
        operation = self.record()
        with self.database.connection() as connection:
            current = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            stored = connection.execute(
                "SELECT policy_revision FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()["policy_revision"]
        self.assertEqual(operation.policy_revision, current)
        self.assertEqual(stored, current)

    def test_policy_revision_change_after_admission_blocks_effect_and_success_receipt(self) -> None:
        operation = self.record()
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1"
            )
        handler_calls = []

        def handler(_connection, record):
            handler_calls.append(record.operation_id)
            return {"applied": True}

        result = self.journal.apply(operation.operation_id, handler)
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "policy_version_mismatch")
        self.assertEqual(handler_calls, [])
        self.assertIsNone(result.result)
        self.assertIsNone(result.committed_at)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT status, result_json, committed_at, failure_code FROM operation_log WHERE operation_id=?",
                (operation.operation_id,),
            ).fetchone()
        self.assertEqual(row["status"], "quarantined")
        self.assertEqual(row["failure_code"], "policy_version_mismatch")
        self.assertIsNone(row["result_json"])
        self.assertIsNone(row["committed_at"])

    def test_unbound_legacy_operation_revision_is_rejected(self) -> None:
        operation = self.record()
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE operation_log SET policy_revision=0 WHERE operation_id=?",
                (operation.operation_id,),
            )
        handler_calls = []
        result = self.journal.apply(
            operation.operation_id,
            lambda _connection, record: handler_calls.append(record.operation_id) or {"ok": True},
        )
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "policy_version_mismatch")
        self.assertEqual(handler_calls, [])
        self.assertIsNone(result.result)
        self.assertIsNone(result.committed_at)

    def test_policy_revision_triggers_on_authorization_state_not_device_activity(self) -> None:
        timestamp = "2026-12-17T00:00:00.000Z"
        device_id = "device-0123456789ABCDEF"
        with self.database.connection() as connection:
            before = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint, status, created_at
                   ) VALUES (?, 'test device', 'public-key-v1', 'fingerprint-v1', 'pending', ?)""",
                (device_id, timestamp),
            )
            after_insert = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            connection.execute(
                "UPDATE trusted_devices SET last_seen_at=? WHERE device_id=?",
                (timestamp, device_id),
            )
            after_activity = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            connection.execute(
                "UPDATE trusted_devices SET status='trusted', approved_at=? WHERE device_id=?",
                (timestamp, device_id),
            )
            after_trust = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            connection.execute(
                "INSERT INTO device_operation_grants(device_id, granted_at) VALUES (?, ?)",
                (device_id, timestamp),
            )
            after_grant = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
            connection.execute(
                "UPDATE device_operation_grants SET revoked_at=? WHERE device_id=?",
                (timestamp, device_id),
            )
            after_revoke = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
        self.assertGreater(after_insert, before)
        self.assertEqual(after_activity, after_insert)
        self.assertGreater(after_trust, after_activity)
        self.assertGreater(after_grant, after_trust)
        self.assertGreater(after_revoke, after_grant)

    def test_policy_ruleset_upgrade_advances_revision_once(self) -> None:
        with self.database.connection() as connection:
            before = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()["revision"]
        with patch("glafira_core.database.POLICY_RULESET_REVISION", 2):
            self.database.initialize()
            with self.database.connection() as connection:
                first = connection.execute(
                    "SELECT revision, ruleset_revision FROM policy_revision_state WHERE singleton_id=1"
                ).fetchone()
            self.database.initialize()
            with self.database.connection() as connection:
                second = connection.execute(
                    "SELECT revision, ruleset_revision FROM policy_revision_state WHERE singleton_id=1"
                ).fetchone()
        self.assertEqual(first["revision"], before + 1)
        self.assertEqual(first["ruleset_revision"], 2)
        self.assertEqual(second["revision"], first["revision"])

    def test_policy_revision_unavailable_fails_closed(self) -> None:
        operation = self.record()
        with self.database.connection() as connection:
            connection.execute("DELETE FROM policy_revision_state WHERE singleton_id=1")
        handler_calls = []
        result = self.journal.apply(
            operation.operation_id,
            lambda _connection, record: handler_calls.append(record.operation_id) or {"ok": True},
        )
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "policy_revision_unavailable")
        self.assertEqual(handler_calls, [])
        self.assertIsNone(result.result)

    def test_unknown_operation(self) -> None:
        with self.assertRaises(OperationNotFound):
            self.journal.get("missing")

    def test_payload_rejects_nan_and_oversize(self) -> None:
        with self.assertRaises(ValueError):
            self.record(payload={"n": float("nan")})
        with self.assertRaises(ValueError):
            self.record(payload={"x": "x" * (64 * 1024)})

    def test_secret_bearing_payload_fields_are_rejected(self) -> None:
        for payload in (
            {"access_token": "secret-value"},
            {"nested": {"privateKey": "secret-value"}},
            {"Authorization": "Bearer secret-value"},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.record(payload=payload)

    def test_causal_metadata_is_required_and_validated(self) -> None:
        with self.assertRaises(ValueError):
            self.record(device_sequence=0)
        with self.assertRaises(ValueError):
            self.record(base_version=-1)

    def test_valid_payload_near_64_kib_is_not_rejected_by_fingerprint_metadata(self) -> None:
        from glafira_core.operations import MAX_OPERATION_PAYLOAD_BYTES

        payload_size = MAX_OPERATION_PAYLOAD_BYTES - len(b'{"text":""}')
        operation = self.record(payload={"text": "x" * payload_size})
        self.assertEqual(operation.status, "pending")

    def test_tombstone_quarantines_stale_operation_inside_apply_transaction(self) -> None:
        deletion = self.record(operation_type="note.delete", payload={})

        def delete(connection, record):
            OperationJournal.add_tombstone(connection, record)
            return {"deleted": True}

        self.journal.apply(deletion.operation_id, delete)
        stale = self.record(
            operation_id="op-stale",
            idempotency_key="idem-stale",
            operation_type="note.update",
            base_version=0,
            device_sequence=2,
        )
        handler_calls = []

        def stale_write(connection, record):
            handler_calls.append(record.operation_id)
            return {"updated": True}

        result = self.journal.apply(stale.operation_id, stale_write)
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "aggregate_tombstoned")
        self.assertEqual(handler_calls, [])

    def test_get_marks_expired_pending_operation_terminal(self) -> None:
        operation = self.record()
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE operation_log SET expires_at='2000-01-01T00:00:00.000Z' WHERE operation_id=?",
                (operation.operation_id,),
            )
        expired = self.journal.get(operation.operation_id)
        self.assertEqual(expired.status, "expired")
        with self.assertRaises(OperationNotReplayable):
            self.journal.apply(operation.operation_id, lambda connection, record: {})

    def test_cleanup_removes_expired_receipts_but_preserves_tombstones(self) -> None:
        operation = self.record(operation_type="note.delete", payload={})

        def delete(connection, record):
            OperationJournal.add_tombstone(connection, record)
            return {"deleted": True}

        self.journal.apply(operation.operation_id, delete)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE operation_log SET expires_at='2000-01-01T00:00:00.000Z' WHERE operation_id=?",
                (operation.operation_id,),
            )
        self.assertEqual(self.journal.cleanup_expired(), 1)
        with self.assertRaises(OperationNotFound):
            self.journal.get(operation.operation_id)
        self.assertTrue(self.journal.is_tombstoned(domain="notes", aggregate_id="note-1"))


if __name__ == "__main__":
    unittest.main()
