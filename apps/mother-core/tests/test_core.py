from __future__ import annotations

import asyncio
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings, _parse_origins, load_settings
from glafira_core.database import Database, SCHEMA_VERSION


class DatabaseTests(unittest.TestCase):
    def test_initialize_creates_versioned_wal_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            database = Database(path)

            database.initialize()

            self.assertTrue(path.exists())
            self.assertTrue(database.check_ready())
            with database.connection() as connection:
                self.assertEqual(
                    connection.execute("PRAGMA user_version").fetchone()[0],
                    SCHEMA_VERSION,
                )
                self.assertEqual(
                    connection.execute("PRAGMA journal_mode").fetchone()[0].lower(),
                    "wal",
                )
                self.assertEqual(
                    connection.execute("PRAGMA foreign_keys").fetchone()[0],
                    1,
                )

    def test_schema_v17_to_v18_adds_hashed_owner_action_proofs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / "owner-action-proofs.sqlite3")
            database.initialize()
            with database.connection() as connection:
                connection.execute("DROP TABLE owner_memory_versions")
                connection.execute("DROP TABLE owner_memory_entries")
                connection.execute("DROP TABLE owner_action_proofs")
                connection.execute(
                    "UPDATE core_metadata SET value='17' WHERE key='schema_version'"
                )
                connection.execute("PRAGMA user_version = 17")

            database.initialize()

            with database.connection() as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 24)
                columns = {
                    row["name"] for row in connection.execute("PRAGMA table_info(owner_action_proofs)")
                }
                self.assertEqual(
                    columns,
                    {
                        "proof_hash", "owner_session_token_hash", "action",
                        "resource_id", "created_at", "expires_at", "consumed_at",
                    },
                )
                indexes = {
                    row["name"] for row in connection.execute("PRAGMA index_list(owner_action_proofs)")
                }
                self.assertIn("idx_owner_action_proofs_expiry", indexes)
                self.assertIn("idx_owner_action_proofs_scope", indexes)

    def test_schema_v18_migration_adds_change_feed_without_losing_shared_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            database = Database(path)
            database.initialize()
            with database.connection() as connection:
                connection.execute(
                    """INSERT INTO shared_entities(
                           domain, aggregate_id, version, payload_json, created_at, updated_at
                       ) VALUES ('projects', 'project-existing', 2, '{"name":"Existing"}',
                                 '2026-01-01T00:00:00Z', '2026-01-02T00:00:00Z')"""
                )
                connection.execute(
                    """INSERT INTO operation_tombstones(
                           domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                       ) VALUES ('tasks', 'task-deleted', 'operation-delete', 3, 7,
                                 '2026-01-03T00:00:00Z')"""
                )
                connection.execute("DROP TABLE owner_memory_versions")
                connection.execute("DROP TABLE owner_memory_entries")
                connection.execute("DROP TABLE shared_change_log")
                connection.execute("DROP TABLE shared_change_feed_metadata")
                connection.execute("DROP INDEX idx_operation_tombstones_created_at")
                connection.execute(
                    "UPDATE core_metadata SET value='15' WHERE key='schema_version'"
                )
                connection.execute("PRAGMA user_version = 15")

            database.initialize()

            with database.connection() as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 24)
                self.assertIsNotNone(connection.execute(
                    "SELECT 1 FROM shared_entities WHERE aggregate_id='project-existing'"
                ).fetchone())
                self.assertIsNotNone(connection.execute(
                    "SELECT 1 FROM operation_tombstones WHERE aggregate_id='task-deleted'"
                ).fetchone())
                self.assertEqual(connection.execute(
                    "SELECT retained_floor_sequence FROM shared_change_feed_metadata WHERE singleton_id=1"
                ).fetchone()[0], 1)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM shared_change_log"
                ).fetchone()[0], 0)
    def test_schema_v22_to_v23_backfills_absolute_session_expiry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "schema-v22.sqlite3"
            connection = sqlite3.connect(path)
            connection.row_factory = sqlite3.Row
            connection.execute(
                "CREATE TABLE core_metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('schema_version', '22')"
            )
            connection.execute(
                """CREATE TABLE policy_revision_state(
                       singleton_id INTEGER PRIMARY KEY,
                       revision INTEGER NOT NULL,
                       ruleset_revision INTEGER NOT NULL
                   )"""
            )
            connection.execute(
                "INSERT INTO policy_revision_state VALUES (1, 1, 1)"
            )
            connection.execute(
                """CREATE TABLE auth_sessions(
                       session_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL,
                       created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                       revoked_at TEXT, client_id TEXT
                   )"""
            )
            connection.execute(
                """CREATE TABLE device_sessions(
                       session_id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL,
                       device_id TEXT NOT NULL, token_hash TEXT NOT NULL,
                       scopes_json TEXT NOT NULL, created_at TEXT NOT NULL,
                       expires_at TEXT NOT NULL, revoked_at TEXT,
                       replaced_by_session_id TEXT
                   )"""
            )
            created_at = "2026-12-01T12:34:56.123456Z"
            connection.execute(
                "INSERT INTO auth_sessions VALUES (?, ?, ?, ?, NULL, NULL)",
                ("owner-session", "a" * 64, created_at, "2026-12-01T13:00:00Z"),
            )
            connection.execute(
                "INSERT INTO device_sessions VALUES (?, 1, ?, ?, ?, ?, ?, NULL, ?)",
                (
                    "device-session-old", "device_1234567890123456", "c" * 64,
                    '["device:session:self"]', created_at, "2026-12-01T12:50:00Z",
                    "device-session-new",
                ),
            )
            connection.execute(
                "INSERT INTO device_sessions VALUES (?, 1, ?, ?, ?, ?, ?, NULL, NULL)",
                (
                    "device-session-new", "device_1234567890123456", "b" * 64,
                    '["device:session:self"]', "2026-12-03T12:34:56.123456Z",
                    "2026-12-03T12:50:00Z",
                ),
            )
            connection.execute("PRAGMA user_version = 22")
            connection.commit()
            connection.close()

            database = Database(path)
            database.initialize()

            with database.connection() as migrated:
                self.assertEqual(
                    migrated.execute("PRAGMA user_version").fetchone()[0], 24
                )
                self.assertEqual(
                    migrated.execute(
                        "SELECT absolute_expires_at FROM auth_sessions WHERE session_id='owner-session'"
                    ).fetchone()[0],
                    "2026-12-08T12:34:56.123456Z",
                )
                self.assertEqual(
                    migrated.execute(
                        "SELECT absolute_expires_at FROM device_sessions WHERE session_id='device-session-new'"
                    ).fetchone()[0],
                    "2026-12-08T12:34:56.123456Z",
                )

    def test_newer_schema_fails_closed_without_changing_journal_mode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            with closing(sqlite3.connect(path)) as connection:
                connection.execute("PRAGMA user_version = 99")
                connection.execute("PRAGMA journal_mode = DELETE")

            with self.assertRaises(RuntimeError):
                Database(path).initialize()

            with closing(sqlite3.connect(path)) as connection:
                self.assertEqual(
                    connection.execute("PRAGMA journal_mode").fetchone()[0].lower(),
                    "delete",
                )

    def test_negative_schema_version_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            with closing(sqlite3.connect(path)) as connection:
                connection.execute("PRAGMA user_version = -1")

            with self.assertRaisesRegex(RuntimeError, "schema version is invalid"):
                Database(path).initialize()

    def test_readiness_does_not_recreate_missing_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            database = Database(path)
            database.initialize()
            path.unlink()

            self.assertFalse(database.check_ready())
            self.assertFalse(path.exists())

    def test_locked_database_respects_initialization_deadline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            database = Database(path)
            database.initialize()
            with closing(sqlite3.connect(path, timeout=0.1)) as blocker:
                blocker.execute("BEGIN IMMEDIATE")
                with patch(
                    "glafira_core.database.INITIALIZATION_TIMEOUT_SECONDS",
                    0.25,
                ):
                    started = time.monotonic()
                    with self.assertRaises(TimeoutError):
                        database.initialize()
                    elapsed = time.monotonic() - started
                blocker.rollback()

            self.assertLess(elapsed, 0.75)

    def test_concurrent_first_initialization_is_serialized(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / "mother.sqlite3")
            barrier = threading.Barrier(2)

            def initialize() -> None:
                barrier.wait(timeout=5)
                database.initialize()

            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(initialize) for _ in range(2)]
                for future in futures:
                    future.result(timeout=15)

            self.assertTrue(database.check_ready())


