from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.identity import IdentityError, IdentityStore


class DeviceSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother.sqlite3")
        self.database.initialize()
        self.store = IdentityStore(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def register_device(self, *, approve: bool = True):
        pairing = self.store.start_pairing()
        private_key = Ed25519PrivateKey.generate()
        raw_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="GLAFIRA test device",
            public_key=base64.b64encode(raw_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        if approve:
            self.store.approve_device(claim["device_id"])
        return claim["device_id"], private_key

    def authenticate_device(self, device_id: str, private_key: Ed25519PrivateKey) -> str:
        challenge = self.store.start_device_auth(device_id)
        payload = base64.b64decode(challenge["signing_payload"], validate=True)
        signature = base64.b64encode(private_key.sign(payload)).decode("ascii")
        return self.store.exchange_device_auth(
            device_id=device_id,
            challenge_id=challenge["challenge_id"],
            signature=signature,
        )

    def test_approved_device_receives_single_use_revocable_session(self) -> None:
        device_id, private_key = self.register_device()
        token = self.authenticate_device(device_id, private_key)
        self.assertTrue(self.store.device_session_is_valid(token))
        details = self.store.device_session_info(token)
        self.assertIsNotNone(details)
        assert details is not None
        self.assertEqual(details["device_id"], device_id)
        self.assertEqual(details["device_name"], "GLAFIRA test device")

        challenge = self.store.start_device_auth(device_id)
        payload = base64.b64decode(challenge["signing_payload"], validate=True)
        signature = base64.b64encode(private_key.sign(payload)).decode("ascii")
        with self.assertRaises(IdentityError):
            self.store.exchange_device_auth(
                device_id=device_id,
                challenge_id=challenge["challenge_id"],
                signature=signature,
            )
        self.store.revoke_device_session(token)
        self.assertFalse(self.store.device_session_is_valid(token))

    def test_pending_device_cannot_obtain_auth_challenge(self) -> None:
        device_id, _ = self.register_device(approve=False)
        with self.assertRaises(IdentityError):
            self.store.start_device_auth(device_id)

    def test_invalid_signature_does_not_consume_challenge(self) -> None:
        device_id, private_key = self.register_device()
        challenge = self.store.start_device_auth(device_id)
        payload = base64.b64decode(challenge["signing_payload"], validate=True)
        attacker = Ed25519PrivateKey.generate()
        invalid = base64.b64encode(attacker.sign(payload)).decode("ascii")
        with self.assertRaises(IdentityError):
            self.store.exchange_device_auth(
                device_id=device_id,
                challenge_id=challenge["challenge_id"],
                signature=invalid,
            )
        valid = base64.b64encode(private_key.sign(payload)).decode("ascii")
        token = self.store.exchange_device_auth(
            device_id=device_id,
            challenge_id=challenge["challenge_id"],
            signature=valid,
        )
        self.assertTrue(self.store.device_session_is_valid(token))

    def test_revoking_device_invalidates_all_issued_sessions(self) -> None:
        device_id, private_key = self.register_device()
        first = self.authenticate_device(device_id, private_key)
        second = self.authenticate_device(device_id, private_key)
        self.assertTrue(self.store.device_session_is_valid(first))
        self.assertTrue(self.store.device_session_is_valid(second))
        self.store.revoke_device(device_id)
        self.assertFalse(self.store.device_session_is_valid(first))
        self.assertFalse(self.store.device_session_is_valid(second))
        with self.assertRaises(IdentityError):
            self.store.start_device_auth(device_id)

    def test_v7_database_migrates_device_session_tables_to_v8(self) -> None:
        self.assertEqual(SCHEMA_VERSION, 8)
        with self.database.connection() as connection:
            connection.execute("DROP TABLE device_sessions")
            connection.execute("DROP TABLE device_auth_challenges")
            connection.execute(
                "UPDATE core_metadata SET value='7' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 7")
        self.database.initialize()
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 8)
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertTrue({"device_sessions", "device_auth_challenges"} <= tables)


class DeviceSessionApiTests(unittest.TestCase):
    def test_device_session_api_requires_approved_key_and_revokes_on_device_removal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            with patch.dict("os.environ", {"GLAFIRA_OWNER_SETUP_TOKEN": "s" * 48}):
                app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                password = "a sufficiently long owner password"
                self.assertEqual(
                    client.post(
                        "/auth/setup",
                        json={"password": password},
                        headers={"X-GLAFIRA-Setup-Token": "s" * 48},
                    ).status_code,
                    201,
                )
                owner_login = client.post("/auth/login", json={"password": password})
                owner_headers = {
                    "Authorization": f"Bearer {owner_login.json()['access_token']}"
                }
                pairing = client.post(
                    "/devices/pairing/start", headers=owner_headers
                ).json()
                private_key = Ed25519PrivateKey.generate()
                raw_key = private_key.public_key().public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                )
                claim = client.post(
                    "/devices/pairing/claim",
                    json={
                        "pairing_code": pairing["pairing_code"],
                        "device_name": "Android",
                        "public_key": base64.b64encode(raw_key).decode("ascii"),
                        "signature": base64.b64encode(
                            private_key.sign(pairing["challenge"].encode("utf-8"))
                        ).decode("ascii"),
                    },
                )
                self.assertEqual(claim.status_code, 202)
                device_id = claim.json()["device_id"]
                self.assertEqual(
                    client.post(f"/devices/{device_id}/approve", headers=owner_headers).status_code,
                    204,
                )
                challenge = client.post(
                    "/devices/auth/challenge", json={"device_id": device_id}
                )
                self.assertEqual(challenge.status_code, 200)
                challenge_data = challenge.json()
                payload = base64.b64decode(
                    challenge_data["signing_payload"], validate=True
                )
                exchange = client.post(
                    "/devices/auth/exchange",
                    json={
                        "device_id": device_id,
                        "challenge_id": challenge_data["challenge_id"],
                        "signature": base64.b64encode(
                            private_key.sign(payload)
                        ).decode("ascii"),
                    },
                )
                self.assertEqual(exchange.status_code, 200)
                device_headers = {
                    "Authorization": f"Bearer {exchange.json()['access_token']}"
                }
                self.assertEqual(client.get("/devices/me", headers=device_headers).status_code, 200)
                self.assertEqual(
                    client.post(f"/devices/{device_id}/revoke", headers=owner_headers).status_code,
                    204,
                )
                self.assertEqual(client.get("/devices/me", headers=device_headers).status_code, 401)


if __name__ == "__main__":
    unittest.main()
