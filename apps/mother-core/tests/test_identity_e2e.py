from __future__ import annotations

import base64
import tempfile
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
        self.client_context = TestClient(
            create_app(settings=settings, setup_token=self.setup_token.encode("ascii")),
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

    def _pair_and_approve(self, key: Ed25519PrivateKey) -> str:
        pairing = self.client.post(
            "/devices/pairing",
            headers=self.owner_headers,
        )
        self.assertEqual(pairing.status_code, 201, pairing.text)
        pairing_data = pairing.json()
        public_key = base64.b64encode(self._public_key(key)).decode("ascii")
        claim = self.client.post(
            "/devices/claim",
            json={
                "pairing_code": pairing_data["pairing_code"],
                "device_name": "E2E trusted device",
                "public_key": public_key,
                "signature": self._signature(key, pairing_data["challenge"]),
            },
        )
        self.assertEqual(claim.status_code, 202, claim.text)
        device_id = claim.json()["device_id"]
        self.assertEqual(claim.json()["status"], "pending")
        approval = self.client.post(
            f"/devices/{device_id}/approve",
            headers=self.owner_headers,
        )
        self.assertEqual(approval.status_code, 200, approval.text)
        self.assertEqual(approval.json()["status"], "trusted")
        return device_id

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

    def _renew_device_session(
        self, token: str, key: Ed25519PrivateKey
    ) -> dict[str, object]:
        headers = {"Authorization": f"Bearer {token}"}
        challenge = self.client.post(
            "/devices/session/renew/challenge",
            headers=headers,
        )
        self.assertEqual(challenge.status_code, 201, challenge.text)
        payload = challenge.json()
        renewed = self.client.post(
            "/devices/session/renew",
            json={
                "challenge_id": payload["challenge_id"],
                "signature": self._signature(key, payload["signing_message"]),
            },
            headers=headers,
        )
        self.assertEqual(renewed.status_code, 200, renewed.text)
        return renewed.json()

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
            json={"enabled": True},
            headers=self.owner_headers,
        )
        self.assertEqual(grant.status_code, 200, grant.text)
        self.assertEqual(grant.json()["scope"], "device:operations:write")

        elevated = self._renew_device_session(str(initial["access_token"]), device_key)
        self.assertIn("device:operations:write", elevated["scopes"])

        revoke_grant = self.client.post(
            f"/devices/{device_id}/operations-write",
            json={"enabled": False},
            headers=self.owner_headers,
        )
        self.assertEqual(revoke_grant.status_code, 200, revoke_grant.text)

        reduced = self._renew_device_session(str(elevated["access_token"]), device_key)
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

        stale_session = self.client.get(
            "/devices/session",
            headers={"Authorization": f"Bearer {reduced['access_token']}"},
        )
        self.assertEqual(stale_session.status_code, 401)


if __name__ == "__main__":
    unittest.main()
