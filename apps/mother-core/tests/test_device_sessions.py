from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

import glafira_core.identity as identity_module
from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.audit import AuditJournal
from glafira_core.identity import (
    IdentityActionProofInvalidError,
    IdentityDeviceSessionInvalidError,
    IdentityError,
    IdentitySessionInvalidError,
    IdentityStore,
)


class DeviceSessionStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother-core.sqlite3")
        self.database.initialize()
        self.store = IdentityStore(self.database)
        self.store.setup_owner("a sufficiently long owner password")
        self.owner_token = self.store.authenticate("a sufficiently long owner password")
        self.assertIsNotNone(self.owner_token)
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Test Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                self.private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_id = claim["device_id"]
        self.store.approve_device(self.device_id, self.owner_token)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _grant_proof(self, action: str, device_id: str | None = None) -> str:
        proof = self.store.issue_owner_action_proof(
            device_id or self.device_id,
            self.owner_token,
            "a sufficiently long owner password",
            action,
        )
        self.assertIsNotNone(proof)
        return str(proof)

    def _issue(self) -> dict[str, object]:
        challenge = self.store.start_device_session_challenge(self.device_id)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        return self.store.issue_device_session(challenge["challenge_id"], signature)

    def test_v18_migration_creates_a_stable_opaque_owner_scope(self) -> None:
        with self.database.connection() as connection:
            connection.execute("DROP TABLE owner_memory_versions")
            connection.execute("DROP TABLE owner_memory_entries")
            connection.execute("DELETE FROM core_metadata WHERE key='owner_scope_id'")
            connection.execute(
                "UPDATE core_metadata SET value='18' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 18")

        self.database.initialize()
        with self.database.connection() as connection:
            first = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_scope_id'"
            ).fetchone()
        self.assertIsNotNone(first)
        owner_scope_id = str(first["value"])
        self.assertRegex(owner_scope_id, r"^owner_[A-Za-z0-9_-]{32}$")

        self.database.initialize()
        with self.database.connection() as connection:
            second = connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_scope_id'"
            ).fetchone()
        self.assertEqual(second["value"], owner_scope_id)

    def test_owner_scope_is_shared_across_distinct_trusted_devices(self) -> None:
        first_session = self._issue()
        another_key = Ed25519PrivateKey.generate()
        public_key = another_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Second Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                another_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.store.approve_device(claim["device_id"], self.owner_token)
        challenge = self.store.start_device_session_challenge(claim["device_id"])
        signature = base64.b64encode(
            another_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        second_session = self.store.issue_device_session(
            challenge["challenge_id"], signature
        )
        self.assertNotEqual(first_session["device_id"], second_session["device_id"])
        self.assertEqual(first_session["owner_scope_id"], second_session["owner_scope_id"])

    def test_owner_device_inventory_includes_live_permission_grants(self) -> None:
        page = self.store.list_devices(self.owner_token)
        self.assertEqual(len(page), 1)
        self.assertFalse(page[0]["operations_write_enabled"])
        self.assertFalse(page[0]["shared_read_enabled"])

        self.store.set_device_operations_write(self.device_id, True, self.owner_token, self._grant_proof("device.operations_write"))
        self.store.set_device_shared_read(self.device_id, True, self.owner_token, self._grant_proof("device.shared_read"))
        page = self.store.list_devices(self.owner_token)
        self.assertTrue(page[0]["operations_write_enabled"])
        self.assertTrue(page[0]["shared_read_enabled"])

        self.store.set_device_operations_write(self.device_id, False, self.owner_token, self._grant_proof("device.operations_write"))
        self.store.set_device_shared_read(self.device_id, False, self.owner_token, self._grant_proof("device.shared_read"))
        page = self.store.list_devices(self.owner_token)
        self.assertFalse(page[0]["operations_write_enabled"])
        self.assertFalse(page[0]["shared_read_enabled"])

    def test_claim_rejects_wrong_key_proof_without_consuming_pairing(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        registered_key = Ed25519PrivateKey.generate()
        wrong_signer = Ed25519PrivateKey.generate()
        public_key = registered_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        signature = base64.b64encode(
            wrong_signer.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")

        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="Wrong signer",
                public_key=base64.b64encode(public_key).decode("ascii"),
                signature=signature,
            )

        with self.database.connection() as connection:
            pairing_row = connection.execute(
                "SELECT consumed_at FROM pairing_codes WHERE code_hash=?",
                (identity_module._token_hash(pairing["pairing_code"]),),
            ).fetchone()
            device_count = connection.execute(
                "SELECT COUNT(*) FROM trusted_devices"
            ).fetchone()[0]
        self.assertIsNone(pairing_row["consumed_at"])
        self.assertEqual(device_count, 1)  # only the fixture's approved device

    def test_claim_retry_is_key_bound_and_idempotent(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        first_key = Ed25519PrivateKey.generate()
        first_public_key = first_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        first_signature = base64.b64encode(
            first_key.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Claimed Android",
            public_key=base64.b64encode(first_public_key).decode("ascii"),
            signature=first_signature,
        )
        retry = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Ignored retry name",
            public_key=base64.b64encode(first_public_key).decode("ascii"),
            signature=first_signature,
        )
        self.assertEqual(retry["device_id"], claim["device_id"])
        self.assertEqual(retry["status"], "pending")

        second_key = Ed25519PrivateKey.generate()
        second_public_key = second_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        second_signature = base64.b64encode(
            second_key.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")
        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="Different key",
                public_key=base64.b64encode(second_public_key).decode("ascii"),
                signature=second_signature,
            )

        with self.database.connection() as connection:
            claimed = connection.execute(
                "SELECT device_id, status FROM trusted_devices WHERE device_id=?",
                (claim["device_id"],),
            ).fetchall()
            pairing_row = connection.execute(
                "SELECT claimed_device_id FROM pairing_codes WHERE code_hash=?",
                (identity_module._token_hash(pairing["pairing_code"]),),
            ).fetchone()
        self.assertEqual(len(claimed), 1)
        self.assertEqual(claimed[0]["status"], "pending")
        self.assertEqual(pairing_row["claimed_device_id"], claim["device_id"])

    def test_concurrent_claims_for_one_pairing_create_at_most_one_device(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        keys = [Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()]

        def submit(key: Ed25519PrivateKey) -> dict[str, str] | str:
            public_key = key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            )
            signature = base64.b64encode(
                key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii")
            try:
                result = self.store.claim_pairing(
                    pairing_code=pairing["pairing_code"],
                    device_name="Concurrent claim",
                    public_key=base64.b64encode(public_key).decode("ascii"),
                    signature=signature,
                )
                return result["device_id"]
            except IdentityError:
                return "rejected"

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(submit, keys))

        self.assertEqual(outcomes.count("rejected"), 1)
        successful_ids = [value for value in outcomes if value != "rejected"]
        self.assertEqual(len(successful_ids), 1)
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT device_id, status FROM trusted_devices WHERE device_id=?",
                (successful_ids[0],),
            ).fetchall()
            pairing_row = connection.execute(
                "SELECT consumed_at, claimed_device_id FROM pairing_codes WHERE code_hash=?",
                (identity_module._token_hash(pairing["pairing_code"]),),
            ).fetchone()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pending")
        self.assertIsNotNone(pairing_row["consumed_at"])
        self.assertEqual(pairing_row["claimed_device_id"], successful_ids[0])

    def test_expired_pairing_cannot_create_a_pending_device(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        key = Ed25519PrivateKey.generate()
        public_key = key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        signature = base64.b64encode(
            key.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE pairing_codes SET expires_at='2000-01-01T00:00:00.000Z' WHERE code_hash=?",
                (identity_module._token_hash(pairing["pairing_code"]),),
            )

        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="Expired claim",
                public_key=base64.b64encode(public_key).decode("ascii"),
                signature=signature,
            )
        with self.database.connection() as connection:
            device_count = connection.execute(
                "SELECT COUNT(*) FROM trusted_devices"
            ).fetchone()[0]
        self.assertEqual(device_count, 1)  # only the fixture's approved device

    def test_only_owner_approved_devices_can_request_session_challenges(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        another_key = Ed25519PrivateKey.generate()
        public_key = another_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Pending Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                another_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.assertNotIn("owner_scope_id", claim)
        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.start_device_session_challenge(claim["device_id"])

    def test_issue_requires_valid_one_time_proof_and_persists_only_token_hash(self) -> None:
        challenge = self.store.start_device_session_challenge(self.device_id)
        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.issue_device_session(
                challenge["challenge_id"], base64.b64encode(b"x" * 64).decode("ascii")
            )

        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        issued = self.store.issue_device_session(challenge["challenge_id"], signature)
        token = str(issued["access_token"])
        self.assertEqual(issued["device_id"], self.device_id)
        self.assertEqual(issued["expires_in"], 900)
        self.assertEqual(issued["scopes"], ["device:session:self"])
        owner_scope_id = str(issued["owner_scope_id"])
        self.assertRegex(owner_scope_id, r"^owner_[A-Za-z0-9_-]{32}$")
        self.assertEqual(self.store.get_device_session(token)["owner_scope_id"], owner_scope_id)
        second_session = self._issue()
        self.assertEqual(second_session["owner_scope_id"], owner_scope_id)
        self.assertTrue(self.store.get_device_session(token))
        self.assertTrue(self.store.device_session_has_scope(token, "device:session:self"))
        self.assertFalse(self.store.device_session_has_scope(token, "device:operations:write"))

        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT token_hash, scopes_json FROM device_sessions WHERE device_id=? AND token_hash=?",
                (self.device_id, hashlib.sha256(token.encode("utf-8")).hexdigest()),
            ).fetchone()
        self.assertEqual(row["token_hash"], hashlib.sha256(token.encode("utf-8")).hexdigest())
        self.assertNotEqual(row["token_hash"], token)
        self.assertNotIn(token, row["scopes_json"])

        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.issue_device_session(challenge["challenge_id"], signature)

    def test_public_issue_challenge_requests_reuse_one_active_challenge(self) -> None:
        first = self.store.start_device_session_challenge(self.device_id)
        for _ in range(20):
            repeated = self.store.start_device_session_challenge(self.device_id)
            self.assertEqual(repeated["challenge_id"], first["challenge_id"])
            self.assertEqual(repeated["signing_message"], first["signing_message"])

        with self.database.connection() as connection:
            active = connection.execute(
                """SELECT COUNT(*) FROM device_auth_challenges
                   WHERE device_id=? AND purpose='issue'
                     AND consumed_at IS NULL""",
                (self.device_id,),
            ).fetchone()[0]
        self.assertEqual(active, 1)

        signature = base64.b64encode(
            self.private_key.sign(first["signing_message"].encode("utf-8"))
        ).decode("ascii")
        self.store.issue_device_session(first["challenge_id"], signature)
        next_challenge = self.store.start_device_session_challenge(self.device_id)
        self.assertNotEqual(next_challenge["challenge_id"], first["challenge_id"])


    def test_operation_write_scope_requires_owner_grant_and_fresh_device_proof(self) -> None:
        issued = self._issue()
        original_token = str(issued["access_token"])
        self.assertEqual(issued["scopes"], ["device:session:self"])
        self.assertFalse(self.store.device_session_has_scope(
            original_token, "device:operations:write"
        ))

        granted = self.store.set_device_operations_write(
            self.device_id, True, self.owner_token, self._grant_proof("device.operations_write")
        )
        self.assertTrue(granted["enabled"])
        self.assertTrue(granted["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(original_token))
        self.assertFalse(self.store.device_session_has_scope(
            original_token, "device:operations:write"
        ))

        granted_session = self._issue()
        granted_token = str(granted_session["access_token"])
        self.assertEqual(
            granted_session["scopes"],
            ["device:session:self", "device:operations:write"],
        )
        self.assertTrue(self.store.device_session_has_scope(
            granted_token, "device:operations:write"
        ))
        unchanged = self.store.set_device_operations_write(
            self.device_id, True, self.owner_token, self._grant_proof("device.operations_write")
        )
        self.assertTrue(unchanged["enabled"])
        self.assertFalse(unchanged["sessions_invalidated"])
        self.assertIsNotNone(self.store.get_device_session(granted_token))

        revoked = self.store.set_device_operations_write(
            self.device_id, False, self.owner_token, self._grant_proof("device.operations_write")
        )
        self.assertFalse(revoked["enabled"])
        self.assertTrue(revoked["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(granted_token))
        revoked_session = self._issue()
        self.assertEqual(revoked_session["scopes"], ["device:session:self"])
        self.assertFalse(self.store.device_session_has_scope(
            str(revoked_session["access_token"]), "device:operations:write"
        ))

        with self.database.connection() as connection:
            events = connection.execute(
                "SELECT action, actor FROM device_operation_grant_events "
                "WHERE device_id=? ORDER BY event_id",
                (self.device_id,),
            ).fetchall()
        self.assertEqual([(row["action"], row["actor"]) for row in events],
                         [("granted", "owner"), ("revoked", "owner")])

    def test_operation_write_grant_rejects_untrusted_device_and_non_boolean(self) -> None:
        pairing = self.store.start_pairing(self.owner_token)
        other_key = Ed25519PrivateKey.generate()
        public_key = other_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Pending",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                other_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        with self.assertRaises(IdentityError):
            self.store.set_device_operations_write(
                claim["device_id"], True, self.owner_token
            )
        with self.assertRaises(ValueError):
            self.store.set_device_operations_write(self.device_id, 1, self.owner_token)

    def test_renewal_requires_fresh_proof_and_atomically_rotates_token(self) -> None:
        issued = self._issue()
        old_token = str(issued["access_token"])
        challenge = self.store.start_device_session_renewal_challenge(old_token)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.store.renew_device_session(
            old_token, challenge["challenge_id"], signature
        )
        new_token = str(renewed["access_token"])
        self.assertNotEqual(new_token, old_token)
        self.assertIsNone(self.store.get_device_session(old_token))
        self.assertIsNotNone(self.store.get_device_session(new_token))
        self.assertEqual(renewed["scopes"], issued["scopes"])
        self.assertEqual(renewed["owner_scope_id"], issued["owner_scope_id"])
        self.assertEqual(
            self.store.get_device_session(new_token)["owner_scope_id"],
            issued["owner_scope_id"],
        )

        with self.database.connection() as connection:
            previous = connection.execute(
                """SELECT revoked_at, replaced_by_session_id, absolute_expires_at
                   FROM device_sessions WHERE token_hash=?""",
                (hashlib.sha256(old_token.encode("utf-8")).hexdigest(),),
            ).fetchone()
        self.assertIsNotNone(previous["revoked_at"])
        self.assertEqual(previous["replaced_by_session_id"], self.store.get_device_session(new_token)["session_id"])
        with self.database.connection() as connection:
            renewed_deadline = connection.execute(
                "SELECT absolute_expires_at FROM device_sessions WHERE token_hash=?",
                (hashlib.sha256(new_token.encode("utf-8")).hexdigest(),),
            ).fetchone()["absolute_expires_at"]
        self.assertEqual(renewed_deadline, previous["absolute_expires_at"])

        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.renew_device_session(
                old_token, challenge["challenge_id"], signature
            )

    def test_device_absolute_expiry_blocks_session_and_renewal(self) -> None:
        issued = self._issue()
        token = str(issued["access_token"])
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE device_sessions SET absolute_expires_at=? WHERE token_hash=?",
                ("2000-01-01T00:00:00Z", token_hash),
            )
        self.assertIsNone(self.store.get_device_session(token))
        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.start_device_session_renewal_challenge(token)

    def test_device_revocation_invalidates_sessions_and_both_permission_grants(self) -> None:
        self.store.set_device_operations_write(self.device_id, True, self.owner_token, self._grant_proof("device.operations_write"))
        self.store.set_device_shared_read(self.device_id, True, self.owner_token, self._grant_proof("device.shared_read"))
        first = self._issue()
        second = self._issue()
        first_token = str(first["access_token"])
        second_token = str(second["access_token"])
        self.assertIsNotNone(self.store.get_device_session(first_token))
        self.assertIsNotNone(self.store.get_device_session(second_token))

        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        self.store.revoke_device(self.device_id, self.owner_token, proof)

        self.assertIsNone(self.store.get_device_session(first_token))
        self.assertIsNone(self.store.get_device_session(second_token))
        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.start_device_session_renewal_challenge(first_token)
        with self.database.connection() as connection:
            operation_grant = connection.execute(
                "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                (self.device_id,),
            ).fetchone()
            read_grant = connection.execute(
                "SELECT revoked_at FROM device_shared_read_grants WHERE device_id=?",
                (self.device_id,),
            ).fetchone()
            operation_events = connection.execute(
                "SELECT action FROM device_operation_grant_events WHERE device_id=? ORDER BY rowid",
                (self.device_id,),
            ).fetchall()
            read_events = connection.execute(
                "SELECT action FROM device_shared_read_grant_events WHERE device_id=? ORDER BY rowid",
                (self.device_id,),
            ).fetchall()
        self.assertIsNotNone(operation_grant["revoked_at"])
        self.assertIsNotNone(read_grant["revoked_at"])
        self.assertEqual([row["action"] for row in operation_events], ["granted", "revoked"])
        self.assertEqual([row["action"] for row in read_events], ["granted", "revoked"])

    def test_device_revocation_proof_is_session_bound_one_use_and_replay_safe(self) -> None:
        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        second_owner_token = self.store.authenticate("a sufficiently long owner password")
        self.assertIsNotNone(second_owner_token)

        with self.assertRaises(IdentityActionProofInvalidError):
            self.store.revoke_device(self.device_id, second_owner_token, proof)
        self.assertEqual(self.store.list_devices(self.owner_token)[0]["status"], "trusted")

        self.store.revoke_device(self.device_id, self.owner_token, proof)
        with self.assertRaises(IdentityActionProofInvalidError):
            self.store.revoke_device(self.device_id, self.owner_token, proof)

    def test_device_revocation_rejects_proof_bound_to_another_action(self) -> None:
        wrong_action_proof = identity_module.secrets.token_urlsafe(32)
        with self.database.connection() as connection:
            connection.execute("PRAGMA ignore_check_constraints = ON")
            connection.execute(
                """INSERT INTO owner_action_proofs(
                       proof_hash, owner_session_token_hash, action, resource_id,
                       created_at, expires_at, consumed_at
                   ) VALUES (?, ?, 'device.read', ?, ?, ?, NULL)""",
                (
                    identity_module._token_hash(wrong_action_proof),
                    identity_module._token_hash(self.owner_token),
                    self.device_id,
                    identity_module._stamp(),
                    identity_module._stamp(identity_module._now() + timedelta(seconds=60)),
                ),
            )

        with self.assertRaises(IdentityActionProofInvalidError):
            self.store.revoke_device(
                self.device_id, self.owner_token, wrong_action_proof
            )
        self.assertEqual(self.store.list_devices(self.owner_token)[0]["status"], "trusted")

    def test_concurrent_replay_of_one_device_revocation_proof_has_one_winner(self) -> None:
        from concurrent.futures import ThreadPoolExecutor

        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self.store.revoke_device, self.device_id, self.owner_token, proof)
                for _ in range(2)
            ]
            outcomes = []
            for future in futures:
                try:
                    future.result(timeout=4)
                    outcomes.append("revoked")
                except IdentityActionProofInvalidError:
                    outcomes.append("replay_rejected")
        self.assertCountEqual(outcomes, ["revoked", "replay_rejected"])

    def test_device_revocation_proof_expiry_is_sampled_after_writer_lock(self) -> None:
        import time
        from concurrent.futures import ThreadPoolExecutor

        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        proof_hash = identity_module._token_hash(proof)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE owner_action_proofs SET expires_at=? WHERE proof_hash=?",
                (
                    identity_module._stamp(identity_module._now() + timedelta(milliseconds=500)),
                    proof_hash,
                ),
            )

        with self.database.connection() as blocker:
            blocker.execute("BEGIN IMMEDIATE")
            with ThreadPoolExecutor(max_workers=1) as executor:
                pending = executor.submit(
                    self.store.revoke_device, self.device_id, self.owner_token, proof
                )
                time.sleep(0.7)
                blocker.rollback()
                with self.assertRaises(IdentityActionProofInvalidError):
                    pending.result(timeout=4)

        self.assertEqual(self.store.list_devices(self.owner_token)[0]["status"], "trusted")

    def test_password_change_during_step_up_verification_does_not_issue_proof(self) -> None:
        database = self.database

        class ChangePasswordDuringVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                with database.connection() as connection:
                    connection.execute(
                        "UPDATE owner_credentials SET password_hash='changed-hash' WHERE singleton_id=1"
                    )
                return True

        with patch.object(identity_module, "_PASSWORDS", ChangePasswordDuringVerify()):
            proof = self.store.issue_owner_action_proof(
                self.device_id, self.owner_token, "a sufficiently long owner password"
            )
        self.assertIsNone(proof)
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM owner_action_proofs").fetchone()[0],
                0,
            )

    def test_logout_before_revoke_invalidates_an_issued_action_proof(self) -> None:
        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        self.assertTrue(self.store.revoke_session(self.owner_token))

        with self.assertRaises(IdentitySessionInvalidError):
            self.store.revoke_device(self.device_id, self.owner_token, proof)
        with self.database.connection() as connection:
            proof_state = connection.execute(
                "SELECT consumed_at FROM owner_action_proofs WHERE proof_hash=?",
                (identity_module._token_hash(proof),),
            ).fetchone()
        self.assertIsNone(proof_state["consumed_at"])
        replacement_owner_token = self.store.authenticate(
            "a sufficiently long owner password"
        )
        self.assertIsNotNone(replacement_owner_token)
        self.assertEqual(
            self.store.list_devices(replacement_owner_token)[0]["status"],
            "trusted",
        )

    def test_concurrent_owner_logout_and_device_revoke_have_one_serialized_outcome(self) -> None:
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        barrier = Barrier(3)

        def revoke():
            barrier.wait()
            try:
                self.store.revoke_device(self.device_id, self.owner_token, proof)
                return "revoked"
            except IdentitySessionInvalidError:
                return "session_invalid"

        def logout():
            barrier.wait()
            return self.store.revoke_session(self.owner_token)

        with ThreadPoolExecutor(max_workers=2) as executor:
            revoke_future = executor.submit(revoke)
            logout_future = executor.submit(logout)
            barrier.wait()
            revoke_result = revoke_future.result(timeout=4)
            logout_result = logout_future.result(timeout=4)

        self.assertTrue(logout_result)
        replacement_owner_token = self.store.authenticate(
            "a sufficiently long owner password"
        )
        self.assertIsNotNone(replacement_owner_token)
        status = self.store.list_devices(replacement_owner_token)[0]["status"]
        with self.database.connection() as connection:
            consumed_at = connection.execute(
                "SELECT consumed_at FROM owner_action_proofs WHERE proof_hash=?",
                (identity_module._token_hash(proof),),
            ).fetchone()["consumed_at"]
        if revoke_result == "revoked":
            self.assertEqual(status, "revoked")
            self.assertIsNotNone(consumed_at)
        else:
            self.assertEqual(revoke_result, "session_invalid")
            self.assertEqual(status, "trusted")
            self.assertIsNone(consumed_at)

    def test_step_up_password_verification_obeys_existing_cooldown_policy(self) -> None:
        password = "a sufficiently long owner password"

        class RejectVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return False

        with patch.object(identity_module, "_PASSWORDS", RejectVerify()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ):
            for _ in range(5):
                self.assertIsNone(
                    self.store.issue_owner_action_proof(
                        self.device_id, self.owner_token, "an incorrect owner password"
                    )
                )

        with self.database.connection() as connection:
            locked = connection.execute(
                "SELECT failed_attempts, locked_until FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        self.assertEqual(locked["failed_attempts"], 5)
        self.assertIsNotNone(locked["locked_until"])

        class AcceptVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return candidate == password

        with patch.object(identity_module, "_PASSWORDS", AcceptVerify()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ):
            proof = self.store.issue_owner_action_proof(
                self.device_id, self.owner_token, password
            )
        self.assertIsNotNone(proof)
        with self.database.connection() as connection:
            unlocked = connection.execute(
                "SELECT failed_attempts, locked_until FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        self.assertEqual(unlocked["failed_attempts"], 0)
        self.assertIsNone(unlocked["locked_until"])

    def test_expired_challenge_cannot_issue_a_session(self) -> None:
        challenge = self.store.start_device_session_challenge(self.device_id)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE device_auth_challenges SET expires_at='2000-01-01T00:00:00Z' WHERE challenge_id=?",
                (challenge["challenge_id"],),
            )
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        with self.assertRaises(IdentityDeviceSessionInvalidError):
            self.store.issue_device_session(challenge["challenge_id"], signature)

    def test_v12_to_v21_migration_preserves_existing_owner_and_devices(self) -> None:
        with self.database.connection() as connection:
            connection.execute("DROP TABLE owner_memory_versions")
            connection.execute("DROP TABLE owner_memory_entries")
            connection.execute("DROP TRIGGER device_session_events_no_update")
            connection.execute("DROP TRIGGER device_session_events_no_delete")
            connection.execute("DROP TRIGGER device_operation_grant_events_no_update")
            connection.execute("DROP TRIGGER device_operation_grant_events_no_delete")
            connection.execute("DROP TABLE device_operation_grant_events")
            connection.execute("DROP TABLE device_operation_grants")
            connection.execute("DROP TABLE shared_entities")
            connection.execute("DROP TABLE device_session_events")
            connection.execute("DROP TABLE device_auth_challenges")
            connection.execute("DROP TABLE device_sessions")
            connection.execute("DROP TABLE shared_change_log")
            connection.execute("DROP TABLE shared_change_feed_metadata")
            connection.execute("DROP INDEX idx_operation_tombstones_created_at")
            connection.execute(
                "UPDATE core_metadata SET value='12' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 12")

        self.database.initialize()

        self.assertEqual(SCHEMA_VERSION, 25)
        self.assertTrue(self.store.owner_exists())
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("PRAGMA user_version").fetchone()[0], 25
            )
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?",
                (self.device_id,),
            ).fetchone()
            self.assertEqual(device["status"], "trusted")
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        self.assertTrue(
            {"device_sessions", "device_auth_challenges", "device_session_events", "device_operation_grants", "device_operation_grant_events", "shared_entities"}
            .issubset(tables)
        )


    def test_shared_read_scope_requires_owner_grant_and_is_revoked_with_session(self) -> None:
        original = self._issue()
        original_token = str(original["access_token"])
        self.assertEqual(original["scopes"], ["device:session:self"])
        self.assertFalse(
            self.store.device_session_has_scope(original_token, "device:projects:read")
        )

        grant = self.store.set_device_shared_read(
            self.device_id, True, self.owner_token, self._grant_proof("device.shared_read")
        )
        self.assertTrue(grant["enabled"])
        self.assertTrue(grant["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(original_token))

        issued = self._issue()
        token = str(issued["access_token"])
        self.assertIn("device:projects:read", issued["scopes"])
        self.assertTrue(self.store.device_session_has_scope(token, "device:projects:read"))

        renewal = self.store.start_device_session_renewal_challenge(token)
        signature = base64.b64encode(
            self.private_key.sign(renewal["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.store.renew_device_session(
            token, renewal["challenge_id"], signature
        )
        renewed_token = str(renewed["access_token"])
        self.assertIn("device:projects:read", renewed["scopes"])
        self.assertTrue(
            self.store.device_session_has_scope(renewed_token, "device:projects:read")
        )

        revoked = self.store.set_device_shared_read(
            self.device_id, False, self.owner_token, self._grant_proof("device.shared_read")
        )
        self.assertFalse(revoked["enabled"])
        self.assertTrue(revoked["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(renewed_token))


    def test_device_session_issue_renew_revoke_are_audited_and_fail_closed(self) -> None:
        challenge = self.store.start_device_session_challenge(self.device_id)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected session issue audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.issue_device_session(challenge["challenge_id"], signature)
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM device_sessions"
            ).fetchone()[0], 0)
            challenge_state = connection.execute(
                "SELECT consumed_at FROM device_auth_challenges WHERE challenge_id=?",
                (challenge["challenge_id"],),
            ).fetchone()
            self.assertIsNone(challenge_state["consumed_at"])

        issued = self.store.issue_device_session(challenge["challenge_id"], signature)
        with self.database.connection() as connection:
            issued_audit = connection.execute(
                "SELECT event_class,metadata_json FROM audit_events WHERE event_type='device.session.issued'"
            ).fetchone()
        self.assertEqual(issued_audit["event_class"], "SECURITY")
        issued_metadata = json.loads(issued_audit["metadata_json"])
        self.assertEqual(issued_metadata["device_ref"], self.device_id)
        self.assertNotIn("access_token", issued_metadata)

        renewal = self.store.start_device_session_renewal_challenge(issued["access_token"])
        renewal_signature = base64.b64encode(
            self.private_key.sign(renewal["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.store.renew_device_session(
            issued["access_token"], renewal["challenge_id"], renewal_signature
        )
        revoked = self.store.revoke_device_session(renewed["access_token"])
        self.assertTrue(revoked)
        with self.database.connection() as connection:
            event_rows = connection.execute(
                "SELECT event_type,metadata_json FROM audit_events WHERE event_type IN "
                "('device.session.issued','device.session.renewed','device.session.revoked') "
                "ORDER BY event_type"
            ).fetchall()
        self.assertEqual(
            [row["event_type"] for row in event_rows],
            ["device.session.issued", "device.session.renewed", "device.session.revoked"],
        )
        for row in event_rows:
            metadata = json.loads(row["metadata_json"])
            self.assertEqual(metadata["device_ref"], self.device_id)
            self.assertTrue(metadata["session_ref"])
            self.assertNotIn("token", row["metadata_json"].lower())



class DeviceSessionApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.client = TestClient(
            create_app(settings=settings, setup_token=b"s" * 48),
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        )
        self.client.__enter__()
        setup = self.client.post(
            "/auth/setup",
            json={"password": "a sufficiently long owner password"},
            headers={"X-GLAFIRA-Setup-Token": "s" * 48},
        )
        self.assertEqual(setup.status_code, 201)
        login = self.client.post(
            "/auth/login", json={"password": "a sufficiently long owner password"}
        )
        self.assertEqual(login.status_code, 200)
        self.owner_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(pairing.status_code, 201)
        self.device_id = "pending"
        claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing.json()["pairing_code"],
                "device_name": "API Test Android",
                "public_key": base64.b64encode(public_key).decode("ascii"),
                "signature": base64.b64encode(
                    self.private_key.sign(pairing.json()["challenge"].encode("utf-8"))
                ).decode("ascii"),
            },
        )
        self.assertEqual(claim.status_code, 202)
        self.device_id = claim.json()["device_id"]
        approved = self.client.post(
            f"/devices/{self.device_id}/approve", headers=self.owner_headers
        )
        self.assertEqual(approved.status_code, 200)

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def test_api_issues_session_and_forbids_client_supplied_scopes(self) -> None:
        self.assertEqual(self.client.get("/devices/session").status_code, 401)
        challenge = self.client.post(
            f"/devices/{self.device_id}/session/challenge"
        )
        self.assertEqual(challenge.status_code, 201)
        self.assertEqual(challenge.headers.get("cache-control"), "no-store")
        signature = base64.b64encode(
            self.private_key.sign(challenge.json()["signing_message"].encode("utf-8"))
        ).decode("ascii")
        rejected = self.client.post(
            "/devices/session",
            json={
                "challenge_id": challenge.json()["challenge_id"],
                "signature": signature,
                "scopes": ["device:operations:write"],
            },
        )
        self.assertEqual(rejected.status_code, 422)

        issued = self.client.post(
            "/devices/session",
            json={
                "challenge_id": challenge.json()["challenge_id"],
                "signature": signature,
            },
        )
        self.assertEqual(issued.status_code, 201)
        self.assertEqual(issued.headers.get("cache-control"), "no-store")
        token = issued.json()["access_token"]
        owner_scope_id = issued.json()["owner_scope_id"]
        self.assertRegex(owner_scope_id, r"^owner_[A-Za-z0-9_-]{32}$")
        session = self.client.get(
            "/devices/session", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(session.status_code, 200)
        self.assertEqual(session.json()["scopes"], ["device:session:self"])
        self.assertEqual(session.json()["owner_scope_id"], owner_scope_id)
        self.assertEqual(
            set(session.json()),
            {"authenticated", "session_id", "device_id", "scopes", "expires_in", "owner_scope_id"},
        )
        self.assertEqual(session.headers.get("cache-control"), "no-store")

    def test_api_renewal_rotates_token_and_logout_revokes_it(self) -> None:
        challenge = self.client.post(
            f"/devices/{self.device_id}/session/challenge"
        ).json()
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        issued = self.client.post(
            "/devices/session",
            json={"challenge_id": challenge["challenge_id"], "signature": signature},
        )
        old_token = issued.json()["access_token"]
        old_headers = {"Authorization": f"Bearer {old_token}"}

        renewal = self.client.post(
            "/devices/session/renew/challenge", headers=old_headers
        )
        self.assertEqual(renewal.status_code, 201)
        renewal_signature = base64.b64encode(
            self.private_key.sign(renewal.json()["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.client.post(
            "/devices/session/renew",
            headers=old_headers,
            json={
                "challenge_id": renewal.json()["challenge_id"],
                "signature": renewal_signature,
            },
        )
        self.assertEqual(renewed.status_code, 200)
        new_token = renewed.json()["access_token"]
        self.assertNotEqual(old_token, new_token)
        self.assertEqual(renewed.json()["owner_scope_id"], issued.json()["owner_scope_id"])
        self.assertEqual(
            self.client.get("/devices/session", headers=old_headers).status_code, 401
        )
        new_headers = {"Authorization": f"Bearer {new_token}"}
        self.assertEqual(
            self.client.get("/devices/session", headers=new_headers).status_code, 200
        )
        self.assertEqual(
            self.client.post("/devices/session/logout", headers=new_headers).status_code,
            204,
        )
        self.assertEqual(
            self.client.get("/devices/session", headers=new_headers).status_code, 401
        )




if __name__ == "__main__":
    unittest.main()
