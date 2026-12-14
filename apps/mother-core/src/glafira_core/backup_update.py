"""Fail-closed pre-update recovery checks and isolated restore drills."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import threading
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .backup import SQLiteSnapshot
from .database import SCHEMA_VERSION
from .encrypted_backup import restore_encrypted_backup

_METRICS_VERSION = 1
_MAX_METRICS_BYTES = 64 * 1024
_MAX_METRICS_RECORDS = 20
_BACKUP_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_FEED_GENERATION_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_METRICS_WRITE_LOCK = threading.Lock()
_REQUIRED_TABLES = frozenset(
    {
        "core_metadata",
        "tasks",
        "task_state_events",
        "task_effects",
        "operation_log",
        "operation_tombstones",
        "owner_credentials",
        "owner_action_proofs",
        "auth_sessions",
        "trusted_devices",
        "pairing_codes",
        "identity_events",
        "device_sessions",
        "device_auth_challenges",
        "device_session_events",
        "device_operation_grants",
        "device_operation_grant_events",
        "shared_entities",
        "shared_change_log",
        "shared_change_feed_metadata",
        "device_shared_read_grants",
        "device_shared_read_grant_events",
    }
)


class BackupUpdateError(RuntimeError):
    """A bounded, non-secret recovery-gate failure code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class RecoveryDrillResult:
    metrics_id: str
    backup_id: str
    kind: str
    status: str
    verified: bool
    created_at: str
    measured_at: str
    rpo_seconds: float
    rto_seconds: float
    archive_size_bytes: int
    plaintext_size_bytes: int
    schema_version: int
    integrity_check: str
    required_table_count: int
    foreign_key_violations: int
    failure_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _reject_reparse_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    for component in reversed((absolute, *absolute.parents)):
        try:
            metadata = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(metadata.st_mode) or bool(
            getattr(metadata, "st_file_attributes", 0) & 0x400
        ):
            raise BackupUpdateError("untrusted_recovery_path")


def find_verified_backup(scheduler: Any, backup_id: str) -> tuple[dict[str, Any], Path]:
    if not isinstance(backup_id, str) or not _BACKUP_ID_PATTERN.fullmatch(backup_id):
        raise BackupUpdateError("backup_id_invalid")
    try:
        manifests = scheduler._verified_manifests(scheduler.primary_destination)
    except Exception as error:
        raise BackupUpdateError("backup_inventory_unavailable") from error
    manifest = next((item for item in manifests if item.get("backup_id") == backup_id), None)
    if manifest is None:
        raise FileNotFoundError("verified backup was not found")
    archive_name = manifest.get("archive_name")
    if archive_name != backup_id + ".glafira":
        raise BackupUpdateError("backup_manifest_invalid")
    archive = scheduler.primary_destination / archive_name
    _reject_reparse_components(archive)
    if archive.is_symlink() or not archive.is_file():
        raise BackupUpdateError("backup_archive_unavailable")
    return manifest, archive




_MAX_STAGED_ARCHIVE_BYTES = 8 * 1024 * 1024 * 1024
_MAX_STAGED_STATE_BYTES = 64 * 1024 * 1024
_MAX_STAGED_STATE_FILE_BYTES = 8 * 1024 * 1024
_MAX_STAGED_MANIFEST_BYTES = 64 * 1024
_STAGE_RESERVE_BYTES = 32 * 1024 * 1024


