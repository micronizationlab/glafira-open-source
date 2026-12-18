from __future__ import annotations

import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.operations import OperationJournal
from glafira_core.shared_entities import apply_shared_entity_operation


class SharedOperationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings)
        self.client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        )
        self.client.__enter__()
        self.store = IdentityStore(self.app.state.database)
        password = "a sufficiently long owner password"
        self.store.setup_owner(password)
        self.owner_token = self.store.authenticate(password)
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Shared data test",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                self.private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_id = claim["device_id"]
        self.store.approve_device(self.device_id, self.owner_token)

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def _grant_step_up_proof(self, action: str) -> str:
        proof = self.store.issue_owner_action_proof(
            self.device_id, self.owner_token,
            "a sufficiently long owner password", action,
        )
        self.assertIsNotNone(proof)
        return str(proof)

    def _grant_operations_write(self, enabled: bool) -> dict:
        proof = self._grant_step_up_proof("device.operations_write")
        response = self.client.post(
            f"/devices/{self.device_id}/operations-write",
            json={"enabled": enabled, "proof": proof},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def issue_session(self) -> str:
        challenge = self.store.start_device_session_challenge(self.device_id)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        return str(self.store.issue_device_session(
            challenge["challenge_id"], signature
        )["access_token"])


    def issue_other_device_session(self) -> str:
        other_key = Ed25519PrivateKey.generate()
        public_key = other_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Second device",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                other_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.store.approve_device(claim["device_id"], self.owner_token)
        challenge = self.store.start_device_session_challenge(claim["device_id"])
        signature = base64.b64encode(
            other_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        return str(self.store.issue_device_session(
            challenge["challenge_id"], signature
        )["access_token"])

    def test_write_requires_explicit_owner_grant_and_returns_durable_receipts(self) -> None:
        token = self.issue_session()
        operation = {
            "operation_id": "project-create-1",
            "idempotency_key": "project-idempotency-1",
            "domain": "projects",
            "aggregate_id": "project-1",
            "operation_type": "project.create",
            "schema_version": 1,
            "payload": {"name": "Roadmap", "description": "Shared work"},
            "base_version": 0,
            "device_sequence": 1,
        }
        headers = {"Authorization": f"Bearer {token}"}
        unauthenticated = self.client.post("/bridge/v1/operations", json=operation)
        self.assertEqual(unauthenticated.status_code, 401)
        invalid_token = self.client.post(
            "/bridge/v1/operations", json=operation,
            headers={"Authorization": "Bearer invalid-session-token"},
        )
        self.assertEqual(invalid_token.status_code, 401)
        denied = self.client.post("/bridge/v1/operations", json=operation, headers=headers)
        self.assertEqual(denied.status_code, 403)

        malformed_grant = self.client.post(
            f"/devices/{self.device_id}/operations-write",
            json={"enabled": 1},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(malformed_grant.status_code, 422)

        grant = self._grant_operations_write(True)
        self.assertTrue(grant["enabled"])
        self.assertTrue(grant["sessions_invalidated"])

        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        accepted = self.client.post("/bridge/v1/operations", json=operation, headers=headers)
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(accepted.json()["status"], "applied")
        self.assertEqual(accepted.json()["result"]["version"], 1)
        self.assertRegex(accepted.json()["request_fingerprint"], r"^[0-9a-f]{64}$")
        session = self.store.get_device_session(token)
        canonical = {
            "aggregate_id": operation["aggregate_id"],
            "base_version": operation["base_version"],
            "causal_parent_id": None,
            "device_id": self.device_id,
            "device_sequence": operation["device_sequence"],
            "domain": operation["domain"],
            "idempotency_key": operation["idempotency_key"],
            "operation_id": operation["operation_id"],
            "operation_type": operation["operation_type"],
            "owner_id": session["owner_scope_id"],
            "payload": operation["payload"],
            "schema_version": operation["schema_version"],
        }
        expected_fingerprint = hashlib.sha256(
            json.dumps(
                canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        self.assertEqual(accepted.json()["request_fingerprint"], expected_fingerprint)
        with self.app.state.database.connection() as connection:
            stored = connection.execute(
                "SELECT owner_id FROM operation_log WHERE operation_id=?",
                (operation["operation_id"],),
            ).fetchone()
        self.assertEqual(stored["owner_id"], "1")
        self.assertNotIn("owner_id", accepted.json())

        replay = self.client.post("/bridge/v1/operations", json=operation, headers=headers)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json()["operation_id"], accepted.json()["operation_id"])
        self.assertEqual(replay.json()["committed_at"], accepted.json()["committed_at"])
        self.assertEqual(replay.json()["request_fingerprint"], accepted.json()["request_fingerprint"])

        task_operation = {
            "operation_id": "task-create-api-1",
            "idempotency_key": "task-create-api-idem-1",
            "domain": "tasks",
            "aggregate_id": "task-api-1",
            "operation_type": "task.create",
            "schema_version": 1,
            "payload": {"title": "Deliver the Bridge"},
            "base_version": 0,
            "device_sequence": 2,
        }
        task_accepted = self.client.post(
            "/bridge/v1/operations", json=task_operation, headers=headers
        )
        self.assertEqual(task_accepted.status_code, 200, task_accepted.text)
        self.assertEqual(task_accepted.json()["status"], "applied")
        self.assertEqual(task_accepted.json()["domain"], "tasks")

        changed_replay = {
            **operation,
            "payload": {"name": "Changed payload"},
        }
        conflict = self.client.post(
            "/bridge/v1/operations", json=changed_replay, headers=headers
        )
        self.assertEqual(conflict.status_code, 409)

        duplicate_sequence = {
            **operation,
            "operation_id": "project-create-duplicate-sequence",
            "idempotency_key": "project-idempotency-duplicate-sequence",
            "aggregate_id": "project-duplicate-sequence",
        }
        sequence_conflict = self.client.post(
            "/bridge/v1/operations", json=duplicate_sequence, headers=headers
        )
        self.assertEqual(sequence_conflict.status_code, 409)

        receipt = self.client.get(
            f"/bridge/v1/operations/{operation['operation_id']}", headers=headers
        )
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt.json()["status"], "applied")
        self.assertEqual(receipt.json()["request_fingerprint"], accepted.json()["request_fingerprint"])
        self.assertNotIn("payload", receipt.json())

        other_token = self.issue_other_device_session()
        other_device_receipt = self.client.get(
            f"/bridge/v1/operations/{operation['operation_id']}",
            headers={"Authorization": f"Bearer {other_token}"},
        )
        self.assertEqual(other_device_receipt.status_code, 404)



    def test_client_cannot_supply_owner_scope_or_internal_owner_id(self) -> None:
        token = self.issue_session()
        operation = {
            "operation_id": "client-owner-scope-operation",
            "idempotency_key": "client-owner-scope-idempotency",
            "domain": "projects",
            "aggregate_id": "client-owner-scope-project",
            "operation_type": "project.create",
            "schema_version": 1,
            "payload": {"name": "Rejected client identity"},
            "base_version": 0,
            "device_sequence": 1,
            "owner_scope_id": "owner_" + "A" * 32,
            "owner_id": "1",
        }
        response = self.client.post(
            "/bridge/v1/operations",
            json=operation,
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 422)
        with self.app.state.database.connection() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM operation_log WHERE operation_id=?",
                (operation["operation_id"],),
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_missing_or_invalid_owner_scope_fails_closed_before_operation_admission(self) -> None:
        token = self.issue_session()
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE core_metadata SET value=? WHERE key='owner_scope_id'",
                ("invalid-owner-scope",),
            )
        response = self.client.post(
            "/bridge/v1/operations",
            json={
                "operation_id": "invalid-scope-operation",
                "idempotency_key": "invalid-scope-idempotency",
                "domain": "projects",
                "aggregate_id": "invalid-scope-project",
                "operation_type": "project.create",
                "schema_version": 1,
                "payload": {"name": "Must not be admitted"},
                "base_version": 0,
                "device_sequence": 1,
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 401)
        with self.app.state.database.connection() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM operation_log WHERE operation_id=?",
                ("invalid-scope-operation",),
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_receipt_lookup_requires_the_device_self_session_scope(self) -> None:
        token = self.issue_session()
        session = self.store.get_device_session(token)
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_sessions SET scopes_json=? WHERE session_id=?",
                ("[]", session["session_id"]),
            )

        response = self.client.get(
            "/bridge/v1/operations/unknown-operation",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 403)

    def test_pending_operation_replay_survives_device_session_renewal(self) -> None:
        self.store.set_device_operations_write(self.device_id, True, self.owner_token, self._grant_step_up_proof("device.operations_write"))
        old_token = self.issue_session()
        operation = {
            "operation_id": "renewal-replay-operation",
            "idempotency_key": "renewal-replay-idempotency",
            "domain": "projects",
            "aggregate_id": "renewal-replay-project",
            "operation_type": "project.create",
            "schema_version": 1,
            "payload": {"name": "Recovered after renewal"},
            "base_version": 0,
            "device_sequence": 1,
        }
        journal = OperationJournal(self.app.state.database)
        old_session = self.store.get_device_session(old_token)
        pending = journal.record(
            **{
                "operation_id": operation["operation_id"],
                "idempotency_key": operation["idempotency_key"],
                "owner_id": "1",
                "device_id": self.device_id,
                "session_id": old_session["session_id"],
                "domain": operation["domain"],
                "aggregate_id": operation["aggregate_id"],
                "operation_type": operation["operation_type"],
                "schema_version": operation["schema_version"],
                "payload": operation["payload"],
                "base_version": operation["base_version"],
                "device_sequence": operation["device_sequence"],
                "require_device_write_grant": True,
            }
        )
        self.assertEqual(pending.status, "pending")

        challenge = self.store.start_device_session_renewal_challenge(old_token)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.store.renew_device_session(
            old_token, challenge["challenge_id"], signature
        )
        new_token = str(renewed["access_token"])
        response = self.client.post(
            "/bridge/v1/operations",
            json=operation,
            headers={"Authorization": f"Bearer {new_token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "applied")
        self.assertEqual(response.json()["operation_id"], pending.operation_id)

    def test_revoked_grant_is_rechecked_inside_atomic_apply_transaction(self) -> None:
        self.store.set_device_operations_write(self.device_id, True, self.owner_token, self._grant_step_up_proof("device.operations_write"))
        token = self.issue_session()
        journal = OperationJournal(self.app.state.database)
        operation = journal.record(
            operation_id="revocation-race-op",
            idempotency_key="revocation-race-idem",
            owner_id="1",
            device_id=self.device_id,
            session_id=self.store.get_device_session(token)["session_id"],
            domain="projects",
            aggregate_id="revocation-race-project",
            operation_type="project.create",
            schema_version=1,
            payload={"name": "Must not commit"},
            base_version=0,
            device_sequence=1,
            require_device_write_grant=True,
        )
        self.store.set_device_operations_write(
            self.device_id, False, self.owner_token,
            self._grant_step_up_proof("device.operations_write"),
        )
        result = journal.apply(
            operation.operation_id,
            apply_shared_entity_operation,
            require_device_write_grant=True,
        )
        self.assertEqual(result.status, "quarantined")
        self.assertEqual(result.failure_code, "permission_revoked")
        with self.app.state.database.connection() as connection:
            entity = connection.execute(
                "SELECT 1 FROM shared_entities WHERE domain='projects' AND aggregate_id=?",
                ("revocation-race-project",),
            ).fetchone()
        self.assertIsNone(entity)

    def test_stale_version_is_quarantined_and_private_notes_are_not_accepted(self) -> None:
        self._grant_operations_write(True)
        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        create = {
            "operation_id": "project-create-2",
            "idempotency_key": "project-idempotency-2",
            "domain": "projects",
            "aggregate_id": "project-2",
            "operation_type": "project.create",
            "schema_version": 1,
            "payload": {"name": "Roadmap"},
            "base_version": 0,
            "device_sequence": 1,
        }
        create_response = self.client.post("/bridge/v1/operations", json=create, headers=headers)
        self.assertEqual(create_response.status_code, 200, create_response.text)
        stale = {
            **create,
            "operation_id": "project-update-stale",
            "idempotency_key": "project-idempotency-stale",
            "operation_type": "project.update",
            "payload": {"name": "Stale edit"},
            "base_version": 0,
            "device_sequence": 2,
        }
        response = self.client.post("/bridge/v1/operations", json=stale, headers=headers)
        self.assertEqual(response.status_code, 409)
        receipt = self.client.get(
            "/bridge/v1/operations/project-update-stale", headers=headers
        )
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt.json()["status"], "quarantined")

        private_note = {
            **create,
            "operation_id": "private-note",
            "idempotency_key": "private-note-idem",
            "domain": "notes",
            "aggregate_id": "private-note",
            "operation_type": "note.create",
            "payload": {"text": "must remain local"},
            "device_sequence": 3,
        }
        rejected = self.client.post(
            "/bridge/v1/operations", json=private_note, headers=headers
        )
        self.assertEqual(rejected.status_code, 422)


if __name__ == "__main__":
    unittest.main()
