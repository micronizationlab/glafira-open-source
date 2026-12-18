from __future__ import annotations

import json
import shutil
from contextlib import closing
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.backup_scheduler import BackupScheduler
from glafira_core.bridge_certificates import BridgeCertificateStore
from glafira_core.backup_update import (
    _rotate_staged_change_feed_generation,
    BackupUpdateError,
    find_verified_backup,
    load_recovery_metrics,
    persist_recovery_metrics,
    run_restore_drill,
    stage_verified_backup_generation,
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

    def _create_v24_backup(self) -> tuple[str, Path, dict]:
        with closing(sqlite3.connect(self.database.path)) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        legacy_database = self.root / "legacy-v24.sqlite3"
        shutil.copy2(self.database.path, legacy_database)
        with closing(sqlite3.connect(legacy_database)) as connection:
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DROP TABLE device_grant_step_up_proofs")
            connection.execute(
                "UPDATE core_metadata SET value='24' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version=24")
            connection.commit()

        backup_id = "a" * 32
        archive = self.scheduler.primary_destination / f"{backup_id}.glafira"
        archive.parent.mkdir(parents=True, exist_ok=True)
        encrypted = create_encrypted_backup(legacy_database, archive, self.key)
        created = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        manifest = self.scheduler._make_manifest(
            backup_id,
            "pre_update",
            created,
            created,
            created[:10],
            backup_id,
            archive,
            encrypted,
            self.key,
        )
        self.scheduler._write_manifest_atomic(
            archive.with_name(backup_id + ".manifest.json"), manifest
        )
        return backup_id, archive, manifest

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


    def test_restore_drill_migrates_previous_schema_backup_in_isolation(self) -> None:
        legacy = self.root / "legacy-restore-drill.sqlite3"
        with closing(sqlite3.connect(self.database.path)) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        shutil.copy2(self.database.path, legacy)
        with closing(sqlite3.connect(legacy)) as connection:
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DROP TABLE device_grant_step_up_proofs")
            connection.execute("UPDATE core_metadata SET value='24' WHERE key='schema_version'")
            connection.execute("PRAGMA user_version=24")
            connection.commit()
        archive = self.root / "legacy-v24.glafira"
        encrypted = create_encrypted_backup(legacy, archive, self.key)
        self.assertEqual(encrypted.schema_version, 24)
        archive_before = archive.read_bytes()
        created = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

        result = run_restore_drill(
            archive_path=archive,
            backup_id="b" * 32,
            kind="pre_update",
            created_at=created,
            recovery_key=self.key,
            data_dir=self.data_dir,
        )

        self.assertTrue(result.verified)
        self.assertEqual(result.schema_version, SCHEMA_VERSION)
        self.assertEqual(archive.read_bytes(), archive_before)
        with closing(sqlite3.connect(legacy)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 24)
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='device_grant_step_up_proofs'"
                ).fetchone()[0],
                0,
            )

    def test_staged_generation_migrates_previous_schema_backup_before_rotation(self) -> None:
        backup_id, archive, manifest = self._create_v24_backup()
        self.assertEqual(manifest["schema_version"], 24)
        active_database_before = self.database.path.read_bytes()
        archive_before = archive.read_bytes()
        (self.data_dir / "security").mkdir(parents=True, exist_ok=True)
        result = stage_verified_backup_generation(
            self.scheduler, backup_id, self.key, self.data_dir
        )
        generation = self.data_dir.parent / (self.data_dir.name + "-generations") / result["generation_id"]
        self.assertTrue(result["verified"])
        self.assertEqual(result["schema_version"], SCHEMA_VERSION)
        self.assertEqual(
            verify_restored_database(generation / "mother-core.sqlite3")["schema_version"],
            SCHEMA_VERSION,
        )
        self.assertTrue((generation / "backups" / f"{backup_id}.glafira").is_file())
        self.assertTrue((generation / "security").is_dir())
        self.assertEqual(self.database.path.read_bytes(), active_database_before)
        self.assertEqual(archive.read_bytes(), archive_before)

    def test_restore_generation_invalidates_all_unconsumed_owner_step_up_proofs(self) -> None:
        staged_database = self.root / "staged-proof-restore.sqlite3"
        shutil.copy2(self.database.path, staged_database)
        created_at = "2026-12-13T00:00:00.000Z"
        connection = sqlite3.connect(staged_database)
        try:
            device_id = "device_0123456789abcdef"
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id, device_name, public_key, key_fingerprint, status, created_at
                   ) VALUES (?, 'Restore test Device', ?, ?, 'trusted', ?)""",
                (device_id, "c" * 44, "d" * 64, created_at),
            )
            connection.execute(
                """INSERT INTO owner_action_proofs(
                       proof_hash, owner_session_token_hash, action, resource_id,
                       created_at, expires_at, consumed_at
                   ) VALUES (?, ?, 'device.revoke', ?, ?, ?, NULL)""",
                (
                    "a" * 64,
                    "b" * 64,
                    device_id,
                    created_at,
                    "2026-12-13T00:01:00.000Z",
                ),
            )
            connection.execute(
                """INSERT INTO device_grant_step_up_proofs(
                       proof_hash, owner_session_token_hash, action, device_id,
                       policy_revision, created_at, expires_at, consumed_at
                   ) VALUES (?, ?, 'device.operations_write', ?, 1, ?, ?, NULL)""",
                (
                    "e" * 64,
                    "f" * 64,
                    device_id,
                    created_at,
                    "2026-12-13T00:01:00.000Z",
                ),
            )
            connection.commit()
        finally:
            connection.close()

        _rotate_staged_change_feed_generation(staged_database)

        connection = sqlite3.connect(staged_database)
        try:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM owner_action_proofs").fetchone()[0],
                0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM device_grant_step_up_proofs"
                ).fetchone()[0],
                0,
            )
        finally:
            connection.close()

    def test_restore_verification_requires_owner_action_proof_table(self) -> None:
        missing_table = self.root / "missing-owner-action-proofs.sqlite3"
        shutil.copy2(self.database.path, missing_table)
        connection = sqlite3.connect(missing_table)
        try:
            connection.execute("DROP TABLE owner_action_proofs")
        finally:
            connection.close()

        with self.assertRaisesRegex(BackupUpdateError, "required_core_tables_missing"):
            verify_restored_database(missing_table)

    def test_restore_verification_requires_device_grant_step_up_proof_table(self) -> None:
        missing_table = self.root / "missing-device-grant-step-up-proofs.sqlite3"
        shutil.copy2(self.database.path, missing_table)
        with closing(sqlite3.connect(missing_table)) as connection:
            with connection:
                connection.execute("DROP TABLE device_grant_step_up_proofs")

        with self.assertRaises(BackupUpdateError) as missing:
            verify_restored_database(missing_table)
        self.assertEqual(missing.exception.code, "required_core_tables_missing")

    def test_restore_verification_requires_consistent_bridge_change_feed(self) -> None:
        missing_table = self.root / "missing-change-feed.sqlite3"
        shutil.copy2(self.database.path, missing_table)
        with closing(sqlite3.connect(missing_table)) as connection:
            with connection:
                connection.execute("DROP TABLE shared_change_log")
        with self.assertRaises(BackupUpdateError) as missing:
            verify_restored_database(missing_table)
        self.assertEqual(missing.exception.code, "required_core_tables_missing")

        inconsistent = self.root / "inconsistent-change-feed.sqlite3"
        shutil.copy2(self.database.path, inconsistent)
        with closing(sqlite3.connect(inconsistent)) as connection:
            with connection:
                connection.execute(
                    "UPDATE shared_change_feed_metadata SET retained_event_count=1 WHERE singleton_id=1"
                )
        with self.assertRaises(BackupUpdateError) as mismatch:
            verify_restored_database(inconsistent)
        self.assertEqual(mismatch.exception.code, "change_feed_metadata_mismatch")

    def test_restore_verification_rejects_missing_or_malformed_feed_generation(self) -> None:
        malformed = self.root / "malformed-feed-generation.sqlite3"
        shutil.copy2(self.database.path, malformed)
        with closing(sqlite3.connect(malformed)) as connection:
            with connection:
                connection.execute(
                    "UPDATE shared_change_feed_metadata SET feed_generation='not-a-generation' WHERE singleton_id=1"
                )
        with self.assertRaises(BackupUpdateError) as invalid:
            verify_restored_database(malformed)
        self.assertEqual(invalid.exception.code, "change_feed_metadata_invalid")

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

    def test_staged_generation_copies_only_required_state_and_reprotects_active_bridge_key(self) -> None:
        security = self.data_dir / "security"
        security.mkdir(exist_ok=True)
        (security / "backup-recovery-key.dpapi").write_bytes(b"protected recovery material")
        (security / "core-instance-id").write_text("7a3e1a6b-3df1-4d62-91fd-12a9a83c9d4f\n", encoding="ascii")
        (security / "recovery-metrics.json").write_text('{"private":"not required"}', encoding="utf-8")
        (security / ".backup-key-abandoned.tmp").write_bytes(b"temporary material")

        bridge = self.data_dir / "bridge-tls"
        active_generation = "a" * 32
        inactive_generation = "b" * 32
        active_dir = bridge / active_generation
        inactive_dir = bridge / inactive_generation
        active_dir.mkdir(parents=True)
        inactive_dir.mkdir()
        active_certificate = active_dir / "certificate.pem"
        active_private_key = active_dir / "private-key.pem"
        active_certificate.write_bytes(b"active certificate")
        active_private_key.write_bytes(b"active private key")
        (inactive_dir / "certificate.pem").write_bytes(b"old certificate")
        (inactive_dir / "private-key.pem").write_bytes(b"old private key")
        configuration = {
            "generation": active_generation,
            "bind_host": "192.0.2.10",
            "bind_port": 9443,
        }
        (bridge / "active.json").write_text(json.dumps(configuration), encoding="utf-8")
        marker = self.data_dir / "owner-recovery-id.dpapi"
        marker.write_bytes(b"protected owner recovery marker")
        with self.database.connection() as connection:
            source_feed_generation = connection.execute(
                "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()["feed_generation"]
        outcome = self.scheduler.create_pre_update()
        before = self.database.path.read_bytes()

        def active_pair(store):
            selected = store.active_configuration()
            if selected is None or selected["generation"] is None:
                return None
            directory = store.root / selected["generation"]
            return directory / "certificate.pem", directory / "private-key.pem"

        def stage_bridge(store, certificate_pem, private_key_pem, bind_host):
            staged_generation = "c" * 32
            directory = store.root / staged_generation
            directory.mkdir(parents=True)
            (directory / "certificate.pem").write_bytes(certificate_pem)
            (directory / "private-key.pem").write_bytes(private_key_pem)
            return SimpleNamespace(generation=staged_generation)

        def activate_bridge(store, generation, bind_host, bind_port):
            store._atomic_manifest(generation, bind_host, bind_port)

        with (
            patch.object(BridgeCertificateStore, "active_pair", autospec=True, side_effect=active_pair),
            patch.object(BridgeCertificateStore, "stage", autospec=True, side_effect=stage_bridge) as stage_key,
            patch.object(BridgeCertificateStore, "activate", autospec=True, side_effect=activate_bridge) as activate_key,
        ):
            result = stage_verified_backup_generation(
                self.scheduler, outcome.backup_id, self.key, self.data_dir
            )

        generation = self.data_dir.parent / (self.data_dir.name + "-generations") / result["generation_id"]
        staged_security = generation / "security"
        staged_bridge = generation / "bridge-tls"
        self.assertTrue(result["verified"])
        self.assertEqual(result["status"], "staged")
        self.assertEqual(result["backup_id"], outcome.backup_id)
        self.assertEqual(verify_restored_database(generation / "mother-core.sqlite3")["integrity_check"], "ok")
        with closing(sqlite3.connect(generation / "mother-core.sqlite3")) as restored:
            restored_feed = restored.execute(
                "SELECT feed_generation, baseline_required FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()
        self.assertNotEqual(restored_feed[0], source_feed_generation)
        self.assertRegex(restored_feed[0], r"^[0-9a-f]{32}$")
        self.assertEqual(restored_feed[1], 1)
        self.assertTrue((staged_security / "backup-recovery-key.dpapi").is_file())
        self.assertEqual((staged_security / "core-instance-id").read_text("ascii").strip(),
                         "7a3e1a6b-3df1-4d62-91fd-12a9a83c9d4f")
        self.assertFalse((staged_security / "recovery-metrics.json").exists())
        self.assertFalse((staged_security / ".backup-key-abandoned.tmp").exists())
        staged_configuration = json.loads((staged_bridge / "active.json").read_text("utf-8"))
        self.assertEqual(staged_configuration["generation"], "c" * 32)
        self.assertEqual(staged_configuration["bind_host"], configuration["bind_host"])
        self.assertEqual(staged_configuration["bind_port"], configuration["bind_port"])
        self.assertTrue((staged_bridge / ("c" * 32) / "certificate.pem").is_file())
        self.assertTrue((staged_bridge / ("c" * 32) / "private-key.pem").is_file())
        self.assertFalse((staged_bridge / active_generation).exists())
        self.assertFalse((staged_bridge / inactive_generation).exists())
        stage_key.assert_called_once()
        activate_key.assert_called_once()
        self.assertEqual(stage_key.call_args.args[2], b"active private key")
        self.assertEqual(stage_key.call_args.args[3], configuration["bind_host"])
        self.assertTrue((generation / "owner-recovery-id.dpapi").is_file())
        self.assertTrue((generation / "backups" / (outcome.backup_id + ".glafira")).is_file())
        self.assertTrue((generation / "backups" / (outcome.backup_id + ".manifest.json")).is_file())
        self.assertEqual(self.database.path.read_bytes(), before)
        encoded = json.dumps(result)
        self.assertNotIn(str(self.root), encoded)
        self.assertNotIn(self.key, encoded)

    def test_staging_rejects_non_preupdate_backup(self) -> None:
        (self.data_dir / "security").mkdir(exist_ok=True)
        outcome = self.scheduler.create_manual()
        with self.assertRaisesRegex(BackupUpdateError, "pre_update_snapshot_not_verified"):
            stage_verified_backup_generation(
                self.scheduler, outcome.backup_id, self.key, self.data_dir
            )
        parent = self.data_dir.parent / (self.data_dir.name + "-generations")
        self.assertFalse(parent.exists() and list(parent.iterdir()))

    def test_wrong_recovery_key_removes_incomplete_staging_directory(self) -> None:
        (self.data_dir / "security").mkdir(exist_ok=True)
        outcome = self.scheduler.create_pre_update()
        with self.assertRaises(BackupUpdateError):
            stage_verified_backup_generation(
                self.scheduler, outcome.backup_id, generate_recovery_key(), self.data_dir
            )
        parent = self.data_dir.parent / (self.data_dir.name + "-generations")
        self.assertTrue(parent.is_dir())
        self.assertEqual(list(parent.iterdir()), [])

    def test_staging_rejects_symlinked_bridge_state(self) -> None:
        (self.data_dir / "security").mkdir(exist_ok=True)
        outside = self.root / "outside-bridge"
        outside.mkdir()
        (outside / "private.key").write_bytes(b"not copied")
        bridge = self.data_dir / "bridge-tls"
        try:
            bridge.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is unavailable")
        outcome = self.scheduler.create_pre_update()
        with self.assertRaises(BackupUpdateError):
            stage_verified_backup_generation(
                self.scheduler, outcome.backup_id, self.key, self.data_dir
            )
        self.assertFalse((self.data_dir.parent / (self.data_dir.name + "-generations") / "outside-bridge").exists())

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

            (self.data_dir / "security").mkdir(exist_ok=True)
            response = client.post(
                "/owner/v1/backup/pre-update",
                headers={"Authorization": f"Bearer {owner_token}"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["update_allowed"])
            self.assertTrue(response.json()["verified"])
            self.assertEqual(response.headers["cache-control"], "no-store")

            denied_stage = client.post(
                "/owner/v1/backup/stage-restore",
                json={"backup_id": response.json()["backup_id"]},
            )
            self.assertEqual(denied_stage.status_code, 401)

            staged = client.post(
                "/owner/v1/backup/stage-restore",
                headers={"Authorization": f"Bearer {owner_token}"},
                json={"backup_id": response.json()["backup_id"]},
            )
            self.assertEqual(staged.status_code, 200, staged.text)
            self.assertTrue(staged.json()["verified"])
            self.assertEqual(staged.json()["status"], "staged")
            self.assertNotIn(str(self.root), staged.text)
            self.assertNotIn(self.key, staged.text)
            self.assertEqual(staged.headers["cache-control"], "no-store")

            path_injection = client.post(
                "/owner/v1/backup/stage-restore",
                headers={"Authorization": f"Bearer {owner_token}"},
                json={"backup_id": response.json()["backup_id"], "destination": str(self.root)},
            )
            self.assertEqual(path_injection.status_code, 422)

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

                remote_stage = remote_client.post(
                    "/owner/v1/backup/stage-restore",
                    headers={"Authorization": f"Bearer {owner_token}"},
                    json={"backup_id": response.json()["backup_id"]},
                )
                self.assertEqual(remote_stage.status_code, 403)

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
