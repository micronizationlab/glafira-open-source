from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.identity import IdentityStore


class OwnerAuthenticationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )

    def tearDown(self) -> None:
        self.directory.cleanup()

    def client(self, setup_token: str = "") -> TestClient:
        with patch.dict("os.environ", {"GLAFIRA_OWNER_SETUP_TOKEN": setup_token}):
            app = create_app(settings=self.settings)
        return TestClient(
            app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        )

    def test_setup_fails_closed_without_supervisor_token(self) -> None:
        with self.client() as client:
            response = client.post(
                "/auth/setup",
                json={"password": "a sufficiently long owner password"},
                headers={"X-GLAFIRA-Setup-Token": "x" * 48},
            )
        self.assertEqual(response.status_code, 503)

    def test_setup_requires_exact_bootstrap_token_and_is_one_time(self) -> None:
        secret = "a" * 48
        with self.client(secret) as client:
            password = "a sufficiently long owner password"
            denied = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": "b" * 48},
            )
            self.assertEqual(denied.status_code, 403)
            extra = client.post(
                "/auth/setup",
                json={"password": password, "unexpected": "field"},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(extra.status_code, 422)
            initialized = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(initialized.status_code, 201)
            repeated = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(repeated.status_code, 409)

    def test_owner_session_login_validation_and_revocation(self) -> None:
        secret = "c" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            self.assertEqual(client.get("/auth/session").status_code, 401)
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            payload = login.json()
            self.assertEqual(payload["token_type"], "Bearer")
            self.assertEqual(payload["expires_in"], 43200)
            token = payload["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            self.assertEqual(client.get("/auth/session", headers=headers).status_code, 200)
            self.assertEqual(client.post("/auth/logout", headers=headers).status_code, 204)
            self.assertEqual(client.get("/auth/session", headers=headers).status_code, 401)

    def test_password_and_bearer_tokens_are_never_stored_in_plaintext(self) -> None:
        secret = "e" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            token = login.json()["access_token"]
            with client.app.state.database.connection() as connection:
                owner = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()
                session = connection.execute(
                    "SELECT token_hash FROM auth_sessions"
                ).fetchone()
            self.assertTrue(owner["password_hash"].startswith("$argon2id$"))
            self.assertNotEqual(owner["password_hash"], password)
            self.assertNotEqual(session["token_hash"], token)
            self.assertEqual(len(session["token_hash"]), 64)

    def test_persisted_login_cooldown_blocks_correct_password_until_expiry(self) -> None:
        database = Database(Path(self.directory.name) / "cooldown.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        from datetime import datetime, timedelta, timezone
        start = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)
        with patch("glafira_core.identity._now", return_value=start):
            for _ in range(5):
                self.assertIsNone(store.authenticate("incorrect password"))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=4)):
            self.assertIsNone(store.authenticate(password))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=6)):
            self.assertIsNotNone(store.authenticate(password))

    def test_invalid_login_never_returns_session(self) -> None:
        secret = "d" * 48
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": "a sufficiently long owner password"},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            response = client.post("/auth/login", json={"password": "incorrect password"})
            self.assertEqual(response.status_code, 401)
            self.assertNotIn("access_token", response.json())

    def test_identity_schema_migrates_from_v9_without_losing_operation_journal(self) -> None:
        database = Database(Path(self.directory.name) / "mother-core.sqlite3")
        database.initialize()
        self.assertEqual(SCHEMA_VERSION, 10)
        with database.connection() as connection:
            connection.execute("DROP TRIGGER identity_events_no_update")
            connection.execute("DROP TRIGGER identity_events_no_delete")
            for table in (
                "identity_events",
                "pairing_codes",
                "trusted_devices",
                "auth_sessions",
                "owner_credentials",
            ):
                connection.execute(f"DROP TABLE {table}")
            connection.execute(
                "UPDATE core_metadata SET value='9' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 9")
        database.initialize()
        self.assertTrue(database.check_ready())
        with database.connection() as connection:
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 10)
            self.assertIn("operation_log", tables)
            self.assertIn("operation_tombstones", tables)
            self.assertIn("owner_credentials", tables)
            self.assertIn("auth_sessions", tables)
            self.assertIn("trusted_devices", tables)
            self.assertIn("pairing_codes", tables)
            self.assertIn("identity_events", tables)


if __name__ == "__main__":
    unittest.main()
