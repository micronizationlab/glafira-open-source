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
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 21)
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
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 21)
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

    def test_load_settings_migrates_managed_bridge_key_before_tls_validation(self) -> None:
        import tempfile
        from pathlib import Path
        from glafira_core.bridge_certificates import BridgeCertificateStore
        from glafira_core import config

        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            from datetime import datetime, timedelta, timezone
            from cryptography import x509
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.x509.oid import NameOID

            private_key_object = ec.generate_private_key(ec.SECP256R1())
            now = datetime.now(timezone.utc)
            subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Bridge test")])
            certificate_object = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(subject)
                .public_key(private_key_object.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1))
                .not_valid_after(now + timedelta(days=1))
                .add_extension(
                    x509.SubjectAlternativeName([x509.IPAddress(__import__("ipaddress").ip_address("192.0.2.10"))]),
                    critical=False,
                )
                .sign(private_key_object, hashes.SHA256())
            )
            certificate = certificate_object.public_bytes(serialization.Encoding.PEM)
            private_key = private_key_object.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
            store = BridgeCertificateStore(data_dir, _key_protector=lambda _path: None)
            staged = store.stage(certificate, private_key, "192.0.2.10")
            cert_path, key_path = store._generation_paths(staged.generation)
            key_path.write_bytes(private_key)  # Simulate a pre-migration generation.
            protected: list[Path] = []

            def protect(path: Path) -> None:
                protected.append(path)

            def validate(cert_file: Path, key_file: Path, host: str) -> None:
                self.assertEqual(protected, [key_path])
                self.assertEqual(cert_file, cert_path)
                self.assertEqual(key_file, key_path)
                self.assertEqual(host, "192.0.2.10")

            with (
                patch.object(BridgeCertificateStore, "_protect_private_key_with_windows_efs", new=staticmethod(protect)),
                patch.object(config, "_validate_tls_pair", side_effect=validate),
                patch.dict(os.environ, {
                    "GLAFIRA_CORE_PROFILE": "local",
                    "GLAFIRA_CORE_HOST": "127.0.0.1",
                    "GLAFIRA_CORE_PORT": "0",
                    "GLAFIRA_DATA_DIR": str(data_dir),
                    "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                    "GLAFIRA_BRIDGE_PORT": "8765",
                    "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert_path),
                    "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(key_path),
                }),
            ):
                settings = load_settings()

            self.assertEqual(settings.tls_key_file, key_path)
            self.assertEqual(protected, [key_path])

    def test_bridge_storage_oserror_disables_bridge_without_aborting_core(self) -> None:
        import tempfile
        from pathlib import Path
        from glafira_core.bridge_certificates import BridgeCertificateStore

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(
                    BridgeCertificateStore,
                    "protect_generation_key_path",
                    side_effect=OSError("storage unavailable"),
                ),
                patch.dict(os.environ, {
                    "GLAFIRA_CORE_PROFILE": "local",
                    "GLAFIRA_CORE_HOST": "127.0.0.1",
                    "GLAFIRA_CORE_PORT": "0",
                    "GLAFIRA_DATA_DIR": str(Path(directory)),
                    "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                    "GLAFIRA_BRIDGE_PORT": "8765",
                    "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(Path(directory) / "certificate.pem"),
                    "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(Path(directory) / "private-key.pem"),
                }),
            ):
                settings = load_settings()

        self.assertIsNone(settings.bridge_host)
        self.assertIsNone(settings.tls_key_file)
        self.assertIn("Bridge is disabled", settings.bridge_tls_error)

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
