from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, time, timezone
from pathlib import Path
from unittest.mock import patch

from glafira_core.backup_scheduler import BackupScheduler
from glafira_core.encrypted_backup import generate_recovery_key


class BackupSchedulerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data_dir = self.root / "core-data"
        self.data_dir.mkdir()
        self.database = self.data_dir / "core.sqlite3"
        connection = sqlite3.connect(self.database)
        connection.execute("PRAGMA user_version = 1")
        connection.execute("CREATE TABLE records(id TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("CREATE TABLE core_metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO core_metadata(key, value) VALUES ('schema_version', '1')")
        connection.execute("INSERT INTO records VALUES ('one', 'preserve me')")
        connection.commit()
        connection.close()
        self.key = generate_recovery_key()
        self.events = []
        self.now = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)
        self.scheduler = self.make_scheduler()

    def tearDown(self) -> None:
        self.scheduler.stop()
        self.temp.cleanup()

    def make_scheduler(self, **kwargs) -> BackupScheduler:
        return BackupScheduler(
            database_path=self.database,
            data_dir=self.data_dir,
            key_provider=lambda: self.key,
            source_instance_id="test-instance",
            application_version="0.1.0",
            clock=lambda: self.now,
            event_sink=self.events.append,
            minimum_free_space_bytes=0,
            poll_seconds=3600,
            **kwargs,
        )

    def test_manual_backup_is_encrypted_manifest_authenticated_and_restorable(self) -> None:
        outcome = self.scheduler.create_manual()
        self.assertEqual(outcome.verified_destinations, ("primary",))
        self.assertTrue(outcome.primary_archive.is_file())
        manifest_path = outcome.primary_archive.with_name(outcome.backup_id + ".manifest.json")
        manifest = json.loads(manifest_path.read_text("utf-8"))
        self.assertTrue(manifest["verified"])
        self.assertEqual(manifest["kind"], "manual")
        self.assertEqual(manifest["source"], "Core Lite SQLite")
        self.assertEqual(manifest["product"], "GLAFIRA")
        self.assertEqual(manifest["source_instance_id"], "test-instance")
        self.assertEqual(manifest["application_version"], "0.1.0")
        self.assertIn("completed_at", manifest)
        self.assertNotIn(self.key, manifest_path.read_text("utf-8"))
        self.assertEqual(self.scheduler._verify_manifest(manifest_path, self.key)["backup_id"], outcome.backup_id)

    def test_automatic_schedule_runs_once_per_local_calendar_day(self) -> None:
        self.now = datetime(2026, 12, 11, 1, 59, tzinfo=timezone.utc)
        self.assertIsNone(self.scheduler.run_due_once())
        self.now = datetime(2026, 12, 11, 2, 0, tzinfo=timezone.utc)
        first = self.scheduler.run_due_once()
        self.assertIsNotNone(first)
        self.assertEqual(first.kind, "automatic")
        self.assertIsNone(self.scheduler.run_due_once())

    def test_restore_drill_restores_isolated_copy_and_persists_authenticated_metrics(self) -> None:
        import hashlib
        import hmac

        outcome = self.scheduler.create_pre_update()
        report = self.scheduler.restore_drill(outcome.backup_id)
        self.assertEqual(report.backup_id, outcome.backup_id)
        self.assertEqual(report.schema_version, 1)
        self.assertGreater(report.archive_size_bytes, 0)
        self.assertGreater(report.restored_size_bytes, 0)
        self.assertGreaterEqual(report.restore_duration_ms, 0)
        self.assertGreaterEqual(report.rpo_seconds, 0)
        reports = list((self.scheduler.primary_destination / "restore-drills").glob("*.restore.json"))
        self.assertEqual(len(reports), 1)
        raw = json.loads(reports[0].read_text("utf-8"))
        authentication = raw.pop("authentication")
        expected = hmac.new(
            self.scheduler._manifest_key(self.key),
            self.scheduler._canonical_json(raw),
            hashlib.sha256,
        ).hexdigest()
        self.assertTrue(hmac.compare_digest(authentication, expected))
        serialized = reports[0].read_text("utf-8")
        self.assertNotIn(self.key, serialized)
        self.assertNotIn(str(self.data_dir), serialized)
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE id='one'").fetchone()[0],
                "preserve me",
            )
        self.assertTrue(outcome.primary_archive.is_file())

    def test_restore_drill_wrong_key_fails_without_touching_live_database_or_archive(self) -> None:
        outcome = self.scheduler.create_manual()
        self.key = generate_recovery_key()
        with self.assertRaisesRegex(ValueError, "authentication"):
            self.scheduler.restore_drill(outcome.backup_id)
        self.assertTrue(outcome.primary_archive.is_file())
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE id='one'").fetchone()[0],
                "preserve me",
            )

    def test_restore_drill_tampered_archive_fails_and_preserves_source(self) -> None:
        outcome = self.scheduler.create_manual()
        with outcome.primary_archive.open("ab") as stream:
            stream.write(b"tampered")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.scheduler.restore_drill(outcome.backup_id)
        self.assertTrue(outcome.primary_archive.is_file())
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE id='one'").fetchone()[0],
                "preserve me",
            )

    def test_restore_drill_blocks_when_restored_core_readiness_fails(self) -> None:
        outcome = self.scheduler.create_manual()
        with self.assertRaisesRegex(sqlite3.DatabaseError, "readiness"):
            self.scheduler.restore_drill(
                outcome.backup_id,
                readiness_check=lambda _path: False,
            )
        self.assertTrue(outcome.primary_archive.is_file())
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE id='one'").fetchone()[0],
                "preserve me",
            )

    def test_restore_drill_rejects_invalid_identifier_before_file_access(self) -> None:
        with self.assertRaisesRegex(ValueError, "identifier"):
            self.scheduler.restore_drill("../outside")

    def test_restore_drill_accepts_verified_empty_bootstrap_database(self) -> None:
        empty_database = self.data_dir / "empty-core.sqlite3"
        with sqlite3.connect(empty_database) as connection:
            connection.execute("PRAGMA user_version = 0")
        scheduler = BackupScheduler(
            database_path=empty_database,
            data_dir=self.data_dir,
            key_provider=lambda: self.key,
            source_instance_id="empty-bootstrap",
            application_version="0.1.0",
            clock=lambda: self.now,
            minimum_free_space_bytes=0,
        )
        self.addCleanup(scheduler.stop)
        outcome = scheduler.create_manual()
        drill = scheduler.restore_drill(outcome.backup_id)
        self.assertEqual(drill.schema_version, 0)
        self.assertTrue(outcome.primary_archive.is_file())

    def test_restore_drill_refuses_to_run_concurrently_with_backup(self) -> None:
        outcome = self.scheduler.create_manual()
        self.scheduler._run_lock.acquire()
        try:
            with self.assertRaisesRegex(RuntimeError, "already running"):
                self.scheduler.restore_drill(outcome.backup_id)
        finally:
            self.scheduler._run_lock.release()

    def test_manual_and_pre_update_triggers_are_distinct(self) -> None:
        manual = self.scheduler.create_manual()
        pre_update = self.scheduler.create_pre_update()
        self.assertEqual(manual.kind, "manual")
        self.assertEqual(pre_update.kind, "pre_update")
        self.assertNotEqual(manual.backup_id, pre_update.backup_id)

    def test_tampered_manifest_and_wrong_recovery_key_fail_closed(self) -> None:
        outcome = self.scheduler.create_manual()
        path = outcome.primary_archive.with_name(outcome.backup_id + ".manifest.json")
        changed = json.loads(path.read_text("utf-8"))
        changed["kind"] = "automatic"
        path.write_text(json.dumps(changed), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "authentication"):
            self.scheduler._verify_manifest(path, self.key)
        with self.assertRaisesRegex(ValueError, "authentication"):
            self.scheduler._verify_manifest(path, generate_recovery_key())

    def test_archive_verification_rejects_wrong_key(self) -> None:
        outcome = self.scheduler.create_manual()
        with self.assertRaises(ValueError):
            self.scheduler._verify_archive(outcome.primary_archive, generate_recovery_key())

    def test_symlinked_destination_is_rejected(self) -> None:
        outside = self.root / "outside"
        outside.mkdir()
        link = self.root / "linked-backups"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is unavailable")
        with self.assertRaisesRegex(ValueError, "untrusted"):
            self.scheduler._validate_destination(link)

    def test_live_database_directory_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "live database"):
            self.scheduler._validate_destination(self.data_dir)

    def test_destination_identifiers_cannot_leak_paths_or_arbitrary_metadata(self) -> None:
        with self.assertRaisesRegex(ValueError, "destination identifiers"):
            self.make_scheduler(additional_destinations={"../private-path": self.root / "external"})

    def test_insufficient_free_space_fails_before_archive_publication(self) -> None:
        self.scheduler.minimum_free_space_bytes = 10**18
        with self.assertRaisesRegex(OSError, "free space"):
            self.scheduler.create_manual()
        self.assertEqual(list(self.scheduler.primary_destination.glob("*.glafira")), [])

    def test_total_storage_limit_blocks_backup_without_deleting_recovery_point(self) -> None:
        scheduler = self.make_scheduler(total_storage_limit_bytes=1)
        self.addCleanup(scheduler.stop)
        with self.assertRaisesRegex(OSError, "storage limit"):
            scheduler.create_manual()
        self.assertEqual(list(scheduler.primary_destination.glob("*.glafira")), [])

    def test_interrupted_manifest_publication_removes_unverified_archive(self) -> None:
        with patch.object(
            self.scheduler, "_write_manifest_atomic", side_effect=OSError("simulated manifest interruption")
        ):
            with self.assertRaisesRegex(OSError, "could not be verified"):
                self.scheduler.create_manual()
        self.assertEqual(list(self.scheduler.primary_destination.glob("*.glafira")), [])
        self.assertEqual(list(self.scheduler.primary_destination.glob("*.manifest.json")), [])

    def test_optional_destination_failure_does_not_discard_primary_backup(self) -> None:
        self.scheduler.additional_destinations = {"optional": self.root / "optional"}
        original = self.scheduler._validate_destination
        def validate(path: Path) -> None:
            if path == self.root / "optional":
                raise PermissionError("do not expose this diagnostic")
            original(path)
        with patch.object(self.scheduler, "_validate_destination", side_effect=validate):
            outcome = self.scheduler.create_manual()
        self.assertEqual(outcome.verified_destinations, ("primary",))
        self.assertEqual(outcome.failed_destinations, ("optional",))
        self.assertNotIn("do not expose", repr(self.events))

    def test_storage_governor_reports_warning_and_limit(self) -> None:
        scheduler = self.make_scheduler(total_storage_limit_bytes=1, warning_percent=85)
        self.addCleanup(scheduler.stop)
        scheduler.primary_destination.mkdir()
        (scheduler.primary_destination / "fixture.bin").write_bytes(b"1234")
        status = scheduler.storage_status()
        self.assertTrue(status.warning)
        self.assertTrue(status.over_limit)
        self.assertEqual(status.used_bytes, 4)

    def test_retention_removes_oldest_automatic_but_preserves_newest_verified(self) -> None:
        scheduler = self.make_scheduler(automatic_retention=1)
        self.addCleanup(scheduler.stop)
        first = scheduler.run_due_once()
        self.assertIsNotNone(first)
        self.now = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        second = scheduler.run_due_once()
        self.assertIsNotNone(second)
        manifests = scheduler._verified_manifests(scheduler.primary_destination)
        self.assertEqual([m["backup_id"] for m in manifests], [second.backup_id])
        self.assertTrue(second.primary_archive.exists())

    def test_manual_retention_requires_confirmation_and_only_planner_candidates(self) -> None:
        scheduler = self.make_scheduler(manual_retention=3)
        self.addCleanup(scheduler.stop)
        created = []
        for day in range(1, 5):
            self.now = datetime(2026, 12, day, 3, 0, tzinfo=timezone.utc)
            created.append(scheduler.create_manual())
        with self.assertRaises(PermissionError):
            scheduler.prune_manual((created[0].backup_id,), confirmed=False)
        plan = __import__("glafira_core.backup_retention", fromlist=["plan_snapshot_retention"]).plan_snapshot_retention(
            scheduler._inventory(scheduler.primary_destination), manual_limit=3
        )
        self.assertEqual(plan.manual_review_candidate_ids, (created[0].backup_id,))
        self.assertEqual(scheduler.prune_manual(plan.manual_review_candidate_ids, confirmed=True), plan.manual_review_candidate_ids)

    def test_single_flight_prevents_overlapping_manual_and_scheduled_jobs(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        original = self.scheduler._create_locked
        def blocked(kind):
            entered.set()
            release.wait(2)
            return original(kind)
        with patch.object(self.scheduler, "_create_locked", side_effect=blocked):
            worker = threading.Thread(target=self.scheduler.create_manual)
            worker.start()
            self.assertTrue(entered.wait(1))
            self.now = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)
            self.assertIsNone(self.scheduler.run_due_once())
            release.set()
            worker.join(5)
        self.assertFalse(worker.is_alive())

    def test_two_concurrent_due_checks_publish_only_one_daily_snapshot(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        original = self.scheduler._create_locked
        def blocked(kind):
            entered.set()
            release.wait(2)
            return original(kind)
        with patch.object(self.scheduler, "_create_locked", side_effect=blocked):
            worker = threading.Thread(target=self.scheduler.run_due_once)
            worker.start()
            self.assertTrue(entered.wait(1))
            self.assertIsNone(self.scheduler.run_due_once())
            release.set()
            worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(list(self.scheduler.primary_destination.glob("*.glafira"))), 1)

    def test_storage_pressure_removes_oldest_automatic_but_never_only_recovery_point(self) -> None:
        scheduler = self.make_scheduler(automatic_retention=14)
        self.addCleanup(scheduler.stop)
        first = scheduler.run_due_once()
        self.assertIsNotNone(first)
        self.now = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)
        second = scheduler.run_due_once()
        self.assertIsNotNone(second)
        used = scheduler._storage_used(scheduler.primary_destination)
        required = max(self.database.stat().st_size * 2, 1024 * 1024)
        scheduler.total_storage_limit_bytes = used + required - 1
        self.now = datetime(2026, 12, 13, 3, 0, tzinfo=timezone.utc)
        third = scheduler.run_due_once()
        self.assertIsNotNone(third)
        manifests = scheduler._verified_manifests(scheduler.primary_destination)
        self.assertEqual({m["backup_id"] for m in manifests}, {second.backup_id, third.backup_id})
        self.assertFalse(first.primary_archive.exists())

    def test_storage_pressure_refuses_to_delete_the_only_verified_recovery_point(self) -> None:
        scheduler = self.make_scheduler()
        self.addCleanup(scheduler.stop)
        first = scheduler.create_manual()
        used = scheduler._storage_used(scheduler.primary_destination)
        required = max(self.database.stat().st_size * 2, 1024 * 1024)
        scheduler.total_storage_limit_bytes = used + required - 1
        with self.assertRaisesRegex(OSError, "only verified"):
            scheduler.create_manual()
        self.assertTrue(first.primary_archive.exists())
        self.assertEqual(
            [m["backup_id"] for m in scheduler._verified_manifests(scheduler.primary_destination)],
            [first.backup_id],
        )

    def test_start_and_stop_are_idempotent(self) -> None:
        self.assertTrue(self.scheduler.start())
        self.assertFalse(self.scheduler.start())
        self.assertTrue(self.scheduler.stop())
        self.assertTrue(self.scheduler.stop())


if __name__ == "__main__":
    unittest.main()