def _copy_staged_regular_file(source: Path, destination: Path, *, max_bytes: int) -> int:
    _reject_reparse_components(source)
    try:
        before = source.lstat()
    except OSError as error:
        raise BackupUpdateError("staged_source_unavailable") from error
    if (
        not stat.S_ISREG(before.st_mode)
        or stat.S_ISLNK(before.st_mode)
        or bool(getattr(before, "st_file_attributes", 0) & 0x400)
        or before.st_size < 0
        or before.st_size > max_bytes
    ):
        raise BackupUpdateError("staged_source_untrusted")
    destination.parent.mkdir(parents=True, exist_ok=True)
    _reject_reparse_components(destination.parent)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = -1
    output_descriptor = -1
    try:
        descriptor = os.open(source, flags)
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or opened.st_size != before.st_size:
            raise BackupUpdateError("staged_source_changed")
        if bool(getattr(opened, "st_file_attributes", 0) & 0x400):
            raise BackupUpdateError("staged_source_untrusted")
        output_descriptor = os.open(
            destination,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0),
            0o600,
        )
        copied = 0
        with os.fdopen(descriptor, "rb", closefd=True) as incoming:
            descriptor = -1
            with os.fdopen(output_descriptor, "wb", closefd=True) as outgoing:
                output_descriptor = -1
                while True:
                    chunk = incoming.read(64 * 1024)
                    if not chunk:
                        break
                    copied += len(chunk)
                    if copied > max_bytes or copied > before.st_size:
                        raise BackupUpdateError("staged_source_too_large")
                    outgoing.write(chunk)
                outgoing.flush()
                os.fsync(outgoing.fileno())
        after = source.lstat()
        if copied != before.st_size or (
            after.st_size != before.st_size
            or after.st_mtime_ns != before.st_mtime_ns
            or stat.S_ISLNK(after.st_mode)
            or bool(getattr(after, "st_file_attributes", 0) & 0x400)
        ):
            raise BackupUpdateError("staged_source_changed")
        return copied
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if output_descriptor >= 0:
            os.close(output_descriptor)


def _read_staged_regular_file(source: Path, *, max_bytes: int) -> bytes:
    _reject_reparse_components(source)
    try:
        before = source.lstat()
    except OSError as error:
        raise BackupUpdateError("staged_source_unavailable") from error
    if (
        not stat.S_ISREG(before.st_mode)
        or stat.S_ISLNK(before.st_mode)
        or before.st_nlink != 1
        or bool(getattr(before, "st_file_attributes", 0) & 0x400)
        or before.st_size < 0
        or before.st_size > max_bytes
    ):
        raise BackupUpdateError("staged_source_untrusted")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = -1
    try:
        descriptor = os.open(source, flags)
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_size != before.st_size
            or opened.st_nlink != 1
            or bool(getattr(opened, "st_file_attributes", 0) & 0x400)
        ):
            raise BackupUpdateError("staged_source_changed")
        with os.fdopen(descriptor, "rb", closefd=True) as stream:
            descriptor = -1
            content = stream.read(max_bytes + 1)
        after = source.lstat()
        if (
            len(content) != before.st_size
            or len(content) > max_bytes
            or after.st_size != before.st_size
            or after.st_mtime_ns != before.st_mtime_ns
            or stat.S_ISLNK(after.st_mode)
            or bool(getattr(after, "st_file_attributes", 0) & 0x400)
        ):
            raise BackupUpdateError("staged_source_changed")
        return content
    except BackupUpdateError:
        raise
    except OSError as error:
        raise BackupUpdateError("staged_source_unavailable") from error
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _copy_staged_security_state(source_data_dir: Path, destination_data_dir: Path) -> int:
    """Copy only the recovery key blob and stable Core instance identity."""
    source = source_data_dir / "security"
    _reject_reparse_components(source)
    if source.is_symlink() or not source.is_dir():
        raise BackupUpdateError("staged_state_unavailable")
    destination = destination_data_dir / "security"
    destination.mkdir(mode=0o700, exist_ok=False)
    total = 0
    for name, limit in (
        ("backup-recovery-key.dpapi", _MAX_STAGED_STATE_FILE_BYTES),
        ("core-instance-id", 64),
    ):
        item = source / name
        if not os.path.lexists(item):
            continue
        total += _copy_staged_regular_file(item, destination / name, max_bytes=limit)
        if total > _MAX_STAGED_STATE_BYTES:
            raise BackupUpdateError("staged_state_too_large")
    return total


