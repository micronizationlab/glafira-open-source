from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from glafira_core.backup_scheduler import (
    BackupSchedulerBusyError,
    BackupSchedulerConfig,
    CoreLiteBackupScheduler,
)
from glafira_core.encrypted_backup import generate_recovery_key


class CoreLiteBackupSchedulerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.data_dir = self.root / "core-data"
        self.data_dir.mkdir()
        self.database = self.data_dir / "core.sqlite3"
        with sqlite3.connect(self.database) as connection:
            connection.execute("PRAGMA user_version = 7")
            connection.execute("CREATE TABLE records(record_id TEXT PRIMARY KEY, value TEXT)")
            connection.execute("INSERT INTO records VALUES ('one', 'preserve me')")
        self.key = generate_recovery_key()
        self.events = []
        self.now = datetime(2026, 12, 11, 3, 5, tzinfo=datetime.now().astimezone().tzinfo)
        self.scheduler = self.make_scheduler()

    def tearDown(self) -> None:
        self.scheduler.stop()
        self.directory.cleanup()

    def make_scheduler(self, **kwargs) -> CoreLiteBackupScheduler:
        config = kwargs.pop(
            "config",
            BackupSchedulerConfig(
                minimum_free_bytes=0,
                poll_interval_seconds=1,
                retry_interval_seconds=60,
            ),
        )
        return CoreLiteBackupScheduler(
            self.database,
            self.data_dir,
            kwargs.pop("recovery_key_provider", lambda: self.key),
            source_instance_id="test-core-instance",
            config=config,
            additional_destinations=kwargs.pop("additional_destinations", ()),
            event_sink=kwargs.pop("event_sink", self.events.append),
            clock=kwargs.pop("clock", lambda: self.now),
        )

    def archives(self) -> list[Path]:
        return sorted((self.data_dir / "backups").glob("*.glbackup"))

    def manifests(self) -> list[Path]:
        return sorted((self.data_dir / "backups").glob("*.glbackup.manifest.json"))

    def test_automatic_schedule_runs_once_per_local_day_and_persists_state(self) -> None:
        before = self.now.replace(hour=1, minute=59)
        due = self.now.replace(hour=2, minute=1)
        self.assertIsNone(self.scheduler.run_due(before))
        result = self.scheduler.run_due(due)
        self.assertIsNotNone(result)
        self.assertTrue(result.success, result.error_code)
        self.assertEqual(result.kind, "automatic")
        self.assertEqual(len(self.archives()), 1)
        self.assertIsNone(self.scheduler.run_due(due))

        restarted = self.make_scheduler()
        self.assertIsNone(restarted.run_due(due))
        restarted.stop()

    def test_manual_and_pre_update_triggers_create_separate_verified_archives(self) -> None:
        manual = self.scheduler.run_backup("manual")
        pre_update = self.scheduler.run_backup("pre-update")
        self.assertTrue(manual.success, manual.error_code)
        self.assertTrue(pre_update.success, pre_update.error_code)
        self.assertEqual(len(self.archives()), 2)
        self.assertEqual(len(self.manifests()), 2)
        self.assertEqual({event.status for event in self.events}, {"success"})
        self.assertTrue(self.scheduler.verify_backup(manual.manifest_path, self.key)["verified"])
        self.assertTrue(self.scheduler.verify_backup(pre_update.manifest_path, self.key)["verified"])

    def test_manifest_is_authenticated_and_contains_no_recovery_material(self) -> None:
        result = self.scheduler.run_backup("manual")
        self.assertTrue(result.success, result.error_code)
        raw = result.manifest_path.read_bytes()
        self.assertNotIn(self.key.encode("ascii"), raw)
        envelope = json.loads(raw)
        self.assertEqual(envelope["manifest"]["source_instance_id"], "test-core-instance")
        self.assertEqual(envelope["manifest"]["schema_version"], 7)

        envelope["hmac_sha256"] = "0" * 64
        result.manifest_path.write_text(json.dumps(envelope), encoding="ascii")
        with self.assertRaisesRegex(RuntimeError, "authentication_failed"):
            self.scheduler.verify_backup(result.manifest_path, self.key)

    def test_archive_tampering_is_detected_before_restore(self) -> None:
        result = self.scheduler.run_backup("manual")
        self.assertTrue(result.success, result.error_code)
        archive = result.archive_path
        data = bytearray(archive.read_bytes())
        data[-1] ^= 1
        archive.write_bytes(data)
        with self.assertRaisesRegex(RuntimeError, "hash_mismatch"):
            self.scheduler.verify_backup(result.manifest_path, self.key)

    def test_wrong_key_fails_closed_without_marking_backup_success(self) -> None:
        scheduler = self.make_scheduler(recovery_key_provider=lambda: "not-a-valid-key")
        result = scheduler.run_backup("manual")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "backup_key_or_archive_invalid")
        self.assertEqual(self.archives(), [])
        self.assertEqual(self.events[-1].status, "failure")
        scheduler.stop()

    def test_recovery_key_provider_failure_is_reported_without_secret_details(self) -> None:
        scheduler = self.make_scheduler(
            recovery_key_provider=lambda: (_ for _ in ()).throw(RuntimeError("secret details"))
        )
        result = scheduler.run_backup("manual")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "backup_recovery_key_unavailable")
        self.assertNotIn("secret details", repr(self.events[-1]))
        scheduler.stop()

    def test_optional_destination_failure_does_not_suppress_primary_backup(self) -> None:
        missing = self.root / "missing-additional-volume"
        scheduler = self.make_scheduler(additional_destinations=(missing,))
        result = scheduler.run_backup("manual")
        self.assertTrue(result.success, result.error_code)
        self.assertIn("additional_destination_unavailable", result.warnings)
        self.assertTrue(result.archive_path.exists())
        scheduler.stop()

    def test_insufficient_free_space_fails_before_creating_archive(self) -> None:
        usage = type("Usage", (), {"total": 1000, "used": 900, "free": 1})()
        with patch("glafira_core.backup_scheduler.shutil.disk_usage", return_value=usage):
            result = self.scheduler.run_backup("manual")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "backup_destination_insufficient_space")
        self.assertEqual(self.archives(), [])

    def test_live_database_directory_cannot_be_used_as_backup_destination(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "live_database_directory"):
            self.scheduler._prepare_destination(
                self.data_dir, create=False, estimated_bytes=0
            )

    def test_retention_removes_old_automatic_first_and_preserves_verified_point(self) -> None:
        clock_value = [self.now]

        def advancing_clock():
            current = clock_value[0]
            clock_value[0] = current + timedelta(seconds=1)
            return current

        scheduler = self.make_scheduler(
            config=BackupSchedulerConfig(
                automatic_retention=2,
                manual_retention=3,
                minimum_free_bytes=0,
                poll_interval_seconds=1,
                retry_interval_seconds=60,
            ),
            clock=advancing_clock,
        )
        results = [scheduler.run_backup("automatic") for _ in range(3)]
        self.assertTrue(all(result.success for result in results))
        self.assertEqual(len(self.archives()), 2)
        self.assertTrue(results[-1].archive_path.exists())
        scheduler.stop()

    def test_manual_retention_requires_explicit_confirmation(self) -> None:
        scheduler = self.make_scheduler(
            config=BackupSchedulerConfig(
                automatic_retention=2,
                manual_retention=3,
                minimum_free_bytes=0,
                poll_interval_seconds=1,
                retry_interval_seconds=60,
            )
        )
        for _ in range(4):
            result = scheduler.run_backup("manual")
            self.assertTrue(result.success, result.error_code)
        self.assertEqual(len(self.archives()), 4)
        confirmed = scheduler.run_backup("manual", confirm_manual_deletion=True)
        self.assertTrue(confirmed.success, confirmed.error_code)
        self.assertEqual(len(self.archives()), 3)
        scheduler.stop()

    def test_storage_warning_threshold_is_reported(self) -> None:
        usage = type("Usage", (), {
            "total": 1_000_000_000,
            "used": 900_000_000,
            "free": 100_000_000,
        })()
        with patch("glafira_core.backup_scheduler.shutil.disk_usage", return_value=usage):
            result = self.scheduler.run_backup("manual")
        self.assertTrue(result.success, result.error_code)
        self.assertIn("storage_warning_threshold_reached", result.warnings)

    def test_total_storage_limit_removes_old_automatic_first_and_keeps_one_verified_point(self) -> None:
        clock_value = [self.now]

        def advancing_clock():
            current = clock_value[0]
            clock_value[0] = current + timedelta(seconds=1)
            return current

        scheduler = self.make_scheduler(
            config=BackupSchedulerConfig(
                automatic_retention=14,
                manual_retention=5,
                minimum_free_bytes=0,
                max_total_bytes=1,
                poll_interval_seconds=1,
                retry_interval_seconds=60,
            ),
            clock=advancing_clock,
        )
        first = scheduler.run_backup("automatic")
        second = scheduler.run_backup("automatic")
        self.assertTrue(first.success, first.error_code)
        self.assertTrue(second.success, second.error_code)
        self.assertEqual(len(self.archives()), 1)
        self.assertTrue(second.archive_path.exists())
        self.assertIn("storage_limit_requires_owner_action", second.warnings)
        scheduler.stop()

    def test_storage_limit_never_deletes_manual_snapshots_without_confirmation(self) -> None:
        scheduler = self.make_scheduler(
            config=BackupSchedulerConfig(
                automatic_retention=14,
                manual_retention=5,
                minimum_free_bytes=0,
                max_total_bytes=1,
                poll_interval_seconds=1,
                retry_interval_seconds=60,
            )
        )
        first = scheduler.run_backup("manual")
        second = scheduler.run_backup("manual")
        self.assertTrue(first.success, first.error_code)
        self.assertTrue(second.success, second.error_code)
        self.assertEqual(len(self.archives()), 2)
        self.assertIn("storage_limit_requires_owner_action", second.warnings)
        scheduler.stop()

    def test_corrupt_scheduler_state_fails_closed(self) -> None:
        self.scheduler.security_dir.mkdir(parents=True)
        self.scheduler.state_path.write_bytes(b"{broken")
        with self.assertRaisesRegex(RuntimeError, "scheduler_state_invalid"):
            self.scheduler.run_due(self.now)

    def test_interrupted_manifest_write_removes_uncommitted_archive(self) -> None:
        with patch(
            "glafira_core.backup_scheduler._atomic_write",
            side_effect=RuntimeError("simulated interrupted manifest write"),
        ):
            result = self.scheduler.run_backup("manual")
        self.assertFalse(result.success)
        self.assertEqual(self.archives(), [])
        self.assertEqual(self.manifests(), [])

    def test_single_flight_rejects_overlapping_backup_runs(self) -> None:
        entered = threading.Event()
        release = threading.Event()

        def blocking_key_provider() -> str:
            entered.set()
            release.wait(timeout=5)
            return self.key

        scheduler = self.make_scheduler(recovery_key_provider=blocking_key_provider)
        first_result = []
        thread = threading.Thread(target=lambda: first_result.append(scheduler.run_backup("manual")))
        thread.start()
        self.assertTrue(entered.wait(timeout=2))
        with self.assertRaises(BackupSchedulerBusyError):
            scheduler.run_backup("manual")
        release.set()
        thread.join(timeout=10)
        self.assertFalse(thread.is_alive())
        self.assertTrue(first_result[0].success, first_result[0].error_code)
        scheduler.stop()

    def test_start_and_stop_are_idempotent(self) -> None:
        self.scheduler.start()
        self.scheduler.start()
        self.assertTrue(self.scheduler.stop(timeout=2))
        self.assertTrue(self.scheduler.stop(timeout=2))


if __name__ == "__main__":
    unittest.main()
