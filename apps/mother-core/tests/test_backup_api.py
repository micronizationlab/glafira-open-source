from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from glafira_core.app import _prepare_database_migration_backup, create_app
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.config import Settings


class FakeBackupScheduler:
    def __init__(self, database_path: Path, *, fail: bool = False, over_limit: bool = False) -> None:
        self.database_path = database_path
        self.fail = fail
        self.over_limit = over_limit
        self.create_calls = 0
        self.restore_calls = 0

    def create_pre_update(self):
        self.create_calls += 1
        if self.fail:
            raise OSError("private filesystem diagnostic must not escape")
        return SimpleNamespace(
            backup_id="a" * 32,
            created_at="2026-12-11T02:00:00Z",
            verified_destinations=("primary",),
        )

    def storage_status(self):
        return SimpleNamespace(over_limit=self.over_limit)

    def stop(self, timeout: float = 5.0):
        return True

    def restore_drill(self, backup_id: str, *, readiness_check):
        self.restore_calls += 1
        self.assert_backup_id = backup_id
        with tempfile.TemporaryDirectory() as directory:
            restored = Path(directory) / "restored.sqlite3"
            shutil.copy2(self.database_path, restored)
            self.readiness_result = readiness_check(restored)
        if self.readiness_result is not True:
            raise RuntimeError("restored Core database did not pass readiness")
        return SimpleNamespace(
            report_id="b" * 32,
            schema_version=15,
            archive_size_bytes=4096,
            restored_size_bytes=8192,
            restore_duration_ms=125,
            rpo_seconds=30,
            rto_seconds=0,
        )


class FakeMigrationKeyStore:
    def __init__(self, data_dir: Path, *, configured: bool = True) -> None:
        self.security_dir = data_dir / "security"
        self.configured = configured
        self.create_calls = 0

    def status(self):
        return {"configured": self.configured, "rotation_pending": False}

    def load_current_key(self):
        return "protected-test-key" if self.configured else None

    def create(self):
        self.create_calls += 1
        raise AssertionError("migration guard must never create recovery material")


class FakeMigrationScheduler:
    instances = []

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.__class__.instances.append(self)

    def create_pre_update(self):
        connection = sqlite3.connect(self.kwargs["database_path"])
        try:
            self.source_version = connection.execute("PRAGMA user_version").fetchone()[0]
        finally:
            connection.close()
        self.key = self.kwargs["key_provider"]()
        return SimpleNamespace(
            backup_id="c" * 32,
            verified_destinations=("primary",),
        )

    def restore_drill(self, backup_id: str):
        return SimpleNamespace(backup_id=backup_id, schema_version=self.source_version)

    def storage_status(self):
        return SimpleNamespace(over_limit=False)


class BackupMigrationGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name)
        self.database = Database(self.data_dir / "mother-core.sqlite3")
        with sqlite3.connect(self.database.path) as connection:
            connection.execute("CREATE TABLE core_metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '14')")
            connection.execute("PRAGMA user_version = 14")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_windows_schema_migration_requires_verified_pre_migration_backup(self) -> None:
        FakeMigrationScheduler.instances.clear()
        store = FakeMigrationKeyStore(self.data_dir)
        backup_id = _prepare_database_migration_backup(
            self.data_dir,
            self.database,
            platform_name="win32",
            key_store_factory=lambda _path: store,
            scheduler_factory=FakeMigrationScheduler,
        )
        self.assertEqual(backup_id, "c" * 32)
        scheduler = FakeMigrationScheduler.instances[0]
        self.assertEqual(scheduler.source_version, 14)
        self.assertEqual(scheduler.key, "protected-test-key")
        self.assertEqual(store.create_calls, 0)
        with sqlite3.connect(self.database.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 14)

    def test_missing_recovery_key_blocks_migration_without_creating_one(self) -> None:
        store = FakeMigrationKeyStore(self.data_dir, configured=False)
        with self.assertRaisesRegex(RuntimeError, "migration is blocked"):
            _prepare_database_migration_backup(
                self.data_dir,
                self.database,
                platform_name="win32",
                key_store_factory=lambda _path: store,
                scheduler_factory=FakeMigrationScheduler,
            )
        self.assertEqual(store.create_calls, 0)
        with sqlite3.connect(self.database.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 14)

    def test_failed_pre_migration_snapshot_blocks_schema_mutation(self) -> None:
        store = FakeMigrationKeyStore(self.data_dir)

        class FailingScheduler(FakeMigrationScheduler):
            def create_pre_update(self):
                raise OSError("private path must not escape")

        with self.assertRaisesRegex(RuntimeError, "migration is blocked"):
            _prepare_database_migration_backup(
                self.data_dir,
                self.database,
                platform_name="win32",
                key_store_factory=lambda _path: store,
                scheduler_factory=FailingScheduler,
            )
        with sqlite3.connect(self.database.path) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 14)

    def test_empty_uninitialized_database_does_not_require_recovery_key(self) -> None:
        empty_path = self.data_dir / "empty.sqlite3"
        with sqlite3.connect(empty_path) as connection:
            connection.execute("PRAGMA user_version = 0")
        empty_database = Database(empty_path)
        store_factory = Mock(side_effect=AssertionError("empty database has no data to protect"))
        result = _prepare_database_migration_backup(
            self.data_dir,
            empty_database,
            platform_name="win32",
            key_store_factory=store_factory,
        )
        self.assertIsNone(result)
        store_factory.assert_not_called()

    def test_non_windows_development_skips_windows_dpapi_migration_gate(self) -> None:
        store_factory = Mock(side_effect=AssertionError("DPAPI must not be called"))
        result = _prepare_database_migration_backup(
            self.data_dir,
            self.database,
            platform_name="linux",
            key_store_factory=store_factory,
        )
        self.assertIsNone(result)
        store_factory.assert_not_called()

    def test_current_schema_does_not_create_unnecessary_pre_migration_backup(self) -> None:
        with sqlite3.connect(self.database.path) as connection:
            connection.execute(
                "UPDATE core_metadata SET value = ? WHERE key = 'schema_version'",
                (str(SCHEMA_VERSION),),
            )
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        store_factory = unittest.mock.Mock(side_effect=AssertionError("no migration means no backup"))
        result = _prepare_database_migration_backup(
            self.data_dir,
            self.database,
            platform_name="win32",
            key_store_factory=store_factory,
        )
        self.assertIsNone(result)
        store_factory.assert_not_called()


class BackupApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name)
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=self.data_dir,
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def client(self):
        return TestClient(self.app, base_url="http://127.0.0.1")

    def test_pre_update_gate_requires_owner_session(self) -> None:
        with self.client() as client:
            response = client.post("/internal/backup/prepare-update")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Authentication required")

    def test_pre_update_gate_fails_closed_when_scheduler_or_key_is_unavailable(self) -> None:
        with patch(
            "glafira_core.backup_api._require_owner_async",
            new=AsyncMock(return_value="owner-session"),
        ):
            with self.client() as client:
                self.app.state.backup_scheduler = None
                self.app.state.backup_readiness = {
                    "status": "recovery_key_not_configured",
                    "key_configured": False,
                    "scheduler_running": False,
                }
                response = client.post(
                    "/internal/backup/prepare-update",
                    headers={"Authorization": "Bearer owner-session"},
                )
        self.assertEqual(response.status_code, 503)
        self.assertIn("update is blocked", response.json()["detail"])

    def test_pre_update_gate_creates_and_restore_verifies_before_returning_ready(self) -> None:
        scheduler = FakeBackupScheduler(self.app.state.database.path)
        with patch(
            "glafira_core.backup_api._require_owner_async",
            new=AsyncMock(return_value="owner-session"),
        ):
            with self.client() as client:
                self.app.state.backup_scheduler = scheduler
                self.app.state.backup_readiness = {
                    "status": "ready",
                    "key_configured": True,
                    "scheduler_running": True,
                }
                response = client.post(
                    "/internal/backup/prepare-update",
                    headers={"Authorization": "Bearer owner-session"},
                )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ready")
        self.assertTrue(body["verified"])
        self.assertTrue(body["restore_verified"])
        self.assertEqual(body["backup_id"], "a" * 32)
        self.assertEqual(body["restore_report_id"], "b" * 32)
        self.assertEqual(scheduler.create_calls, 1)
        self.assertEqual(scheduler.restore_calls, 1)
        self.assertTrue(scheduler.readiness_result)
        self.assertNotIn(str(self.data_dir), response.text)
        self.assertNotIn("owner-session", response.text)

    def test_pre_update_gate_blocks_when_storage_governor_reports_over_limit(self) -> None:
        scheduler = FakeBackupScheduler(self.app.state.database.path, over_limit=True)
        with patch(
            "glafira_core.backup_api._require_owner_async",
            new=AsyncMock(return_value="owner-session"),
        ):
            with self.client() as client:
                self.app.state.backup_scheduler = scheduler
                self.app.state.backup_readiness = {
                    "status": "ready",
                    "key_configured": True,
                    "scheduler_running": True,
                }
                response = client.post(
                    "/internal/backup/prepare-update",
                    headers={"Authorization": "Bearer owner-session"},
                )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(scheduler.create_calls, 1)
        self.assertEqual(scheduler.restore_calls, 0)
        self.assertIn("update is blocked", response.json()["detail"])

    def test_pre_update_gate_hides_snapshot_failure_and_blocks_update(self) -> None:
        scheduler = FakeBackupScheduler(self.app.state.database.path, fail=True)
        with patch(
            "glafira_core.backup_api._require_owner_async",
            new=AsyncMock(return_value="owner-session"),
        ):
            with self.client() as client:
                self.app.state.backup_scheduler = scheduler
                self.app.state.backup_readiness = {
                    "status": "ready",
                    "key_configured": True,
                    "scheduler_running": True,
                }
                response = client.post(
                    "/internal/backup/prepare-update",
                    headers={"Authorization": "Bearer owner-session"},
                )
                last_event = self.app.state.backup_last_event
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private filesystem diagnostic", response.text)
        self.assertEqual(
            last_event,
            {
                "event_type": "pre_update_recovery_blocked",
                "code": "verified_recovery_point_unavailable",
            },
        )


if __name__ == "__main__":
    unittest.main()