def _copy_staged_bridge_state(source_data_dir: Path, destination_data_dir: Path) -> int:
    """Recreate only the active Bridge TLS pair through the EFS-protected store."""
    source_root = source_data_dir / "bridge-tls"
    if not os.path.lexists(source_root):
        return 0
    _reject_reparse_components(source_root)
    if source_root.is_symlink() or not source_root.is_dir():
        raise BackupUpdateError("staged_state_untrusted")

    from .bridge_certificates import BridgeCertificateStore

    try:
        source_store = BridgeCertificateStore(source_data_dir)
        configuration = source_store.active_configuration()
        if configuration is None:
            return 0
        source_pair = source_store.active_pair()
    except Exception as error:
        raise BackupUpdateError("bridge_tls_state_invalid") from error

    target_store = BridgeCertificateStore(destination_data_dir)
    if configuration["generation"] is None:
        try:
            target_store.disable()
            if target_store.active_configuration() != configuration:
                raise BackupUpdateError("bridge_tls_manifest_mismatch")
        except BackupUpdateError:
            raise
        except Exception as error:
            raise BackupUpdateError("bridge_tls_state_invalid") from error
        return 0

    if source_pair is None:
        raise BackupUpdateError("bridge_tls_active_pair_missing")
    source_certificate, source_private_key = source_pair
    try:
        certificate_pem = _read_staged_regular_file(
            source_certificate, max_bytes=256 * 1024
        )
        private_key_pem = _read_staged_regular_file(
            source_private_key, max_bytes=256 * 1024
        )
        staged = target_store.stage(
            certificate_pem, private_key_pem, configuration["bind_host"]
        )
        target_store.activate(
            staged.generation,
            configuration["bind_host"],
            configuration["bind_port"],
        )
        restored_configuration = target_store.active_configuration()
        if (
            restored_configuration is None
            or restored_configuration["generation"] != staged.generation
            or restored_configuration["bind_host"] != configuration["bind_host"]
            or restored_configuration["bind_port"] != configuration["bind_port"]
            or target_store.active_pair() is None
        ):
            raise BackupUpdateError("bridge_tls_restore_verification_failed")
    except BackupUpdateError:
        raise
    except Exception as error:
        raise BackupUpdateError("bridge_tls_key_protection_failed") from error
    return len(certificate_pem) + len(private_key_pem)


def stage_verified_backup_generation(
    scheduler: Any,
    backup_id: str,
    recovery_key: str,
    data_dir: str | Path,
) -> dict[str, Any]:
    """Serialize staging against backup creation and retention pruning."""
    run_lock = getattr(scheduler, "_run_lock", None)
    if run_lock is None or not run_lock.acquire(blocking=False):
        raise BackupUpdateError("backup_busy")
    try:
        return _stage_verified_backup_generation_locked(
            scheduler, backup_id, recovery_key, data_dir
        )
    finally:
        run_lock.release()