class SettingsTests(unittest.TestCase):
    def test_origins_are_canonicalized(self) -> None:
        self.assertEqual(
            _parse_origins("HTTP://TAURI.LOCALHOST:80/"),
            ("http://tauri.localhost",),
        )

    def test_malformed_or_empty_origin_lists_fail_closed(self) -> None:
        for value in (
            "http://tauri.localhost/path",
            "http://tauri.localhost/?query=1",
            "http://tauri.localhost/#fragment",
            "http://tauri.localhost:99999",
            "http://tauri.localhost:",
            ", ,",
            "http://tauri.localhost?",
            "http://tauri.localhost#",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _parse_origins(value)

    def test_explicit_blank_origin_configuration_is_rejected(self) -> None:
        for value in ("", "   ", ","):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _parse_origins(value)

    def test_empty_data_directory_is_rejected(self) -> None:
        with patch.dict(
            os.environ,
            {
                "GLAFIRA_CORE_PROFILE": "local",
                "GLAFIRA_CORE_HOST": "127.0.0.1",
                "GLAFIRA_CORE_PORT": "0",
                "GLAFIRA_DATA_DIR": "",
            },
        ):
            with self.assertRaisesRegex(ValueError, "must not be empty"):
                load_settings()

    def test_load_settings_disables_legacy_bridge_tls_configuration(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            with patch.dict(os.environ, {
                "GLAFIRA_CORE_PROFILE": "local",
                "GLAFIRA_CORE_HOST": "127.0.0.1",
                "GLAFIRA_CORE_PORT": "0",
                "GLAFIRA_DATA_DIR": str(data_dir),
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_BRIDGE_PORT": "8765",
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(data_dir / "certificate.pem"),
                "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(data_dir / "private-key.pem"),
            }, clear=True):
                settings = load_settings()

        self.assertEqual(settings.host, "127.0.0.1")
        self.assertIsNone(settings.bridge_host)
        self.assertEqual(settings.bridge_port, 0)
        self.assertIsNone(settings.tls_cert_file)
        self.assertIsNone(settings.tls_key_file)
        self.assertIn("disabled in the local Core Lite profile", settings.bridge_tls_error)

    def test_default_data_directory_uses_platformdirs(self) -> None:
        from platformdirs import PlatformDirs

        with patch.dict(
            os.environ,
            {
                "GLAFIRA_CORE_PROFILE": "local",
                "GLAFIRA_CORE_HOST": "127.0.0.1",
                "GLAFIRA_CORE_PORT": "0",
            },
        ):
            os.environ.pop("GLAFIRA_DATA_DIR", None)
            settings = load_settings()
        if os.name == "nt":
            expected = PlatformDirs(
                appname="Mother", appauthor="GLAFIRA", roaming=False
            ).user_data_path
        else:
            expected = (
                PlatformDirs(appname="GLAFIRA", appauthor=False, roaming=False).user_data_path
                / "Mother"
            )
        self.assertEqual(settings.data_dir, expected)
        if os.name != "nt":
            self.assertEqual(settings.data_dir.parent.name, "GLAFIRA")

    def test_empty_localappdata_uses_home_fallback(self) -> None:
        with patch.dict(
            os.environ,
            {
                "GLAFIRA_CORE_PROFILE": "local",
                "GLAFIRA_CORE_HOST": "127.0.0.1",
                "GLAFIRA_CORE_PORT": "0",
                "LOCALAPPDATA": "",
            },
        ):
            os.environ.pop("GLAFIRA_DATA_DIR", None)
            settings = load_settings()
        self.assertTrue(settings.data_dir.is_absolute())
        self.assertEqual(settings.data_dir.name, "Mother")

    def test_explicit_settings_ignore_invalid_ambient_port(self) -> None:
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path("C:/GLAFIRA/Mother"),
            allowed_origins=("http://tauri.localhost",),
        )
        with patch.dict(os.environ, {"GLAFIRA_CORE_PORT": "not-an-integer"}):
            app = create_app(settings=settings)
        self.assertIsNotNone(app)


class ApiTests(unittest.TestCase):
    def _client(self, directory: str) -> TestClient:
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(directory),
            allowed_origins=("http://tauri.localhost",),
        )
        return TestClient(
            create_app(settings=settings),
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        )

    def test_liveness_and_readiness(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                live = client.get("/health/live")
                ready = client.get("/health/ready")

            self.assertEqual(live.status_code, 200)
            self.assertEqual(live.json(), {"status": "alive", "profile": "local"})
            self.assertEqual(ready.status_code, 200)
            self.assertEqual(ready.json(), {"status": "ready", "storage": "sqlite"})

    def test_rejects_non_loopback_host_header(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.get("/health/live", headers={"host": "example.com"})
            self.assertEqual(response.status_code, 403)

    def test_rejects_empty_host_port(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.get("/health/live", headers={"host": "127.0.0.1:"})
            self.assertEqual(response.status_code, 403)

    def test_rejects_host_with_empty_query_or_fragment_delimiter(self) -> None:
        for host in ("127.0.0.1?", "127.0.0.1#"):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as directory:
                with self._client(directory) as client:
                    response = client.get("/health/live", headers={"host": host})
                self.assertEqual(response.status_code, 403)

    def test_rejects_multiple_origin_headers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.get(
                    "/health/live",
                    headers=[
                        ("origin", "http://tauri.localhost"),
                        ("origin", "https://attacker.example"),
                    ],
                )
            self.assertEqual(response.status_code, 403)

    def test_rejects_unapproved_origin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.get(
                    "/health/live",
                    headers={"origin": "https://attacker.example"},
                )
            self.assertEqual(response.status_code, 403)

    def test_approved_origin_supports_cors_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.options(
                    "/health/live",
                    headers={
                        "origin": "http://tauri.localhost",
                        "access-control-request-method": "GET",
                    },
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.headers.get("access-control-allow-origin"),
                "http://tauri.localhost",
            )

    def test_preflight_rejects_non_loopback_host_before_cors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.options(
                    "/health/live",
                    headers={
                        "host": "example.com",
                        "origin": "http://tauri.localhost",
                        "access-control-request-method": "GET",
                    },
                )
            self.assertEqual(response.status_code, 403)

    def test_readiness_is_503_before_lifespan_startup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = self._client(directory)
            response = client.get("/health/ready")
            self.assertEqual(response.status_code, 503)
            self.assertFalse((Path(directory) / "mother-core.sqlite3").exists())

    def test_readiness_is_503_and_does_not_recreate_removed_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                database_path = Path(directory) / "mother-core.sqlite3"
                self.assertTrue(database_path.exists())
                database_path.unlink()
                response = client.get("/health/ready")
            self.assertEqual(response.status_code, 503)
            self.assertFalse(database_path.exists())

    def test_rejects_non_loopback_client(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )

            async def request_from_remote_client() -> httpx.Response:
                app = create_app(settings=settings)
                async with app.router.lifespan_context(app):
                    transport = httpx.ASGITransport(
                        app=app,
                        client=("192.0.2.10", 12345),
                    )
                    async with httpx.AsyncClient(
                        transport=transport,
                        base_url="http://127.0.0.1",
                    ) as client:
                        return await client.get("/health/live")

            response = asyncio.run(request_from_remote_client())
            self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
