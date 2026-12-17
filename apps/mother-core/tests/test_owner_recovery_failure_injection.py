from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from glafira_core.database import Database
from glafira_core.audit import AuditJournal
from glafira_core.notifications import NotificationOutbox
from glafira_core.identity import IdentityOwnerRecoveryTooEarlyError, IdentityStore
import glafira_core.identity as identity_module


_PASSWORD = "a sufficiently long owner password"
_NEW_PASSWORD = "a different sufficiently long password"
_DAY_NS = 24 * 60 * 60 * 1_000_000_000


class OwnerRecoveryFailureInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "owner-recovery-faults.sqlite3")
        self.database.initialize()
        self.store = IdentityStore(self.database)
        self.recovery_key = self.store.setup_owner(_PASSWORD)
        self.owner_token = self.store.authenticate(_PASSWORD)
        self.assertIsInstance(self.owner_token, str)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _pending_value(self) -> str | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_recovery_pending'"
            ).fetchone()
        return str(row["value"]) if row is not None else None

    def _receipt_value(self) -> str | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_recovery_last_receipt'"
            ).fetchone()
        return str(row["value"]) if row is not None else None


    def _add_trusted_device(
        self, device_id: str = "device_recovery_notify_01", *, valid_key: bool = False
    ):
        occurred_at = identity_module._stamp()
        private_key = Ed25519PrivateKey.generate() if valid_key else None
        if private_key is None:
            public_key = "test-public-key"
            fingerprint = "f" * 64
        else:
            public_bytes = private_key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            )
            public_key = base64.b64encode(public_bytes).decode("ascii")
            fingerprint = hashlib.sha256(public_bytes).hexdigest()
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint, status,
                       created_at, approved_at, revoked_at, last_seen_at
                   ) VALUES (?, ?, ?, ?, 'trusted', ?, ?, NULL, NULL)""",
                (
                    device_id, "Recovery notification device", public_key,
                    fingerprint, occurred_at, occurred_at,
                ),
            )
        return device_id, private_key

    def test_start_insert_failure_leaves_no_partial_pending_state(self) -> None:
        recovery_id = "1" * 32
        with self.database.connection() as connection:
            connection.execute(
                """CREATE TRIGGER inject_owner_recovery_start_failure
                   BEFORE INSERT ON core_metadata
                   WHEN NEW.key='owner_recovery_pending'
                   BEGIN SELECT RAISE(ABORT, 'injected recovery-start failure'); END"""
            )

        with patch.object(identity_module.time, "monotonic_ns", return_value=10_000_000_000):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.start_owner_recovery(self.recovery_key, recovery_id)

        self.assertIsNone(self._pending_value())
        with self.database.connection() as connection:
            challenge = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_recovery_challenge'"
            ).fetchone()
        self.assertIsNone(challenge)
        self.assertIsNone(self._receipt_value())

        with self.database.connection() as connection:
            connection.execute("DROP TRIGGER inject_owner_recovery_start_failure")
        with patch.object(identity_module.time, "monotonic_ns", return_value=10_000_000_000):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
        self.assertIsNotNone(started)
        self.assertEqual(started["recovery_id"], recovery_id)
        self.assertEqual(started["remaining_seconds"], 86400)

    def test_completion_failure_rolls_back_password_sessions_pending_and_receipt(self) -> None:
        recovery_id = "2" * 32
        now = [20_000_000_000]
        token_hash = hashlib.sha256(self.owner_token.encode("utf-8")).hexdigest()
        with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
            self.assertIsNotNone(started)
            now[0] += _DAY_NS

            with self.database.connection() as connection:
                original_password_hash = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["password_hash"]
                connection.execute(
                    """CREATE TRIGGER inject_owner_recovery_completion_failure
                       BEFORE UPDATE OF password_hash ON owner_credentials
                       BEGIN SELECT RAISE(ABORT, 'injected recovery-completion failure'); END"""
                )

            with self.assertRaises(sqlite3.IntegrityError):
                self.store.complete_owner_recovery(
                    self.recovery_key,
                    recovery_id,
                    _NEW_PASSWORD,
                )

            self.assertIsNotNone(self._pending_value())
            self.assertIsNone(self._receipt_value())
            with self.database.connection() as connection:
                current_password_hash = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["password_hash"]
                session = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()
            self.assertEqual(current_password_hash, original_password_hash)
            self.assertIsNone(session["revoked_at"])

            with self.database.connection() as connection:
                connection.execute("DROP TRIGGER inject_owner_recovery_completion_failure")
            completed = self.store.complete_owner_recovery(
                self.recovery_key,
                recovery_id,
                _NEW_PASSWORD,
            )
            self.assertIsNotNone(completed)
            self.assertEqual(completed["status"], "committed")
            replay = self.store.complete_owner_recovery(
                self.recovery_key,
                recovery_id,
                _NEW_PASSWORD,
            )
            self.assertIsNotNone(replay)
            self.assertEqual(replay["completed_at"], completed["completed_at"])
            self.assertEqual(replay["status"], "committed")
            with self.database.connection() as connection:
                session = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()
            self.assertIsNotNone(session["revoked_at"])
            self.assertIsNone(self._pending_value())

    def test_restart_after_challenge_invalidates_old_proof_and_restarts_delay(self) -> None:
        recovery_id = "3" * 32
        device_id = "device_recovery_fault_01"
        private_key = Ed25519PrivateKey.generate()
        public_bytes = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        public_key = base64.b64encode(public_bytes).decode("ascii")
        fingerprint = hashlib.sha256(public_bytes).hexdigest()
        occurred_at = identity_module._stamp()
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint, status,
                       created_at, approved_at, revoked_at, last_seen_at
                   ) VALUES (?, ?, ?, ?, 'trusted', ?, ?, NULL, NULL)""",
                (
                    device_id,
                    "Recovery failure-injection device",
                    public_key,
                    fingerprint,
                    occurred_at,
                    occurred_at,
                ),
            )

        now = [30_000_000_000]
        with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
            self.assertIsNotNone(started)
            now[0] += _DAY_NS
            challenge = self.store.create_owner_recovery_challenge(
                self.recovery_key,
                recovery_id,
                device_id,
            )
            self.assertIsNotNone(challenge)

            proof = base64.b64encode(
                private_key.sign(challenge["signing_message"].encode("utf-8"))
            ).decode("ascii")
            with patch.object(identity_module, "_RECOVERY_CLOCK_EPOCH", "simulated-restart-after-challenge"):
                with self.assertRaises(IdentityOwnerRecoveryTooEarlyError) as raised:
                    self.store.complete_owner_recovery(
                        self.recovery_key,
                        recovery_id,
                        _NEW_PASSWORD,
                        device_id,
                        challenge["challenge_id"],
                        proof,
                    )
                self.assertEqual(raised.exception.remaining_seconds, 86400)
                resumed = self.store.start_owner_recovery(self.recovery_key, recovery_id)
                self.assertIsNotNone(resumed)
                self.assertEqual(resumed["remaining_seconds"], 86400)

            self.assertIsNotNone(self._pending_value())
            self.assertIsNone(self._receipt_value())
            with self.database.connection() as connection:
                old_challenge = connection.execute(
                    "SELECT value FROM core_metadata WHERE key='owner_recovery_challenge'"
                ).fetchone()
            self.assertIsNone(old_challenge)
            recovery_hash = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
            start_event_id = f"owner-recovery-start:{recovery_hash}"
            with self.database.connection() as connection:
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_id=?",
                    (start_event_id,),
                ).fetchone()[0], 1)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM notification_event_snapshots WHERE source_event_id=?",
                    (start_event_id,),
                ).fetchone()[0], 1)

    def test_committed_completion_replay_is_stable_after_lost_response(self) -> None:
        recovery_id = "4" * 32
        now = [40_000_000_000]
        token_hash = hashlib.sha256(self.owner_token.encode("utf-8")).hexdigest()
        with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
            self.assertIsNotNone(started)
            now[0] += _DAY_NS
            committed = self.store.complete_owner_recovery(
                self.recovery_key,
                recovery_id,
                _NEW_PASSWORD,
            )
            self.assertIsNotNone(committed)
            # The first response is intentionally discarded; retry the same ID.
            replay = self.store.complete_owner_recovery(
                self.recovery_key,
                recovery_id,
                _NEW_PASSWORD,
            )
            self.assertIsNotNone(replay)
            self.assertEqual(replay["status"], "committed")
            self.assertEqual(replay["completed_at"], committed["completed_at"])
            with self.database.connection() as connection:
                session = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()
                receipt = json.loads(connection.execute(
                    "SELECT value FROM core_metadata WHERE key='owner_recovery_last_receipt'"
                ).fetchone()["value"])
            self.assertIsNotNone(session["revoked_at"])
            self.assertEqual(receipt["recovery_id_hash"], hashlib.sha256(recovery_id.encode("ascii")).hexdigest())
            self.assertEqual(receipt["status"], "committed")


    def test_start_audit_failure_rolls_back_pending_and_notification_snapshot(self) -> None:
        self._add_trusted_device()
        with self.database.connection() as connection:
            AuditJournal.ensure_schema(connection)
            NotificationOutbox.ensure_schema(connection)
        recovery_id = "5" * 32
        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected recovery start audit failure"),
        ):
            with patch.object(identity_module.time, "monotonic_ns", return_value=50_000_000_000):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.store.start_owner_recovery(self.recovery_key, recovery_id)
        self.assertIsNone(self._pending_value())
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.recovery.started'"
            ).fetchone()[0], 0)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM notification_event_snapshots"
            ).fetchone()[0], 0)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM notification_outbox"
            ).fetchone()[0], 0)

    def test_start_notification_failure_rolls_back_pending_and_audit(self) -> None:
        self._add_trusted_device()
        recovery_id = "6" * 32
        with self.database.connection() as connection:
            AuditJournal.ensure_schema(connection)
            NotificationOutbox.ensure_schema(connection)
            connection.execute("""
                CREATE TRIGGER fail_recovery_start_notification
                BEFORE INSERT ON notification_outbox
                BEGIN SELECT RAISE(ABORT, 'injected recovery start notification failure'); END
            """)
        with patch.object(identity_module.time, "monotonic_ns", return_value=60_000_000_000):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "injected recovery start notification failure"):
                self.store.start_owner_recovery(self.recovery_key, recovery_id)
        self.assertIsNone(self._pending_value())
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.recovery.started'"
            ).fetchone()[0], 0)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM notification_event_snapshots"
            ).fetchone()[0], 0)
            connection.execute("DROP TRIGGER fail_recovery_start_notification")
        with patch.object(identity_module.time, "monotonic_ns", return_value=60_000_000_000):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
        self.assertIsNotNone(started)
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.recovery.started'"
            ).fetchone()[0], 1)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM notification_outbox WHERE source_event_id=?",
                (f"owner-recovery-start:{hashlib.sha256(recovery_id.encode('ascii')).hexdigest()}",),
            ).fetchone()[0], 1)

    def test_completion_audit_and_notification_failures_roll_back_and_replay_once(self) -> None:
        device_id, private_key = self._add_trusted_device(valid_key=True)
        recovery_id = "7" * 32
        now = [70_000_000_000]
        with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
            started = self.store.start_owner_recovery(self.recovery_key, recovery_id)
            self.assertIsNotNone(started)
            now[0] += _DAY_NS
            challenge = self.store.create_owner_recovery_challenge(
                self.recovery_key, recovery_id, device_id
            )
            proof = base64.b64encode(
                private_key.sign(challenge["signing_message"].encode("utf-8"))
            ).decode("ascii")
            with self.database.connection() as connection:
                original_password_hash = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["password_hash"]

            with patch.object(
                AuditJournal, "append",
                side_effect=sqlite3.IntegrityError("injected recovery completion audit failure"),
            ):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "injected recovery completion audit failure"):
                    self.store.complete_owner_recovery(
                        self.recovery_key, recovery_id, _NEW_PASSWORD,
                        device_id, challenge["challenge_id"], proof,
                    )
            self.assertIsNotNone(self._pending_value())
            self.assertIsNone(self._receipt_value())

            with self.database.connection() as connection:
                connection.execute("""
                    CREATE TRIGGER fail_recovery_completion_notification
                    BEFORE INSERT ON notification_outbox
                    BEGIN SELECT RAISE(ABORT, 'injected recovery completion notification failure'); END
                """)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "injected recovery completion notification failure"):
                self.store.complete_owner_recovery(
                    self.recovery_key, recovery_id, _NEW_PASSWORD,
                    device_id, challenge["challenge_id"], proof,
                )
            self.assertIsNotNone(self._pending_value())
            self.assertIsNone(self._receipt_value())
            with self.database.connection() as connection:
                current_password_hash = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["password_hash"]
                self.assertEqual(current_password_hash, original_password_hash)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.recovery.completed'"
                ).fetchone()[0], 0)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM notification_event_snapshots WHERE source_event_id LIKE 'owner-recovery-complete:%'"
                ).fetchone()[0], 0)
                connection.execute("DROP TRIGGER fail_recovery_completion_notification")

            completed = self.store.complete_owner_recovery(
                self.recovery_key, recovery_id, _NEW_PASSWORD,
                device_id, challenge["challenge_id"], proof,
            )
            self.assertIsNotNone(completed)
            replay = self.store.complete_owner_recovery(
                self.recovery_key, recovery_id, _NEW_PASSWORD,
                device_id, challenge["challenge_id"], proof,
            )
            self.assertIsNotNone(replay)
            self.assertEqual(replay["completed_at"], completed["completed_at"])
            with self.database.connection() as connection:
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.recovery.completed'"
                ).fetchone()[0], 1)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM notification_event_snapshots WHERE source_event_id LIKE 'owner-recovery-complete:%'"
                ).fetchone()[0], 1)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM notification_outbox WHERE source_event_id LIKE 'owner-recovery-complete:%'"
                ).fetchone()[0], 1)
                event = connection.execute(
                    "SELECT metadata_json FROM audit_events WHERE event_type='owner.recovery.completed'"
                ).fetchone()
                notification = connection.execute(
                    "SELECT opaque_reference,safe_message FROM notification_outbox "
                    "WHERE source_event_id LIKE 'owner-recovery-complete:%'"
                ).fetchone()
                recovery_hash = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
                self.assertEqual(json.loads(event["metadata_json"])["correlation_ref"], recovery_hash)
                self.assertNotIn(recovery_id, event["metadata_json"])
                self.assertEqual(notification["opaque_reference"], recovery_hash)
                self.assertEqual(notification["safe_message"], "A security event needs review")



if __name__ == "__main__":
    unittest.main()
