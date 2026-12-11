from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings


class FakeBackupScheduler:
    def __init__(self, database_path: Path, *, fail: bool = False) -> None:
        self.database_path = database_path
        self.fail = fail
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
        return SimpleNamespace(over_limit=False)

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
