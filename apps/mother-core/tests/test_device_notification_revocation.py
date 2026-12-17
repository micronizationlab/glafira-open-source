from __future__ import annotations

import base64
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.notifications import NotificationOutbox


_PASSWORD = "a sufficiently long owner password"
_MESSAGE = "A security event needs review"


class DeviceNotificationRevocationTests(unittest.TestCase):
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
            json={"password": _PASSWORD},
            headers={"X-GLAFIRA-Setup-Token": "s" * 48},
        )
        self.assertEqual(setup.status_code, 201)
        login = self.client.post("/auth/login", json={"password": _PASSWORD})
        self.assertEqual(login.status_code, 200)
        self.owner_token = login.json()["access_token"]
        self.owner_headers = {"Authorization": f"Bearer {self.owner_token}"}
        self.store = IdentityStore(self.app.state.database)
        self.outbox = NotificationOutbox(self.app.state.database)
        self.device_a = self._create_device("Device A")
        self.device_b = self._create_device("Device B")

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def _create_device(self, name: str) -> str:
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
        return device_id

    def _snapshot_and_deliver(self) -> dict[str, str]:
        created = datetime.now(timezone.utc)
        with self.app.state.database.connection() as connection:
            inserted = NotificationOutbox.snapshot(
                connection,
                source_event_id="evt-device-revoke",
                safe_message=_MESSAGE,
                opaque_reference="opaque-event-ref",
                created_at=created,
            )
        self.assertEqual(inserted, 2)
        delivered = {}
        for device_id in (self.device_a, self.device_b):
            items = self.outbox.poll(device_id=device_id, now=created)
            self.assertEqual(len(items), 1)
            delivered[device_id] = items[0]["obligation_id"]
        return delivered

    def _revoke_proof(self, device_id: str) -> str:
        response = self.client.post(
            f"/devices/{device_id}/revoke-proof",
            json={"password": _PASSWORD},
            headers=self.owner_headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["proof"]

    def test_device_revocation_marks_only_its_obligations_revoked(self) -> None:
        obligations = self._snapshot_and_deliver()
        proof = self._revoke_proof(self.device_a)
        response = self.client.post(
            f"/devices/{self.device_a}/revoke",
            json={"proof": proof},
            headers=self.owner_headers,
        )
        self.assertEqual(response.status_code, 200, response.text)

        with self.app.state.database.connection() as connection:
            revoked = connection.execute(
                "SELECT delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id=?",
                (obligations[self.device_a], self.device_a),
            ).fetchone()
            untouched = connection.execute(
                "SELECT delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id=?",
                (obligations[self.device_b], self.device_b),
            ).fetchone()
        self.assertEqual(revoked["delivery_status"], "revoked")
        self.assertEqual(revoked["acknowledgement_status"], "pending")
        self.assertEqual(untouched["delivery_status"], "delivered")
        self.assertEqual(untouched["acknowledgement_status"], "pending")
        with self.app.state.database.connection() as connection:
            obligation_count = connection.execute(
                "SELECT COUNT(*) FROM notification_outbox WHERE source_event_id='evt-device-revoke'"
            ).fetchone()[0]
        self.assertEqual(obligation_count, 2)

    def test_notification_revocation_failure_rolls_back_device_and_audit(self) -> None:
        obligations = self._snapshot_and_deliver()
        proof = self._revoke_proof(self.device_a)
        with patch.object(
            NotificationOutbox,
            "mark_revoked",
            side_effect=sqlite3.IntegrityError("injected notification revocation failure"),
        ):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "injected notification revocation failure"):
                self.store.revoke_device(self.device_a, self.owner_token, proof)

        with self.app.state.database.connection() as connection:
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (self.device_a,)
            ).fetchone()
            obligation = connection.execute(
                "SELECT delivery_status FROM notification_outbox WHERE obligation_id=? AND device_id=?",
                (obligations[self.device_a], self.device_a),
            ).fetchone()
            other_obligation = connection.execute(
                "SELECT delivery_status FROM notification_outbox WHERE obligation_id=? AND device_id=?",
                (obligations[self.device_b], self.device_b),
            ).fetchone()
            audit = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_type='device.revoked' "
                "AND json_extract(metadata_json,'$.device_ref')=?",
                (self.device_a,),
            ).fetchone()
        self.assertEqual(device["status"], "trusted")
        self.assertEqual(obligation["delivery_status"], "delivered")
        self.assertEqual(other_obligation["delivery_status"], "delivered")
        self.assertIsNone(audit)


if __name__ == "__main__":
    unittest.main()
