from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.identity import IdentityError, IdentityStore


class IdentityStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother.sqlite3")
        self.database.initialize()
        self.store = IdentityStore(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_owner_setup_login_session_and_logout(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        with self.assertRaises(IdentityError):
            self.store.setup_owner("another secure password")
        self.assertIsNone(self.store.authenticate("incorrect password"))
        token = self.store.authenticate("correct horse battery staple")
        self.assertIsNotNone(token)
        assert token is not None
        self.assertTrue(self.store.session_is_valid(token))
        self.store.revoke_session(token)
        self.assertFalse(self.store.session_is_valid(token))

    def test_login_lockout_is_persisted(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        for _ in range(5):
            self.assertIsNone(self.store.authenticate("wrong password"))
        self.assertIsNone(self.store.authenticate("correct horse battery staple"))

    def test_device_claim_requires_ed25519_proof_and_owner_approval(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        owner_token = self.store.authenticate("correct horse battery staple")
        self.assertIsNotNone(owner_token)

        pairing = self.store.start_pairing()
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        signature = private_key.sign(pairing["challenge"].encode("utf-8"))
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="GLAFIRA Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(signature).decode("ascii"),
        )
        self.assertEqual(claim["status"], "pending")
        self.assertEqual(self.store.list_devices()[0]["status"], "pending")

        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="replay",
                public_key=base64.b64encode(public_key).decode("ascii"),
                signature=base64.b64encode(signature).decode("ascii"),
            )

        self.store.approve_device(claim["device_id"])
        self.assertEqual(self.store.list_devices()[0]["status"], "trusted")
        self.store.revoke_device(claim["device_id"])
        self.assertEqual(self.store.list_devices()[0]["status"], "revoked")

    def test_invalid_device_signature_does_not_consume_pairing_code(self) -> None:
        pairing = self.store.start_pairing()
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        other_key = Ed25519PrivateKey.generate()
        bad_signature = other_key.sign(pairing["challenge"].encode("utf-8"))
        args = {
            "pairing_code": pairing["pairing_code"],
            "device_name": "Untrusted device",
            "public_key": base64.b64encode(public_key).decode("ascii"),
            "signature": base64.b64encode(bad_signature).decode("ascii"),
        }
        with self.assertRaises(IdentityError):
            self.store.claim_pairing(**args)
        valid_signature = private_key.sign(pairing["challenge"].encode("utf-8"))
        args["signature"] = base64.b64encode(valid_signature).decode("ascii")
        result = self.store.claim_pairing(**args)
        self.assertEqual(result["status"], "pending")

    def test_database_migrates_to_identity_schema_v7(self) -> None:
        self.assertEqual(SCHEMA_VERSION, 7)
        with self.database.connection() as connection:
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertTrue(
            {"owner_credentials", "auth_sessions", "trusted_devices", "pairing_codes"}
            <= tables
        )


if __name__ == "__main__":
    unittest.main()
