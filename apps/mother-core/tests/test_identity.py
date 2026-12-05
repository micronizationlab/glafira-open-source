from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from fastapi.testclient import TestClient

from glafira_core.app import RequestProtectionMiddleware, create_app
from glafira_core.config import Settings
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

    def test_database_storage_permissions_are_owner_only_on_posix(self) -> None:
        if os.name == "nt":
            self.skipTest("Windows ACLs are enforced with icacls")
        self.assertEqual(self.database.path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.database.path.stat().st_mode & 0o777, 0o600)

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

    def test_login_lockout_rearms_after_each_cooldown(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        start = datetime(2026, 12, 5, tzinfo=timezone.utc)
        with patch("glafira_core.identity._now", return_value=start):
            for _ in range(5):
                self.assertIsNone(self.store.authenticate("wrong password"))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=6)):
            for _ in range(4):
                self.assertIsNone(self.store.authenticate("wrong password"))
            self.assertIsNotNone(self.store.authenticate("correct horse battery staple"))
        # A second burst must trigger another cooldown rather than exhausting
        # the counter after its first lockout.
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=7)):
            for _ in range(5):
                self.assertIsNone(self.store.authenticate("wrong password"))
            self.assertIsNone(self.store.authenticate("correct horse battery staple"))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=13)):
            self.assertIsNotNone(self.store.authenticate("correct horse battery staple"))

    def test_authenticate_prunes_expired_sessions_and_pairing_records(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        past = "2020-01-01T00:00:00.000Z"
        with self.database.connection() as connection:
            connection.execute(
                "INSERT INTO auth_sessions(session_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?)",
                ("expired-session", "a" * 64, past, past),
            )
            connection.execute(
                "INSERT INTO auth_sessions(session_id, token_hash, created_at, expires_at, revoked_at) VALUES (?, ?, ?, ?, ?)",
                ("revoked-session", "b" * 64, past, "2099-01-01T00:00:00.000Z", past),
            )
            connection.execute(
                "INSERT INTO pairing_codes(code_hash, challenge, created_at, expires_at, consumed_at) VALUES (?, ?, ?, ?, ?)",
                ("c" * 64, "challenge", past, "2099-01-01T00:00:00.000Z", past),
            )
        self.assertIsNotNone(self.store.authenticate("correct horse battery staple"))
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM auth_sessions WHERE session_id IN ('expired-session','revoked-session')").fetchone()[0], 0)
        self.store.start_pairing()
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM pairing_codes WHERE code_hash=?", ("c" * 64,)).fetchone()[0], 0)

    def test_session_remaining_seconds_reports_actual_expiry(self) -> None:
        self.store.setup_owner("correct horse battery staple")
        token = self.store.authenticate("correct horse battery staple")
        assert token is not None
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE auth_sessions SET expires_at=? WHERE token_hash=?",
                ("2026-12-05T00:05:00.000Z", hashlib.sha256(token.encode()).hexdigest()),
            )
        with patch("glafira_core.identity._now", return_value=datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc)):
            self.assertEqual(self.store.session_remaining_seconds(token), 300)

    def test_unknown_device_has_no_trust_event_history(self) -> None:
        with self.assertRaises(IdentityError):
            self.store.device_events("A" * 20)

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

        # If the response was lost after commit, the same signed claim returns
        # the original device instead of reporting a false failure.
        replay = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="GLAFIRA Android retry",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(signature).decode("ascii"),
        )
        self.assertEqual(replay["device_id"], claim["device_id"])
        self.assertEqual(replay["key_fingerprint"], claim["key_fingerprint"])

        other_key = Ed25519PrivateKey.generate()
        other_public = other_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        other_signature = other_key.sign(pairing["challenge"].encode("utf-8"))
        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="Different device",
                public_key=base64.b64encode(other_public).decode("ascii"),
                signature=base64.b64encode(other_signature).decode("ascii"),
            )

        self.store.approve_device(claim["device_id"])
        self.assertEqual(self.store.list_devices()[0]["status"], "trusted")
        self.store.revoke_device(claim["device_id"])
        self.assertEqual(self.store.list_devices()[0]["status"], "revoked")
        self.assertEqual(
            [event["event_type"] for event in self.store.device_events(claim["device_id"])],
            ["device_claimed", "device_approved", "device_revoked"],
        )
        with self.assertRaises(sqlite3.IntegrityError):
            with self.database.connection() as connection:
                connection.execute("UPDATE identity_events SET actor='device' WHERE device_id=?", (claim["device_id"],))
        with self.assertRaises(Exception):
            with self.database.connection() as connection:
                connection.execute("DELETE FROM identity_events WHERE device_id=?", (claim["device_id"],))

    def test_concurrent_pairing_claims_only_register_one_device(self) -> None:
        pairing = self.store.start_pairing()
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        public_key_encoded = base64.b64encode(public_key).decode("ascii")
        signature_encoded = base64.b64encode(
            private_key.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")
        barrier = Barrier(2)
        database_path = self.database.path

        def claim_once(device_name: str) -> str:
            independent_store = IdentityStore(Database(database_path))
            barrier.wait(timeout=5)
            result = independent_store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name=device_name,
                public_key=public_key_encoded,
                signature=signature_encoded,
            )
            return result["device_id"]

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(claim_once, ("Android A", "Android B")))

        # Both callers observe the same committed result; only one device exists.
        self.assertEqual(outcomes[0], outcomes[1])
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM trusted_devices").fetchone()[0],
                1,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM identity_events WHERE event_type='device_claimed'"
                ).fetchone()[0],
                1,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM pairing_codes WHERE consumed_at IS NOT NULL"
                ).fetchone()[0],
                1,
            )

    def test_pairing_code_expiry_is_rechecked_at_consumption(self) -> None:
        pairing = self.store.start_pairing()
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        signature = private_key.sign(pairing["challenge"].encode("utf-8"))
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE pairing_codes SET expires_at=? WHERE code_hash=?",
                ("2026-12-05T00:00:01.000Z", hashlib.sha256(
                    pairing["pairing_code"].encode("utf-8")
                ).hexdigest()),
            )
        with patch(
            "glafira_core.identity._stamp",
            side_effect=[
                "2026-12-05T00:00:00.000Z",
                "2026-12-05T00:00:02.000Z",
                "2026-12-05T00:00:02.000Z",
            ],
        ):
            with self.assertRaises(IdentityError):
                self.store.claim_pairing(
                    pairing_code=pairing["pairing_code"],
                    device_name="Late device",
                    public_key=base64.b64encode(public_key).decode("ascii"),
                    signature=base64.b64encode(signature).decode("ascii"),
                )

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


    def test_malformed_unicode_and_token_values_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            self.store.setup_owner("valid prefix but invalid surrogate \ud800")
        self.assertFalse(self.store.session_is_valid("x" * 42 + "\ud800"))
        with self.assertRaises(IdentityError):
            self.store.claim_pairing(
                pairing_code="x" * 42 + "\ud800",
                device_name="Invalid",
                public_key="not-a-key",
                signature="not-a-signature",
            )

    def test_v6_database_migrates_to_identity_schema_v8(self) -> None:
        self.assertEqual(SCHEMA_VERSION, 8)
        with self.database.connection() as connection:
            for table in ("identity_events", "pairing_codes", "trusted_devices", "auth_sessions", "owner_credentials"):
                connection.execute(f"DROP TABLE {table}")
            connection.execute(
                "UPDATE core_metadata SET value='6' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 6")
        self.database.initialize()
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 8)
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertTrue(
            {"owner_credentials", "auth_sessions", "trusted_devices", "pairing_codes", "identity_events"}
            <= tables
        )
        with self.database.connection() as connection:
            pairing_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(pairing_codes)")
            }
        self.assertIn("claimed_device_id", pairing_columns)

    def test_v7_database_migrates_pairing_claim_result_column(self) -> None:
        # Emulate a database produced by the first v7 candidate before the
        # idempotent-claim column existed.
        with self.database.connection() as connection:
            connection.execute("ALTER TABLE pairing_codes DROP COLUMN claimed_device_id")
            connection.execute(
                "UPDATE core_metadata SET value='7' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 7")
        self.database.initialize()
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 8)
            pairing_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(pairing_codes)")
            }
        self.assertIn("claimed_device_id", pairing_columns)