def _stage_verified_backup_generation_locked(
    scheduler: Any,
    backup_id: str,
    recovery_key: str,
    data_dir: str | Path,
) -> dict[str, Any]:
    """Materialize one verified pre-update backup into an isolated opaque generation."""

    if not isinstance(backup_id, str) or not _BACKUP_ID_PATTERN.fullmatch(backup_id):
        raise BackupUpdateError("backup_id_invalid")
    if not isinstance(recovery_key, str) or not recovery_key:
        raise BackupUpdateError("recovery_key_unavailable")
    manifest, archive = find_verified_backup(scheduler, backup_id)
    if manifest.get("kind") != "pre_update" or manifest.get("verified") is not True:
        raise BackupUpdateError("pre_update_snapshot_not_verified")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise BackupUpdateError("schema_version_mismatch")
    require_verified_pre_update_drill(
        data_dir, backup_id, str(manifest.get("created_at", ""))
    )

    root = Path(data_dir)
    if not root.is_absolute():
        raise BackupUpdateError("active_data_directory_invalid")
    _reject_reparse_components(root)
    if root.is_symlink() or not root.is_dir():
        raise BackupUpdateError("active_data_directory_untrusted")
    parent = root.parent / (root.name + "-generations")
    _reject_reparse_components(parent)
    parent.mkdir(parents=True, exist_ok=True)
    _reject_reparse_components(parent)
    if parent.is_symlink() or not parent.is_dir():
        raise BackupUpdateError("generation_parent_untrusted")
    resolved_root = root.resolve()
    resolved_parent = parent.resolve()
    if resolved_parent == resolved_root or resolved_root in resolved_parent.parents:
        raise BackupUpdateError("generation_parent_overlaps_active_data")

    manifest_path = archive.with_name(backup_id + ".manifest.json")
    _reject_reparse_components(manifest_path)
    try:
        archive_size = archive.stat().st_size
        manifest_size = manifest_path.stat().st_size
        plaintext_size = manifest.get("plaintext_size_bytes")
    except OSError as error:
        raise BackupUpdateError("verified_backup_unavailable") from error
    if (
        archive_size <= 0
        or archive_size > _MAX_STAGED_ARCHIVE_BYTES
        or manifest_size <= 0
        or manifest_size > _MAX_STAGED_MANIFEST_BYTES
        or manifest.get("archive_size_bytes") != archive_size
        or type(plaintext_size) is not int
        or plaintext_size <= 0
        or plaintext_size > 2**50
    ):
        raise BackupUpdateError("verified_backup_size_invalid")
    if shutil.disk_usage(parent).free < (
        archive_size + manifest_size + plaintext_size + _MAX_STAGED_STATE_BYTES + _STAGE_RESERVE_BYTES
    ):
        raise BackupUpdateError("insufficient_staging_space")

    generation_id = uuid.uuid4().hex
    final_directory = parent / generation_id
    if os.path.lexists(final_directory):
        raise BackupUpdateError("generation_id_collision")
    temporary_directory = Path(
        tempfile.mkdtemp(prefix="." + generation_id + "-", dir=parent)
    )
    try:
        state_bytes = _copy_staged_security_state(root, temporary_directory)
        state_bytes += _copy_staged_bridge_state(root, temporary_directory)

        owner_recovery_marker = root / "owner-recovery-id.dpapi"
        if os.path.lexists(owner_recovery_marker):
            state_bytes += _copy_staged_regular_file(
                owner_recovery_marker,
                temporary_directory / "owner-recovery-id.dpapi",
                max_bytes=_MAX_STAGED_STATE_FILE_BYTES,
            )
        if state_bytes > _MAX_STAGED_STATE_BYTES:
            raise BackupUpdateError("staged_state_too_large")

        backups_directory = temporary_directory / "backups"
        backups_directory.mkdir(mode=0o700)
        staged_archive = backups_directory / (backup_id + ".glafira")
        _copy_staged_regular_file(
            archive,
            staged_archive,
            max_bytes=_MAX_STAGED_ARCHIVE_BYTES,
        )
        staged_manifest = backups_directory / (backup_id + ".manifest.json")
        _copy_staged_regular_file(
            manifest_path,
            staged_manifest,
            max_bytes=_MAX_STAGED_MANIFEST_BYTES,
        )
        try:
            copied_manifest = json.loads(staged_manifest.read_text("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise BackupUpdateError("staged_manifest_invalid") from error
        copied_manifest.pop("authentication", None)
        if copied_manifest != manifest:
            raise BackupUpdateError("staged_manifest_changed")
        expected_archive_hash = manifest.get("archive_sha256")
        if (
            not isinstance(expected_archive_hash, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_archive_hash)
        ):
            raise BackupUpdateError("backup_manifest_invalid")
        digest = hashlib.sha256()
        with staged_archive.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected_archive_hash:
            raise BackupUpdateError("staged_archive_digest_mismatch")

        restored_database = temporary_directory / "mother-core.sqlite3"
        try:
            snapshot = restore_encrypted_backup(staged_archive, restored_database, recovery_key)
        except Exception as error:
            raise BackupUpdateError("staged_restore_archive_invalid") from error
        # Rotate before this staged database can be activated; sequence numbers
        # may be reused by the restored backup and old Bridge cursors must fail closed.
        _rotate_staged_change_feed_generation(restored_database)
        invariants = verify_restored_database(restored_database)
        if snapshot.schema_version != SCHEMA_VERSION:
            raise BackupUpdateError("schema_version_mismatch")
        if snapshot.size_bytes != plaintext_size:
            raise BackupUpdateError("restore_size_mismatch")

        _reject_reparse_components(temporary_directory)
        if temporary_directory.is_symlink() or not temporary_directory.is_dir():
            raise BackupUpdateError("staged_generation_untrusted")
        if os.path.lexists(final_directory):
            raise BackupUpdateError("generation_id_collision")
        os.rename(temporary_directory, final_directory)
        return {
            "status": "staged",
            "generation_id": generation_id,
            "backup_id": backup_id,
            "verified": True,
            "schema_version": int(invariants["schema_version"]),
            "required_table_count": int(invariants["required_table_count"]),
            "database_size_bytes": int(snapshot.size_bytes),
            "archive_size_bytes": int(archive_size),
        }
    except Exception as error:
        try:
            _reject_reparse_components(temporary_directory)
            if os.path.lexists(temporary_directory) and not temporary_directory.is_symlink():
                shutil.rmtree(temporary_directory)
        except Exception as cleanup_error:
            raise BackupUpdateError("staging_cleanup_failed") from cleanup_error
        raise error


def _rotate_staged_change_feed_generation(database_path: Path) -> str:
    """Invalidate source cursors and transient owner proofs before a staged restore starts."""
    connection = sqlite3.connect(database_path, timeout=5.0)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
        ).fetchone()
        if row is None or not isinstance(row[0], str) or not _FEED_GENERATION_PATTERN.fullmatch(row[0]):
            raise BackupUpdateError("change_feed_generation_invalid")
        generation = uuid.uuid4().hex
        if generation == row[0]:
            generation = uuid.uuid4().hex
        updated = connection.execute(
            """UPDATE shared_change_feed_metadata
               SET feed_generation=?, baseline_required=1
               WHERE singleton_id=1""",
            (generation,),
        )
        if updated.rowcount != 1:
            raise BackupUpdateError("change_feed_generation_rotation_failed")
        # A restore must never revive a short-lived proof from the source database.
        connection.execute("DELETE FROM owner_action_proofs")
        connection.commit()
        return generation
    except BackupUpdateError:
        connection.rollback()
        raise
    except sqlite3.Error as error:
        connection.rollback()
        raise BackupUpdateError("change_feed_generation_rotation_failed") from error
    finally:
        connection.close()


def verify_restored_database(path: str | Path) -> dict[str, int | str]:
    database_path = Path(path)
    _reject_reparse_components(database_path)
    if database_path.is_symlink() or not database_path.is_file():
        raise BackupUpdateError("restore_database_unavailable")
    try:
        connection = sqlite3.connect(
            f"file:{database_path.resolve().as_uri().removeprefix('file:')}?mode=ro",
            uri=True,
            timeout=5.0,
        )
    except sqlite3.Error as error:
        raise BackupUpdateError("restore_database_unavailable") from error
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise BackupUpdateError("sqlite_integrity_failed")
        user_version = connection.execute("PRAGMA user_version").fetchone()
        if user_version is None or type(user_version[0]) is not int:
            raise BackupUpdateError("schema_metadata_invalid")
        if user_version[0] != SCHEMA_VERSION:
            raise BackupUpdateError("schema_version_mismatch")
        metadata = connection.execute(
            "SELECT value FROM core_metadata WHERE key = 'schema_version'"
        ).fetchone()
        if metadata is None or str(metadata[0]) != str(SCHEMA_VERSION):
            raise BackupUpdateError("core_schema_metadata_mismatch")
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        if not _REQUIRED_TABLES.issubset(tables):
            raise BackupUpdateError("required_core_tables_missing")
        feed_metadata = connection.execute(
            """SELECT retained_floor_sequence, retained_event_count,
                      retained_payload_bytes, baseline_required, feed_generation
               FROM shared_change_feed_metadata WHERE singleton_id=1"""
        ).fetchone()
        if (
            feed_metadata is None
            or int(feed_metadata[0]) < 1
            or int(feed_metadata[1]) < 0
            or int(feed_metadata[2]) < 0
            or int(feed_metadata[3]) not in (0, 1)
            or not isinstance(feed_metadata[4], str)
            or not _FEED_GENERATION_PATTERN.fullmatch(feed_metadata[4])
        ):
            raise BackupUpdateError("change_feed_metadata_invalid")
        feed_counts = connection.execute(
            """SELECT COUNT(*), COALESCE(SUM(length(CAST(payload_json AS BLOB))), 0)
               FROM shared_change_log"""
        ).fetchone()
        if (
            int(feed_counts[0]) != int(feed_metadata[1])
            or int(feed_counts[1]) != int(feed_metadata[2])
        ):
            raise BackupUpdateError("change_feed_metadata_mismatch")
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise BackupUpdateError("foreign_key_integrity_failed")
        return {
            "integrity_check": "ok",
            "schema_version": SCHEMA_VERSION,
            "required_table_count": len(_REQUIRED_TABLES),
            "foreign_key_violations": 0,
        }
    except sqlite3.Error as error:
        raise BackupUpdateError("restore_invariant_check_failed") from error
    finally:
        connection.close()


def run_restore_drill(
    *,
    archive_path: str | Path,
    backup_id: str,
    kind: str,
    created_at: str,
    recovery_key: str,
    data_dir: str | Path,
) -> RecoveryDrillResult:
    if not _BACKUP_ID_PATTERN.fullmatch(backup_id):
        raise BackupUpdateError("backup_id_invalid")
    if kind not in {"automatic", "manual", "pre_update"}:
        raise BackupUpdateError("backup_kind_invalid")
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        if created.tzinfo is None:
            raise ValueError
    except (AttributeError, TypeError, ValueError) as error:
        raise BackupUpdateError("backup_timestamp_invalid") from error

    archive = Path(archive_path)
    root = Path(data_dir)
    _reject_reparse_components(root)
    _reject_reparse_components(archive)
    if archive.is_symlink() or not archive.is_file():
        raise BackupUpdateError("backup_archive_unavailable")
    archive_size = archive.stat().st_size
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(
            prefix="glafira-restore-drill-", dir=root
        ) as temporary_directory:
            restored_path = Path(temporary_directory) / "restored.sqlite3"
            snapshot: SQLiteSnapshot = restore_encrypted_backup(
                archive, restored_path, recovery_key
            )
            invariants = verify_restored_database(restored_path)
            if snapshot.schema_version != SCHEMA_VERSION:
                raise BackupUpdateError("schema_version_mismatch")
    except BackupUpdateError:
        raise
    except (OSError, ValueError, sqlite3.Error) as error:
        raise BackupUpdateError("restore_verification_failed") from error

    finished = time.monotonic()
    measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )
    age = (datetime.now(timezone.utc) - created.astimezone(timezone.utc)).total_seconds()
    if age < -5:
        raise BackupUpdateError("backup_timestamp_in_future")
    return RecoveryDrillResult(
        metrics_id=uuid.uuid4().hex,
        backup_id=backup_id,
        kind=kind,
        status="verified",
        verified=True,
        created_at=created.astimezone(timezone.utc).isoformat(
            timespec="seconds"
        ).replace("+00:00", "Z"),
        measured_at=measured_at,
        rpo_seconds=round(max(0.0, age), 3),
        rto_seconds=round(max(0.0, finished - started), 3),
        archive_size_bytes=archive_size,
        plaintext_size_bytes=snapshot.size_bytes,
        schema_version=SCHEMA_VERSION,
        integrity_check=str(invariants["integrity_check"]),
        required_table_count=int(invariants["required_table_count"]),
        foreign_key_violations=int(invariants["foreign_key_violations"]),
    )



