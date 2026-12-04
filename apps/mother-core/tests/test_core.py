from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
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

    def test_newer_schema_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mother.sqlite3"
            with closing(sqlite3.connect(path)) as connection:
                connection.execute("PRAGMA user_version = 99")

            with self.assertRaises(RuntimeError):
                Database(path).initialize()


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

    def test_rejects_unapproved_origin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self._client(directory) as client:
                response = client.get(
                    "/health/live",
                    headers={"origin": "https://attacker.example"},
                )
            self.assertEqual(response.status_code, 403)

    def test_rejects_non_loopback_client(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            client = TestClient(
                create_app(settings=settings),
                base_url="http://127.0.0.1",
                client=("192.0.2.10", 12345),
            )
            with client:
                response = client.get("/health/live")
            self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
