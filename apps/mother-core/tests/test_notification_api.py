from __future__ import annotations

import base64
import hashlib
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.notifications import NotificationOutbox


class AuthenticatedNotificationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings, setup_token=b"s" * 48)
        self.client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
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
        self.store = IdentityStore(self.app.state.database)
        self.owner_token = login.json()["access_token"]
        self.device_a = self._create_device("Device A")
        self.device_b = self._create_device("Device B")

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def _create_device(self, name: str) -> dict[str, str]:
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name=name,
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        device_id = claim["device_id"]
        self.store.approve_device(device_id, self.owner_token)
        challenge = self.store.start_device_session_challenge(device_id)
        session = self.store.issue_device_session(
            challenge["challenge_id"],
            base64.b64encode(
                private_key.sign(challenge["signing_message"].encode("utf-8"))
            ).decode("ascii"),
        )
        return {"device_id": device_id, "token": session["access_token"]}

    def _seed_notification(self) -> str:
        with self.app.state.database.connection() as connection:
            inserted = NotificationOutbox.snapshot(
                connection,
                source_event_id="evt-authenticated-poll",
                safe_message="A security event needs review",
                opaque_reference="opaque-event-ref",
                created_at=datetime.now(timezone.utc),
            )
        self.assertEqual(inserted, 2)
        with self.app.state.database.connection() as connection:
            row = connection.execute(
                "SELECT obligation_id FROM notification_outbox WHERE source_event_id=? AND device_id=?",
                ("evt-authenticated-poll", self.device_a["device_id"]),
            ).fetchone()
        return str(row["obligation_id"])

    def test_poll_and_ack_are_bound_to_authenticated_device(self) -> None:
        obligation_id = self._seed_notification()
        headers_a = {"Authorization": f"Bearer {self.device_a['token']}"}
        headers_b = {"Authorization": f"Bearer {self.device_b['token']}"}

        poll = self.client.get(
            "/devices/notifications",
            params={"device_id": self.device_b["device_id"]},
            headers=headers_a,
        )
        self.assertEqual(poll.status_code, 200)
        self.assertEqual(poll.headers.get("Cache-Control"), "no-store")
        self.assertEqual(len(poll.json()["notifications"]), 1)
        item = poll.json()["notifications"][0]
        self.assertEqual(item["obligation_id"], obligation_id)
        self.assertEqual(item["safe_message"], "A security event needs review")
        self.assertEqual(item["opaque_reference"], "opaque-event-ref")
        self.assertNotIn("device_id", item)
        self.assertNotIn("token", str(item).lower())

        wrong_device_ack = self.client.post(
            f"/devices/notifications/{obligation_id}/ack", headers=headers_b
        )
        self.assertEqual(wrong_device_ack.status_code, 200)
        self.assertFalse(wrong_device_ack.json()["acknowledged"])

        ack = self.client.post(
            f"/devices/notifications/{obligation_id}/ack", headers=headers_a
        )
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(ack.headers.get("Cache-Control"), "no-store")
        self.assertTrue(ack.json()["acknowledged"])
        duplicate_ack = self.client.post(
            f"/bridge/v1/notifications/{obligation_id}/ack", headers=headers_a
        )
        self.assertEqual(duplicate_ack.status_code, 200)
        self.assertTrue(duplicate_ack.json()["acknowledged"])
        bridge_poll = self.client.get(
            "/bridge/v1/notifications", headers=headers_a
        )
        self.assertEqual(bridge_poll.status_code, 200)
        self.assertEqual(bridge_poll.headers.get("Cache-Control"), "no-store")
        self.assertEqual(bridge_poll.json()["notifications"], [])

    def test_invalid_or_revoked_session_cannot_poll_or_ack(self) -> None:
        obligation_id = self._seed_notification()
        invalid = self.client.get("/devices/notifications")
        self.assertEqual(invalid.status_code, 401)

        self.assertTrue(self.store.revoke_device_session(self.device_a["token"]))
        headers = {"Authorization": f"Bearer {self.device_a['token']}"}
        poll = self.client.get("/devices/notifications", headers=headers)
        self.assertEqual(poll.status_code, 401)
        ack = self.client.post(
            f"/devices/notifications/{obligation_id}/ack", headers=headers
        )
        self.assertEqual(ack.status_code, 401)


    def test_expired_device_session_cannot_poll_or_ack(self) -> None:
        obligation_id = self._seed_notification()
        token_hash = hashlib.sha256(self.device_a["token"].encode("utf-8")).hexdigest()
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE device_sessions SET expires_at=?, absolute_expires_at=? WHERE token_hash=?",
                ("2000-01-01T00:00:00.000Z", "2000-01-01T00:00:00.000Z", token_hash),
            )
        headers = {"Authorization": f"Bearer {self.device_a['token']}"}
        poll = self.client.get("/devices/notifications", headers=headers)
        self.assertEqual(poll.status_code, 401)
        ack = self.client.post(
            f"/devices/notifications/{obligation_id}/ack", headers=headers
        )
        self.assertEqual(ack.status_code, 401)



if __name__ == "__main__":
    unittest.main()