def require_verified_pre_update_drill(
    data_dir: str | Path, backup_id: str, created_at: str
) -> dict[str, Any]:
    """Require a persisted, current-schema restore drill for this exact checkpoint."""
    if not isinstance(backup_id, str) or not _BACKUP_ID_PATTERN.fullmatch(backup_id):
        raise BackupUpdateError("backup_id_invalid")
    try:
        expected_created = datetime.fromisoformat(
            created_at.replace("Z", "+00:00")
        ).astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError) as error:
        raise BackupUpdateError("backup_timestamp_invalid") from error
    records = load_recovery_metrics(data_dir)
    for record in reversed(records):
        if record.get("backup_id") != backup_id:
            continue
        try:
            recorded_created = datetime.fromisoformat(
                record["created_at"].replace("Z", "+00:00")
            ).astimezone(timezone.utc)
        except (AttributeError, TypeError, ValueError) as error:
            raise BackupUpdateError("recovery_metrics_invalid") from error
        if (
            record.get("kind") != "pre_update"
            or record.get("status") != "verified"
            or record.get("verified") is not True
            or record.get("schema_version") != SCHEMA_VERSION
            or record.get("integrity_check") != "ok"
            or record.get("required_table_count") != len(_REQUIRED_TABLES)
            or record.get("foreign_key_violations") != 0
            or recorded_created != expected_created
        ):
            raise BackupUpdateError("pre_update_restore_drill_not_verified")
        return record
    raise BackupUpdateError("pre_update_restore_drill_required")

