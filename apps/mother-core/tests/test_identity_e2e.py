from __future__ import annotations

import base64
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from glafira_core.app import create_app
from glafira_core.config import Settings


class OwnerDeviceSessionEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.password = "a sufficiently long owner password"
        self.setup_token = "s" * 48
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings, setup_token=self.setup_token.encode("ascii"))
        self.client_context = TestClient(
            self.app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        )
        self.client = self.client_context.__enter__()
        setup = self.client.post(
            "/auth/setup",
            json={"password": self.password},
            headers={"X-GLAFIRA-Setup-Token": self.setup_token},
        )
        self.assertEqual(setup.status_code, 201, setup.text)
        login = self.client.post("/auth/login", json={"password": self.password})
        self.assertEqual(login.status_code, 200, login.text)
        self.owner_token = login.json()["access_token"]
        self.owner_headers = {"Authorization": f"Bearer {self.owner_token}"}

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)
        self.directory.cleanup()

    @staticmethod
    def _public_key(key: Ed25519PrivateKey) -> bytes:
        return key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )

    @staticmethod
    def _signature(key: Ed25519PrivateKey, message: str) -> str:
        return base64.b64encode(key.sign(message.encode("utf-8"))).decode("ascii")

    def _issue_device_session(
        self, device_id: str, key: Ed25519PrivateKey
    ) -> dict[str, object]:
        challenge = self.client.post(f"/devices/{device_id}/session/challenge")
        self.assertEqual(challenge.status_code, 201, challenge.text)
        payload = challenge.json()
        signature = self._signature(key, payload["signing_message"])
        issued = self.client.post(
            "/devices/session",
            json={
                "challenge_id": payload["challenge_id"],
                "signature": signature,
            },
        )
        self.assertEqual(issued.status_code, 201, issued.text)
        result = issued.json()
        result["_challenge_id"] = payload["challenge_id"]
        result["_signature"] = signature
        return result

    def _issue_grant_step_up_proof(self, device_id: str, action: str) -> str:
        response = self.client.post(
            f"/devices/{device_id}/grant-step-up",
            json={"action": action, "password": self.password},
            headers=self.owner_headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["action"], action)
        self.assertEqual(response.json()["expires_in_seconds"], 60)
        return response.json()["proof"]

    def _create_trusted_device(self, name: str) -> tuple[str, Ed25519PrivateKey]:
        key = Ed25519PrivateKey.generate()
        pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(pairing.status_code, 201, pairing.text)
        claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing.json()["pairing_code"],
                "device_name": name,
                "public_key": base64.b64encode(self._public_key(key)).decode("ascii"),
                "signature": self._signature(key, pairing.json()["challenge"]),
            },
        )
        self.assertEqual(claim.status_code, 202, claim.text)
        device_id = claim.json()["device_id"]
        approved = self.client.post(
            f"/devices/{device_id}/approve", headers=self.owner_headers
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        return device_id, key

    def test_device_grant_step_up_fails_closed_after_monotonic_deadline(self) -> None:
        device_id, _ = self._create_trusted_device("Monotonic expiry target")
        proof = self._issue_grant_step_up_proof(device_id, "device.operations_write")
        import hashlib
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_grant_step_up_proofs SET expires_at=?, monotonic_expires_at=? WHERE proof_hash=?",
                (
                    "2999-12-31T23:59:59.000000Z",
                    time.monotonic() - 1.0,
                    hashlib.sha256(proof.encode("utf-8")).hexdigest(),
                ),
            )
        response = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": proof},
            headers=self.owner_headers,
        )
        self.assertEqual(response.status_code, 403)
        with self.app.state.database.connection() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone())

    def test_device_grant_step_up_fails_closed_when_monotonic_clock_resets(self) -> None:
        device_id, _ = self._create_trusted_device("Monotonic reset target")
        proof = self._issue_grant_step_up_proof(device_id, "device.operations_write")
        import hashlib
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_grant_step_up_proofs SET expires_at=?, monotonic_created_at=?, monotonic_expires_at=? WHERE proof_hash=?",
                (
                    "2999-12-31T23:59:59.000000Z",
                    time.monotonic() + 10.0,
                    time.monotonic() + 70.0,
                    hashlib.sha256(proof.encode("utf-8")).hexdigest(),
                ),
            )
        response = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": proof},
            headers=self.owner_headers,
        )
        self.assertEqual(response.status_code, 403)
        with self.app.state.database.connection() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone())

    def test_device_grant_step_up_is_action_resource_session_policy_bound_and_one_use(self) -> None:
        device_id, _ = self._create_trusted_device("Step-up target")
        other_device_id, _ = self._create_trusted_device("Step-up other target")

        missing = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True},
            headers=self.owner_headers,
        )
        self.assertEqual(missing.status_code, 403)
        with self.app.state.database.connection() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone())

        wrong_action_proof = self._issue_grant_step_up_proof(
            device_id, "device.shared_read"
        )
        wrong_action = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": wrong_action_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(wrong_action.status_code, 403)

        wrong_device_proof = self._issue_grant_step_up_proof(
            device_id, "device.operations_write"
        )
        wrong_device = self.client.post(
            f"/devices/{other_device_id}/operations-write",
            json={"enabled": True, "proof": wrong_device_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(wrong_device.status_code, 403)

        expired_proof = self._issue_grant_step_up_proof(
            device_id, "device.operations_write"
        )
        import hashlib
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_grant_step_up_proofs SET created_at=?, expires_at=? WHERE proof_hash=?",
                ("2000-01-01T00:00:00.000000Z", "2000-01-01T00:01:00.000000Z", hashlib.sha256(expired_proof.encode()).hexdigest()),
            )
        expired = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": expired_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(expired.status_code, 403)

        stale_revision_proof = self._issue_grant_step_up_proof(
            device_id, "device.operations_write"
        )
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1"
            )
        stale_revision = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": stale_revision_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(stale_revision.status_code, 403)
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE policy_revision_state SET revision=revision-1 WHERE singleton_id=1"
            )

        session_bound_proof = self._issue_grant_step_up_proof(
            device_id, "device.operations_write"
        )
        logout = self.client.post("/auth/logout", headers=self.owner_headers)
        self.assertEqual(logout.status_code, 204, logout.text)
        relogin = self.client.post("/auth/login", json={"password": self.password})
        self.assertEqual(relogin.status_code, 200, relogin.text)
        self.owner_token = relogin.json()["access_token"]
        self.owner_headers = {"Authorization": f"Bearer {self.owner_token}"}
        wrong_session = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": session_bound_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(wrong_session.status_code, 403)

        with self.app.state.database.connection() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone())
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE event_type LIKE 'device.operations_write.%'"
                ).fetchone()[0],
                0,
            )

        valid_proof = self._issue_grant_step_up_proof(
            device_id, "device.operations_write"
        )
        valid = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True, "proof": valid_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(valid.status_code, 200, valid.text)
        self.assertTrue(valid.json()["enabled"])

        replay = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": False, "proof": valid_proof},
            headers=self.owner_headers,
        )
        self.assertEqual(replay.status_code, 403)
        with self.app.state.database.connection() as connection:
            grant = connection.execute(
                "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone()
            events = connection.execute(
                "SELECT COUNT(*) FROM device_operation_grant_events WHERE device_id=?",
                (device_id,),
            ).fetchone()[0]
        self.assertIsNotNone(grant)
        self.assertIsNone(grant["revoked_at"])
        self.assertEqual(events, 1)
        with self.app.state.database.connection() as connection:
            audit_events = connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type LIKE 'device.operations_write.%'"
            ).fetchone()[0]
        self.assertEqual(audit_events, 1)

    def test_owner_device_session_permission_and_revocation_end_to_end(self) -> None:
        device_key = Ed25519PrivateKey.generate()
        pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(pairing.status_code, 201, pairing.text)
        pairing_data = pairing.json()
        public_key = base64.b64encode(self._public_key(device_key)).decode("ascii")

        # A wrong signer cannot consume the owner-issued pairing challenge.
        wrong_signer = Ed25519PrivateKey.generate()
        wrong_claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing_data["pairing_code"],
                "device_name": "Wrong signer",
                "public_key": public_key,
                "signature": self._signature(wrong_signer, pairing_data["challenge"]),
            },
        )
        self.assertEqual(wrong_claim.status_code, 409)

        claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing_data["pairing_code"],
                "device_name": "E2E trusted device",
                "public_key": public_key,
                "signature": self._signature(device_key, pairing_data["challenge"]),
            },
        )
        self.assertEqual(claim.status_code, 202, claim.text)
        device_id = claim.json()["device_id"]
        self.assertEqual(claim.json()["status"], "pending")

        # A device cannot approve itself; only the owner can cross this boundary.
        self_approval = self.client.post(f"/devices/{device_id}/approve")
        self.assertEqual(self_approval.status_code, 401)
        approval = self.client.post(
            f"/devices/{device_id}/approve",
            headers=self.owner_headers,
        )
        self.assertEqual(approval.status_code, 200, approval.text)
        self.assertEqual(approval.json()["status"], "trusted")

        unknown_challenge = self.client.post(
            "/devices/unknown-device-id-00000000/session/challenge"
        )
        self.assertEqual(unknown_challenge.status_code, 401)

        initial = self._issue_device_session(device_id, device_key)
        self.assertEqual(initial["scopes"], ["device:session:self"])

        # Replaying a consumed challenge cannot mint another device session.
        replay = self.client.post(
            "/devices/session",
            json={
                "challenge_id": initial["_challenge_id"],
                "signature": initial["_signature"],
            },
        )
        self.assertEqual(replay.status_code, 401)

        # A device or anonymous caller cannot grant itself operation access.
        unauthorized_grant = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": True},
        )
        self.assertEqual(unauthorized_grant.status_code, 401)

        grant = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={
                "enabled": True,
                "proof": self._issue_grant_step_up_proof(device_id, "device.operations_write"),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(grant.status_code, 200, grant.text)
        self.assertEqual(grant.json()["scope"], "device:operations:write")

        # A fresh issue challenge snapshots the owner's newly committed grant;
        # renewal deliberately never widens the scopes of an existing session.
        elevated = self._issue_device_session(device_id, device_key)
        self.assertIn("device:operations:write", elevated["scopes"])

        revoke_grant = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={
                "enabled": False,
                "proof": self._issue_grant_step_up_proof(device_id, "device.operations_write"),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(revoke_grant.status_code, 200, revoke_grant.text)

        reduced = self._issue_device_session(device_id, device_key)
        self.assertNotIn("device:operations:write", reduced["scopes"])
        self.assertEqual(reduced["scopes"], ["device:session:self"])

        revoke_proof = self.client.post(
            f"/devices/{device_id}/revoke-proof",
            json={"password": self.password},
            headers=self.owner_headers,
        )
        self.assertEqual(revoke_proof.status_code, 200, revoke_proof.text)
        revoked = self.client.post(
            f"/devices/{device_id}/revoke",
            json={"proof": revoke_proof.json()["proof"]},
            headers=self.owner_headers,
        )
        self.assertEqual(revoked.status_code, 200, revoked.text)
        self.assertEqual(revoked.json()["status"], "revoked")
        post_revoke_challenge = self.client.post(
            f"/devices/{device_id}/session/challenge"
        )
        self.assertEqual(post_revoke_challenge.status_code, 401)

        stale_session = self.client.get(
            "/devices/session",
            headers={"Authorization": f"Bearer {reduced['access_token']}"},
        )
        self.assertEqual(stale_session.status_code, 401)



    def test_lost_key_option_a_reenrollment_uses_new_device_without_grant_transfer(self) -> None:
        old_key = Ed25519PrivateKey.generate()
        old_pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(old_pairing.status_code, 201, old_pairing.text)
        old_claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": old_pairing.json()["pairing_code"],
                "device_name": "Old device with grants",
                "public_key": base64.b64encode(self._public_key(old_key)).decode("ascii"),
                "signature": self._signature(old_key, old_pairing.json()["challenge"]),
            },
        )
        self.assertEqual(old_claim.status_code, 202, old_claim.text)
        old_device_id = old_claim.json()["device_id"]
        approved = self.client.post(
            f"/devices/{old_device_id}/approve", headers=self.owner_headers
        )
        self.assertEqual(approved.status_code, 200, approved.text)

        for route in ("operations-write", "projects-read"):
            action = "device.operations_write" if route == "operations-write" else "device.shared_read"
            grant = self.client.post(
                f"/devices/{old_device_id}/{route}",
                json={
                    "enabled": True,
                    "proof": self._issue_grant_step_up_proof(old_device_id, action),
                },
                headers=self.owner_headers,
            )
            self.assertEqual(grant.status_code, 200, grant.text)

        old_session = self._issue_device_session(old_device_id, old_key)
        self.assertIn("device:operations:write", old_session["scopes"])
        self.assertIn("device:projects:read", old_session["scopes"])

        revoke_proof = self.client.post(
            f"/devices/{old_device_id}/revoke-proof",
            json={"password": self.password},
            headers=self.owner_headers,
        )
        self.assertEqual(revoke_proof.status_code, 200, revoke_proof.text)
        revoked = self.client.post(
            f"/devices/{old_device_id}/revoke",
            json={"proof": revoke_proof.json()["proof"]},
            headers=self.owner_headers,
        )
        self.assertEqual(revoked.status_code, 200, revoked.text)
        self.assertEqual(revoked.json()["status"], "revoked")
        self.assertEqual(
            self.client.post(f"/devices/{old_device_id}/session/challenge").status_code,
            401,
        )
        stale_session = self.client.get(
            "/devices/session",
            headers={"Authorization": f"Bearer {old_session['access_token']}"},
        )
        self.assertEqual(stale_session.status_code, 401)

        new_key = Ed25519PrivateKey.generate()
        new_pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(new_pairing.status_code, 201, new_pairing.text)
        new_claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": new_pairing.json()["pairing_code"],
                "device_name": "Replacement device without inherited grants",
                "public_key": base64.b64encode(self._public_key(new_key)).decode("ascii"),
                "signature": self._signature(new_key, new_pairing.json()["challenge"]),
            },
        )
        self.assertEqual(new_claim.status_code, 202, new_claim.text)
        new_device_id = new_claim.json()["device_id"]
        self.assertNotEqual(new_device_id, old_device_id)
        approved_new = self.client.post(
            f"/devices/{new_device_id}/approve", headers=self.owner_headers
        )
        self.assertEqual(approved_new.status_code, 200, approved_new.text)

        replacement_session = self._issue_device_session(new_device_id, new_key)
        self.assertEqual(replacement_session["scopes"], ["device:session:self"])



    def test_owner_planned_device_key_rotation_requires_both_keys_and_revokes_old_sessions(self) -> None:
        old_key = Ed25519PrivateKey.generate()
        new_key = Ed25519PrivateKey.generate()
        pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
        self.assertEqual(pairing.status_code, 201, pairing.text)
        pairing_data = pairing.json()
        old_public = base64.b64encode(self._public_key(old_key)).decode("ascii")
        claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing_data["pairing_code"],
                "device_name": "Rotation test device",
                "public_key": old_public,
                "signature": self._signature(old_key, pairing_data["challenge"]),
            },
        )
        self.assertEqual(claim.status_code, 202, claim.text)
        device_id = claim.json()["device_id"]
        approved = self.client.post(
            f"/devices/{device_id}/approve", headers=self.owner_headers
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        operations = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={
                "enabled": True,
                "proof": self._issue_grant_step_up_proof(device_id, "device.operations_write"),
            }, headers=self.owner_headers,
        )
        self.assertEqual(operations.status_code, 200, operations.text)
        shared_read = self.client.post(
            f"/devices/{device_id}/projects-read",
            json={
                "enabled": True,
                "proof": self._issue_grant_step_up_proof(device_id, "device.shared_read"),
            }, headers=self.owner_headers,
        )
        self.assertEqual(shared_read.status_code, 200, shared_read.text)
        # Grant changes invalidate existing sessions; create the session after grants.
        old_session = self._issue_device_session(device_id, old_key)

        new_public = base64.b64encode(self._public_key(new_key)).decode("ascii")
        started = self.client.post(
            f"/devices/{device_id}/key-rotation",
            json={"new_public_key": new_public},
            headers=self.owner_headers,
        )
        self.assertEqual(started.status_code, 201, started.text)
        rotation = started.json()
        self.assertEqual(rotation["status"], "pending")
        self.assertEqual(rotation["device_id"], device_id)
        self.assertEqual(rotation["expires_in_seconds"], 86400)

        wrong_key = Ed25519PrivateKey.generate()
        rejected = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, rotation["signing_message"]),
                "new_signature": self._signature(wrong_key, rotation["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(rejected.status_code, 409, rejected.text)

        proof = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, rotation["signing_message"]),
                "new_signature": self._signature(new_key, rotation["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(proof.status_code, 200, proof.text)
        self.assertEqual(proof.json()["status"], "proofed")

        committed = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/commit",
            headers=self.owner_headers,
        )
        self.assertEqual(committed.status_code, 200, committed.text)
        self.assertEqual(committed.json()["status"], "committed")
        self.assertEqual(committed.json()["device_id"], device_id)
        self.assertEqual(committed.json()["sessions_revoked"], 1)
        self.assertTrue(committed.json()["critical_grant_reapproval_required"])
        self.assertTrue(committed.json()["shared_read_grant_preserved"])

        stale = self.client.get(
            "/devices/session",
            headers={"Authorization": f"Bearer {old_session['access_token']}"},
        )
        self.assertEqual(stale.status_code, 401)

        new_session = self._issue_device_session(device_id, new_key)
        self.assertEqual(new_session["device_id"], device_id)
        self.assertEqual(
            new_session["scopes"],
            ["device:session:self", "device:projects:read"],
        )
        old_key_challenge = self.client.post(f"/devices/{device_id}/session/challenge")
        self.assertEqual(old_key_challenge.status_code, 201, old_key_challenge.text)
        old_key_replay = self.client.post(
            "/devices/session",
            json={
                "challenge_id": old_key_challenge.json()["challenge_id"],
                "signature": self._signature(
                    old_key, old_key_challenge.json()["signing_message"]
                ),
            },
        )
        self.assertEqual(old_key_replay.status_code, 401)

        replay = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/commit",
            headers=self.owner_headers,
        )
        self.assertEqual(replay.status_code, 409, replay.text)


    def test_rotation_wrong_device_expiry_cancellation_and_commit_rollback(self) -> None:
        def create_trusted_device(key: Ed25519PrivateKey, name: str) -> str:
            pairing = self.client.post("/devices/pairing", headers=self.owner_headers)
            self.assertEqual(pairing.status_code, 201, pairing.text)
            data = pairing.json()
            public_key = base64.b64encode(self._public_key(key)).decode("ascii")
            claim = self.client.post(
                "/devices/claim",
                json={
                    "pairing_code": data["pairing_code"],
                    "device_name": name,
                    "public_key": public_key,
                    "signature": self._signature(key, data["challenge"]),
                },
            )
            self.assertEqual(claim.status_code, 202, claim.text)
            device_id = claim.json()["device_id"]
            approved = self.client.post(
                f"/devices/{device_id}/approve", headers=self.owner_headers
            )
            self.assertEqual(approved.status_code, 200, approved.text)
            return device_id

        old_key = Ed25519PrivateKey.generate()
        other_key = Ed25519PrivateKey.generate()
        new_key = Ed25519PrivateKey.generate()
        cancelled_key = Ed25519PrivateKey.generate()
        expired_key = Ed25519PrivateKey.generate()
        device_id = create_trusted_device(old_key, "Rotation owner device")
        other_device_id = create_trusted_device(other_key, "Different trusted device")
        grant = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={
                "enabled": True,
                "proof": self._issue_grant_step_up_proof(device_id, "device.operations_write"),
            }, headers=self.owner_headers,
        )
        self.assertEqual(grant.status_code, 200, grant.text)
        # Grant changes invalidate existing sessions; create the session afterward.
        old_session = self._issue_device_session(device_id, old_key)

        # A rotation ID cannot be used through a different Device route.
        cancelled = self.client.post(
            f"/devices/{device_id}/key-rotation",
            json={"new_public_key": base64.b64encode(self._public_key(cancelled_key)).decode("ascii")},
            headers=self.owner_headers,
        )
        self.assertEqual(cancelled.status_code, 201, cancelled.text)
        rotation = cancelled.json()
        wrong_device = self.client.post(
            f"/devices/{other_device_id}/key-rotation/{rotation['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, rotation["signing_message"]),
                "new_signature": self._signature(cancelled_key, rotation["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(wrong_device.status_code, 409, wrong_device.text)
        cancelled_result = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/cancel",
            headers=self.owner_headers,
        )
        self.assertEqual(cancelled_result.status_code, 200, cancelled_result.text)
        self.assertEqual(cancelled_result.json()["status"], "cancelled")
        replay_cancelled = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, rotation["signing_message"]),
                "new_signature": self._signature(cancelled_key, rotation["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(replay_cancelled.status_code, 409)

        # An expired transition cannot accept proofs and does not replace the old key.
        expired = self.client.post(
            f"/devices/{device_id}/key-rotation",
            json={"new_public_key": base64.b64encode(self._public_key(expired_key)).decode("ascii")},
            headers=self.owner_headers,
        )
        self.assertEqual(expired.status_code, 201, expired.text)
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_key_rotations SET expires_at=? WHERE rotation_id=?",
                ("2000-01-01T00:00:00Z", expired.json()["rotation_id"]),
            )
        expired_proof = self.client.post(
            f"/devices/{device_id}/key-rotation/{expired.json()['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, expired.json()["signing_message"]),
                "new_signature": self._signature(expired_key, expired.json()["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(expired_proof.status_code, 409)

        # Inject a failure after key/session/grant updates have begun. SQLite must
        # roll the whole commit back, leaving the old key, session and grant intact.
        started = self.client.post(
            f"/devices/{device_id}/key-rotation",
            json={"new_public_key": base64.b64encode(self._public_key(new_key)).decode("ascii")},
            headers=self.owner_headers,
        )
        self.assertEqual(started.status_code, 201, started.text)
        rotation = started.json()
        proof = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/proof",
            json={
                "old_signature": self._signature(old_key, rotation["signing_message"]),
                "new_signature": self._signature(new_key, rotation["signing_message"]),
            },
            headers=self.owner_headers,
        )
        self.assertEqual(proof.status_code, 200, proof.text)
        with self.app.state.database.connection() as connection:
            connection.execute(
                """CREATE TRIGGER fail_device_key_rotation_commit
                   BEFORE UPDATE OF status ON device_key_rotations
                   WHEN NEW.status='committed'
                   BEGIN SELECT RAISE(ABORT, 'injected rotation commit failure'); END"""
            )
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                self.client.post(
                    f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/commit",
                    headers=self.owner_headers,
                )
            with self.app.state.database.connection() as connection:
                device = connection.execute(
                    "SELECT key_fingerprint FROM trusted_devices WHERE device_id=?",
                    (device_id,),
                ).fetchone()
                rotation_row = connection.execute(
                    "SELECT status FROM device_key_rotations WHERE rotation_id=?",
                    (rotation["rotation_id"],),
                ).fetchone()
                grant_row = connection.execute(
                    "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                    (device_id,),
                ).fetchone()
            self.assertEqual(
                device["key_fingerprint"],
                rotation["old_key_fingerprint"],
            )
            self.assertEqual(rotation_row["status"], "proofed")
            self.assertIsNone(grant_row["revoked_at"])
            self.assertEqual(
                self.client.get(
                    "/devices/session",
                    headers={"Authorization": f"Bearer {old_session['access_token']}"},
                ).status_code,
                200,
            )
        finally:
            with self.app.state.database.connection() as connection:
                connection.execute("DROP TRIGGER IF EXISTS fail_device_key_rotation_commit")

        committed = self.client.post(
            f"/devices/{device_id}/key-rotation/{rotation['rotation_id']}/commit",
            headers=self.owner_headers,
        )
        self.assertEqual(committed.status_code, 200, committed.text)
        self.assertEqual(
            self.client.get(
                "/devices/session",
                headers={"Authorization": f"Bearer {old_session['access_token']}"},
            ).status_code,
            401,
        )

if __name__ == "__main__":
    unittest.main()