class IdentityApiTests(unittest.TestCase):
    def test_owner_setup_is_disabled_without_supervisor_secret(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local", host="127.0.0.1", port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            with patch.dict("os.environ", {"GLAFIRA_OWNER_SETUP_TOKEN": ""}):
                app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                response = client.post(
                    "/auth/setup",
                    json={"password": "a sufficiently long owner password"},
                    headers={"X-GLAFIRA-Setup-Token": "s" * 48},
                )
            self.assertEqual(response.status_code, 503)

    def test_setup_requires_bootstrap_secret_and_sessions_are_revocable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local", host="127.0.0.1", port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            setup_token = "+/=" * 16
            with patch.dict("os.environ", {"GLAFIRA_OWNER_SETUP_TOKEN": setup_token}):
                app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                password = "a sufficiently long owner password"
                denied = client.post("/auth/setup", json={"password": password})
                self.assertEqual(denied.status_code, 403)
                extra = client.post(
                    "/auth/setup",
                    json={"password": password, "unexpected": "field"},
                    headers={"X-GLAFIRA-Setup-Token": setup_token},
                )
                self.assertEqual(extra.status_code, 422)

                initialized = client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": setup_token},
                )
                self.assertEqual(initialized.status_code, 201)

                login = client.post("/auth/login", json={"password": password})
                self.assertEqual(login.status_code, 200)
                token = login.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}
                self.assertEqual(client.get("/auth/session", headers=headers).status_code, 200)
                self.assertEqual(client.get("/auth/session", headers={"Authorization": f"bEaReR {token}"}).status_code, 200)
                self.assertEqual(client.post("/auth/logout", headers=headers).status_code, 204)
                self.assertEqual(client.get("/auth/session", headers=headers).status_code, 401)


    def test_request_body_limit_rejects_declared_and_chunked_oversize_bodies(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local", host="127.0.0.1", port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                declared = client.post(
                    "/auth/login", content=b"x" * (16 * 1024 + 1),
                    headers={
                        "Content-Type": "application/json",
                        "Origin": "http://tauri.localhost",
                    },
                )
                self.assertEqual(declared.status_code, 413)
                self.assertEqual(
                    declared.headers.get("Access-Control-Allow-Origin"),
                    "http://tauri.localhost",
                )

            messages = [
                {"type": "http.request", "body": b"x" * (16 * 1024), "more_body": True},
                {"type": "http.request", "body": b"y", "more_body": False},
            ]
            sent = []

            async def receive():
                return messages.pop(0)

            async def downstream(scope, receive, send):
                # A route that never reads its request body must still be protected.
                await send({"type": "http.response.start", "status": 200, "headers": []})
                await send({"type": "http.response.body", "body": b""})

            async def send(message):
                sent.append(message)

            scope = {
                "type": "http", "method": "POST", "path": "/health/live",
                "headers": [],
            }
            asyncio.run(RequestProtectionMiddleware(downstream)(scope, receive, send))
            response_start = next(message for message in sent if message["type"] == "http.response.start")
            self.assertEqual(response_start["status"], 413)

    def test_login_rate_limit_applies_before_password_verification(self) -> None:
        middleware = RequestProtectionMiddleware(
            lambda scope, receive, send: None,
            login_attempt_limit=2,
        )

        async def request_once():
            messages = [{"type": "http.request", "body": b"", "more_body": False}]
            sent = []

            async def receive():
                return messages.pop(0)

            async def downstream(scope, receive, send):
                await send({"type": "http.response.start", "status": 200, "headers": []})
                await send({"type": "http.response.body", "body": b""})

            middleware.app = downstream

            async def send(message):
                sent.append(message)

            await middleware(
                {"type": "http", "method": "POST", "path": "/auth/login", "headers": []},
                receive,
                send,
            )
            start = next(message for message in sent if message["type"] == "http.response.start")
            return start["status"], dict(start["headers"])

        first = asyncio.run(request_once())
        second = asyncio.run(request_once())
        limited = asyncio.run(request_once())
        self.assertEqual(first[0], 200)
        self.assertEqual(second[0], 200)
        self.assertEqual(limited[0], 429)
        self.assertIn((b"retry-after", b"60"), limited[1].items())

    def test_pairing_claim_rate_limit_is_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local", host="127.0.0.1", port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                for _ in range(10):
                    response = client.post(
                        "/devices/pairing/claim", json={},
                        headers={"Origin": "http://tauri.localhost"},
                    )
                    self.assertEqual(response.status_code, 422)
                limited = client.post(
                    "/devices/pairing/claim", json={},
                    headers={"Origin": "http://tauri.localhost"},
                )
                self.assertEqual(limited.status_code, 429)
                self.assertGreaterEqual(int(limited.headers["Retry-After"]), 1)
                self.assertEqual(
                    limited.headers.get("Access-Control-Allow-Origin"),
                    "http://tauri.localhost",
                )
                self.assertIn(
                    "retry-after",
                    limited.headers.get("Access-Control-Expose-Headers", "").lower(),
                )

    def test_device_pairing_endpoints_require_owner_approval(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local", host="127.0.0.1", port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            with patch.dict("os.environ", {"GLAFIRA_OWNER_SETUP_TOKEN": "s" * 48}):
                app = create_app(settings=settings)
            with TestClient(
                app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
            ) as client:
                self.assertEqual(client.post("/devices/pairing/start").status_code, 401)
                client.post(
                    "/auth/setup", json={"password": "a sufficiently long owner password"},
                    headers={"X-GLAFIRA-Setup-Token": "s" * 48},
                )
                login = client.post(
                    "/auth/login", json={"password": "a sufficiently long owner password"}
                )
                headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
                pairing = client.post("/devices/pairing/start", headers=headers).json()
                key = Ed25519PrivateKey.generate()
                raw_key = key.public_key().public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                )
                signature = key.sign(pairing["challenge"].encode("utf-8"))
                claim = client.post(
                    "/devices/pairing/claim",
                    json={
                        "pairing_code": pairing["pairing_code"],
                        "device_name": "Android",
                        "public_key": base64.b64encode(raw_key).decode("ascii"),
                        "signature": base64.b64encode(signature).decode("ascii"),
                    },
                )
                self.assertEqual(claim.status_code, 202)
                device_id = claim.json()["device_id"]
                # A second valid claim with the same key is a conflict, not an
                # authentication failure.
                second_pairing = client.post("/devices/pairing/start", headers=headers).json()
                duplicate = client.post(
                    "/devices/pairing/claim",
                    json={
                        "pairing_code": second_pairing["pairing_code"],
                        "device_name": "Android duplicate",
                        "public_key": base64.b64encode(raw_key).decode("ascii"),
                        "signature": base64.b64encode(
                            key.sign(second_pairing["challenge"].encode("utf-8"))
                        ).decode("ascii"),
                    },
                )
                self.assertEqual(duplicate.status_code, 409)
                self.assertEqual(client.get("/devices", headers=headers).json()["devices"][0]["status"], "pending")
                approved = client.post(f"/devices/{device_id}/approve", headers=headers)
                self.assertEqual(approved.status_code, 204)
                self.assertEqual(client.post(f"/devices/{device_id}/approve", headers=headers).status_code, 204)
                self.assertEqual(client.post(f"/devices/{device_id}/revoke", headers=headers).status_code, 204)
                self.assertEqual(client.post(f"/devices/{device_id}/revoke", headers=headers).status_code, 204)
                audit = client.get(f"/devices/{device_id}/events", headers=headers)
                self.assertEqual(audit.status_code, 200)
                self.assertEqual(
                    [event["event_type"] for event in audit.json()["events"]],
                    ["device_claimed", "device_approved", "device_revoked"],
                )


if __name__ == "__main__":
    unittest.main()