def _validate_recovery_record(record: Any) -> dict[str, Any]:
    expected = {
        "metrics_id", "backup_id", "kind", "status", "verified", "created_at",
        "measured_at", "rpo_seconds", "rto_seconds", "archive_size_bytes",
        "plaintext_size_bytes", "schema_version", "integrity_check",
        "required_table_count", "foreign_key_violations", "failure_code",
    }
    if not isinstance(record, dict) or set(record) != expected:
        raise BackupUpdateError("recovery_metrics_invalid")
    if (
        not isinstance(record["metrics_id"], str)
        or not _BACKUP_ID_PATTERN.fullmatch(record["metrics_id"])
        or not isinstance(record["backup_id"], str)
        or not _BACKUP_ID_PATTERN.fullmatch(record["backup_id"])
        or not isinstance(record["kind"], str)
        or record["kind"] not in {"automatic", "manual", "pre_update"}
        or record["status"] != "verified"
        or record["verified"] is not True
        or record["integrity_check"] != "ok"
        or record["failure_code"] is not None
        or type(record["schema_version"]) is not int
        or not 1 <= record["schema_version"] <= SCHEMA_VERSION
        or type(record["required_table_count"]) is not int
        or not 1 <= record["required_table_count"] <= 128
        or type(record["foreign_key_violations"]) is not int
        or record["foreign_key_violations"] != 0
        or any(
            type(record[key]) is not int or not 0 <= record[key] <= 2**50
            for key in ("archive_size_bytes", "plaintext_size_bytes")
        )
        or any(
            isinstance(record[key], bool)
            or not isinstance(record[key], (int, float))
            or not 0 <= record[key] <= 10 * 365 * 24 * 60 * 60
            for key in ("rpo_seconds", "rto_seconds")
        )
    ):
        raise BackupUpdateError("recovery_metrics_invalid")
    for key in ("created_at", "measured_at"):
        value = record[key]
        if not isinstance(value, str) or len(value) > 40:
            raise BackupUpdateError("recovery_metrics_invalid")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise BackupUpdateError("recovery_metrics_invalid") from error
        if parsed.tzinfo is None:
            raise BackupUpdateError("recovery_metrics_invalid")
    return record


