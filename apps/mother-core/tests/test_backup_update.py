from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.backup_scheduler import BackupScheduler
from glafira_core.backup_update import (
    BackupUpdateError,
    find_verified_backup,
    load_recovery_metrics,
    persist_recovery_metrics,
    run_restore_drill,
    verify_restored_database,
)
from glafira_core.config import Settings
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.encrypted_backup import create_encrypted_backup, generate_recovery_key
from glafira_core.identity import IdentityStore


class _KeyStore:
    def __init__(self, key: str) -> None:
        self.key = key

    def load_current_key(self) -> str:
        return self.key


class BackupUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.data_dir = self.root / "core-data"
        self.data_dir.mkdir()
        self.database = Database(self.data_dir / "mother-core.sqlite3")
        self.database.initialize()
        self.key = generate_recovery_key()
        self.scheduler = BackupScheduler(
            database_path=self.database.path,
            data_dir=self.data_dir,
            key_provider=lambda: self.key,
            source_instance_id="test-instance",
            application_version="0.1.0",
            minimum_free_space_bytes=0,
            poll_seconds=3600,
        )

    def tearDown(self) -> None:
        self.scheduler.stop()
        self.temporary.cleanup()

    def test_restore_drill_verifies_current_core_and_preserves_live_database(self) -> None:
        before = self.database.path.read_bytes()
        outcome = self.scheduler.create_pre_update()
        manifest, archive = find_verified_backup(self.scheduler, outcome.backup_id)

        result = run_restore_drill(
            archive_path=archive,
            backup_id=outcome.backup_id,
            kind=str(manifest["kind"]),
            created_at=str(manifest["created_at"]),
            recovery_key=self.key,
            data_dir=self.data_dir,
        )

        self.assertTrue(result.verified)
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.schema_version, SCHEMA_VERSION)
        self.assertEqual(result.integrity_check, "ok")
        self.assertEqual(result.foreign_key_violations, 0)
        self.assertGreater(result.required_table_count, 0)
        self.assertGreaterEqual(result.rpo_seconds, 0)
        self.assertGreaterEqual(result.rto_seconds, 0)
        self.assertGreater(result.archive_size_bytes, 0)
        self.assertEqual(self.database.path.read_bytes(), before)
        self.assertFalse(list(self.data_dir.glob("glafira-restore-drill-*")))

    def test_wrong_key_and_tampered_archive_fail_closed(self) -> None:
        outcome = self.scheduler.create_pre_update()
        _, archive = find_verified_backup(self.scheduler, outcome.backup_id)
        created_at = self.scheduler._verify_manifest(
            archive.with_name(outcome.backup_id + ".manifest.json"), self.key
        )["created_at"]

        with self.assertRaises(BackupUpdateError):
            run_restore_drill(
                archive_path=archive,
                backup_id=outcome.backup_id,
                kind="pre_update",
                created_at=created_at,
                recovery_key=generate_recovery_key(),
                data_dir=self.data_dir,
            )

        original = archive.read_bytes()
        changed = bytearray(original)
        changed[-1] ^= 1
        archive.write_bytes(changed)
        with self.assertRaises(BackupUpdateError):
            run_restore_drill(
                archive_path=archive,
                backup_id=outcome.backup_id,
                kind="pre_update",
                created_at=created_at,
                recovery_key=self.key,
                data_dir=self.data_dir,
            )
        self.assertEqual(archive.read_bytes(), bytes(changed))

    def test_schema_mismatch_blocks_restore_drill(self) -> None:
        source = self.root / "wrong-schema.sqlite3"
        shutil.copy2(self.database.path, source)
        connection = sqlite3.connect(source)
        try:
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION - 1}")
        finally:
            connection.close()
        archive = self.root / "wrong-schema.glafira"
        snapshot = create_encrypted_backup(source, archive, self.key)
        with self.assertRaisesRegex(BackupUpdateError, "schema_version_mismatch"):
            verify_restored_database(
                self._restore_for_verification(archive, "wrong-schema-restore.sqlite3")
            )
        self.assertEqual(snapshot.schema_version, SCHEMA_VERSION - 1)

    def _restore_for_verification(self, archive: Path, name: str) -> Path:
        from glafira_core.encrypted_backup import restore_encrypted_backup

        destination = self.root / name
        restore_encrypted_backup(archive, destination, self.key)
        return destination

    def test_recovery_metrics_are_bounded_and_contain_no_paths_or_keys(self) -> None:
        outcome = self.scheduler.create_pre_update()
        manifest, archive = find_verified_backup(self.scheduler, outcome.backup_id)
        result = run_restore_drill(
            archive_path=archive,
            backup_id=outcome.backup_id,
            kind="pre_update",
            created_at=str(manifest["created_at"]),
            recovery_key=self.key,
            data_dir=self.data_dir,
        )
        persist_recovery_metrics(self.data_dir, result)
        records = load_recovery_metrics(self.data_dir)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["backup_id"], outcome.backup_id)
        raw = (self.data_dir / "security" / "recovery-metrics.json").read_text("utf-8")
        self.assertNotIn(self.key, raw)
        self.assertNotIn(str(self.root), raw)
        self.assertNotIn("archive_path", raw)
        self.assertEqual(len(load_recovery_metrics(self.data_dir)), 1)

    def test_metrics_reject_unknown_or_unbounded_record_fields(self) -> None:
        security = self.data_dir / "security"
        security.mkdir()
        path = security / "recovery-metrics.json"
        path.write_text(
            json.dumps({"schema_version": 1, "records": [{"secret": str(self.root)}]}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(BackupUpdateError, "metrics_invalid"):
            load_recovery_metrics(self.data_dir)

    def test_metrics_reject_symlinked_store(self) -> None:
        security = self.data_dir / "security"
        security.mkdir()
        outside = self.root / "outside.json"
        outside.write_text('{"schema_version":1,"records":[]}', encoding="utf-8")
        target = security / "recovery-metrics.json"
        try:
            target.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is unavailable")
        with self.assertRaisesRegex(BackupUpdateError, "untrusted"):
            load_recovery_metrics(self.data_dir)

    def test_owner_api_requires_owner_session_and_verified_pre_update_drill(self) -> None:
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=self.data_dir,
            allowed_origins=("http://tauri.localhost",),
        )
        app = create_app(settings=settings)
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            identity = IdentityStore(app.state.database)
            identity.setup_owner("a sufficiently long owner password")
            owner_token = identity.authenticate("a sufficiently long owner password")
            app.state.backup_scheduler = self.scheduler
            app.state.backup_key_store = _KeyStore(self.key)
            app.state.backup_readiness = {
                "status": "ready",
                "key_configured": True,
                "scheduler_running": True,
            }

            denied = client.post("/owner/v1/backup/pre-update")
            self.assertEqual(denied.status_code, 401)

            response = client.post(
                "/owner/v1/backup/pre-update",
                headers={"Authorization": f"Bearer {owner_token}"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["update_allowed"])
            self.assertTrue(response.json()["verified"])
            self.assertEqual(response.headers["cache-control"], "no-store")

            status = client.get(
                "/owner/v1/backup/status",
                headers={"Authorization": f"Bearer {owner_token}"},
            )
            self.assertEqual(status.status_code, 200, status.text)
            self.assertEqual(status.json()["metrics_status"], "available")
            self.assertFalse(status.json()["update_allowed"])
            self.assertEqual(status.json()["recovery_record_count"], 1)

            with TestClient(
                app, base_url="http://192.0.2.10", client=("192.0.2.10", 12346)
            ) as remote_client:
                remote = remote_client.get(
                    "/owner/v1/backup/status",
                    headers={"Authorization": f"Bearer {owner_token}"},
                )
                self.assertEqual(remote.status_code, 403)

    def test_owner_api_fails_closed_when_recovery_key_is_unavailable(self) -> None:
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=self.data_dir,
            allowed_origins=("http://tauri.localhost",),
        )
        app = create_app(settings=settings)
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            identity = IdentityStore(app.state.database)
            identity.setup_owner("a sufficiently long owner password")
            owner_token = identity.authenticate("a sufficiently long owner password")
            app.state.backup_scheduler = self.scheduler
            app.state.backup_key_store = _KeyStore("")
            response = client.post(
                "/owner/v1/backup/pre-update",
                headers={"Authorization": f"Bearer {owner_token}"},
            )
            self.assertEqual(response.status_code, 503)
            self.assertFalse(response.json()["detail"]["update_allowed"])
            self.assertEqual(response.json()["detail"]["code"], "recovery_key_unavailable")


if __name__ == "__main__":
    unittest.main()