def load_recovery_metrics(data_dir: str | Path) -> list[dict[str, Any]]:
    path = Path(data_dir) / "security" / "recovery-metrics.json"
    _reject_reparse_components(path)
    if not path.exists():
        return []
    if path.is_symlink() or not path.is_file():
        raise BackupUpdateError("recovery_metrics_untrusted")
    with path.open("rb") as stream:
        raw = stream.read(_MAX_METRICS_BYTES + 1)
    if len(raw) > _MAX_METRICS_BYTES:
        raise BackupUpdateError("recovery_metrics_too_large")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BackupUpdateError("recovery_metrics_invalid") from error
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != _METRICS_VERSION
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > _MAX_METRICS_RECORDS
    ):
        raise BackupUpdateError("recovery_metrics_invalid")
    return [_validate_recovery_record(record) for record in payload["records"]]


def persist_recovery_metrics(
    data_dir: str | Path, result: RecoveryDrillResult
) -> None:
    with _METRICS_WRITE_LOCK:
        root = Path(data_dir)
        security_dir = root / "security"
        security_dir.mkdir(parents=True, exist_ok=True)
        path = security_dir / "recovery-metrics.json"
        _reject_reparse_components(path)
        records = load_recovery_metrics(root)
        records.append(result.to_dict())
        records = records[-_MAX_METRICS_RECORDS:]
        payload = json.dumps(
            {"schema_version": _METRICS_VERSION, "records": records},
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        if len(payload) > _MAX_METRICS_BYTES:
            raise BackupUpdateError("recovery_metrics_too_large")
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".recovery-metrics-", suffix=".tmp", dir=security_dir
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            try:
                directory_fd = os.open(security_dir, os.O_RDONLY)
            except OSError:
                directory_fd = None
            if directory_fd is not None:
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        finally:
            temporary.unlink(missing_ok=True)
