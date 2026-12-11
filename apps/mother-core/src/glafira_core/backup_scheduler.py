"""Scheduled encrypted Core Lite backups and conservative local storage governance."""
from __future__ import annotations

import errno
import hashlib
import hmac
import json
import os
import re
import shutil
import stat
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .backup_retention import SnapshotRecord, plan_snapshot_retention
from .encrypted_backup import (
    _decode_recovery_key,
    create_encrypted_backup,
    restore_encrypted_backup,
)

_MANIFEST_VERSION = 1
_MANIFEST_LIMIT = 64 * 1024
_ARCHIVE_NAME = re.compile(r"^(?:automatic|manual|pre-update)-[0-9]{8}-[a-f0-9]{32}\.glbackup$")
_STATE_VERSION = 1


class BackupSchedulerError(RuntimeError):
    """A backup operation failed closed."""


class BackupSchedulerBusyError(BackupSchedulerError):
    """A backup is already running; overlapping work is not allowed."""


@dataclass(frozen=True, slots=True)
class BackupSchedulerConfig:
    automatic_hour: int = 2
    automatic_minute: int = 0
    automatic_retention: int = 14
    manual_retention: int = 5
    minimum_free_bytes: int = 256 * 1024 * 1024
    warning_used_percent: int = 85
    max_total_bytes: int | None = None
    poll_interval_seconds: int = 60
    retry_interval_seconds: int = 3600

    def __post_init__(self) -> None:
        if type(self.automatic_hour) is not int or not 0 <= self.automatic_hour <= 23:
            raise ValueError("automatic_hour must be between 0 and 23")
        if type(self.automatic_minute) is not int or not 0 <= self.automatic_minute <= 59:
            raise ValueError("automatic_minute must be between 0 and 59")
        if type(self.automatic_retention) is not int or not 1 <= self.automatic_retention <= 3650:
            raise ValueError("automatic_retention must be between 1 and 3650")
        if type(self.manual_retention) is not int or not 3 <= self.manual_retention <= 5:
            raise ValueError("manual_retention must be between 3 and 5")
        if type(self.minimum_free_bytes) is not int or self.minimum_free_bytes < 0:
            raise ValueError("minimum_free_bytes must be a non-negative integer")
        if type(self.warning_used_percent) is not int or not 85 <= self.warning_used_percent <= 90:
            raise ValueError("warning_used_percent must be between 85 and 90")
        if self.max_total_bytes is not None and (
            type(self.max_total_bytes) is not int or self.max_total_bytes < 1
        ):
            raise ValueError("max_total_bytes must be a positive integer or None")
        if type(self.poll_interval_seconds) is not int or not 1 <= self.poll_interval_seconds <= 3600:
            raise ValueError("poll_interval_seconds must be between 1 and 3600")
        if type(self.retry_interval_seconds) is not int or not 60 <= self.retry_interval_seconds <= 86400:
            raise ValueError("retry_interval_seconds must be between 60 and 86400")


@dataclass(frozen=True, slots=True)
class BackupEvent:
    status: str
    kind: str
    occurred_at: str
    archive_id: str | None = None
    error_code: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BackupResult:
    success: bool
    kind: str
    archive_id: str | None = None
    archive_path: Path | None = None
    manifest_path: Path | None = None
    error_code: str | None = None
    warnings: tuple[str, ...] = ()


def _utc_stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _canonical_json(value: dict) -> bytes:
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def _manifest_mac_key(recovery_key: str) -> bytes:
    raw = _decode_recovery_key(recovery_key)
    return hmac.new(
        raw, b"GLAFIRA-CORE-LITE-BACKUP-MANIFEST-KEY-v1", hashlib.sha256
    ).digest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _reject_reparse_components(path: Path) -> None:
    absolute = path.absolute()
    for component in reversed((absolute, *absolute.parents)):
        try:
            metadata = component.lstat()
        except FileNotFoundError:
            continue
        attributes = int(getattr(metadata, "st_file_attributes", 0))
        if stat.S_ISLNK(metadata.st_mode) or bool(attributes & 0x400):
            raise BackupSchedulerError("backup_destination_untrusted")


def _atomic_write(path: Path, payload: bytes, *, replace: bool) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            temporary.unlink()
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(directory_fd)
        except OSError:
            pass
        finally:
            os.close(directory_fd)
    except FileExistsError:
        raise
    except OSError as error:
        raise BackupSchedulerError("backup_atomic_write_failed") from error
    finally:
        temporary.unlink(missing_ok=True)


class CoreLiteBackupScheduler:
    """Single-flight scheduler; the recovery key is supplied only for each operation."""

    def __init__(
        self,
        database_path: str | Path,
        data_dir: str | Path,
        recovery_key_provider: Callable[[], str],
        *,
        source_instance_id: str,
        application_version: str = "unreported",
        config: BackupSchedulerConfig | None = None,
        additional_destinations: tuple[str | Path, ...] = (),
        event_sink: Callable[[BackupEvent], None] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not callable(recovery_key_provider):
            raise TypeError("recovery_key_provider must be callable")
        if not isinstance(source_instance_id, str) or not source_instance_id.strip() or len(source_instance_id) > 128:
            raise ValueError("source_instance_id must be a non-empty string of at most 128 characters")
        self.database_path = Path(database_path).expanduser().resolve(strict=True)
        if not self.database_path.is_file():
            raise ValueError("database_path must be a regular SQLite file")
        self.data_dir = Path(data_dir).expanduser().absolute()
        self.backup_dir = self.data_dir / "backups"
        self.security_dir = self.data_dir / "security"
        self.state_path = self.security_dir / "backup-scheduler-state.json"
        self.recovery_key_provider = recovery_key_provider
        if not isinstance(application_version, str) or not application_version.strip() or len(application_version) > 64:
            raise ValueError("application_version must be a non-empty string of at most 64 characters")
        self.source_instance_id = source_instance_id
        self.application_version = application_version
        self.config = config or BackupSchedulerConfig()
        self.additional_destinations = tuple(Path(p).expanduser().absolute() for p in additional_destinations)
        self.event_sink = event_sink
        self.clock = clock or (lambda: datetime.now().astimezone())
        self._run_lock = threading.Lock()
        self._lifecycle_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def _emit(self, event: BackupEvent) -> None:
        if self.event_sink is None:
            return
        try:
            self.event_sink(event)
        except Exception:
            # Diagnostics must never turn a verified backup into a failed backup.
            return

    def _estimated_source_bytes(self) -> int:
        size = self.database_path.stat().st_size
        wal = self.database_path.with_name(self.database_path.name + "-wal")
        if wal.is_file():
            size += wal.stat().st_size
        return size

    def _prepare_destination(
        self, destination: Path, *, create: bool, estimated_bytes: int
    ) -> Path:
        _reject_reparse_components(destination)
        if create:
            destination.mkdir(parents=True, exist_ok=True)
        elif not destination.is_dir():
            raise FileNotFoundError("backup_destination_unavailable")
        _reject_reparse_components(destination)
        if not destination.is_dir():
            raise BackupSchedulerError("backup_destination_unavailable")
        resolved = destination.resolve(strict=True)
        if resolved == self.database_path.parent.resolve(strict=True):
            raise BackupSchedulerError("backup_destination_is_live_database_directory")
        if resolved == self.database_path:
            raise BackupSchedulerError("backup_destination_is_live_database")
        if not os.access(resolved, os.W_OK):
            raise PermissionError("backup_destination_not_writable")
        free = shutil.disk_usage(resolved).free
        if free < estimated_bytes + self.config.minimum_free_bytes:
            raise OSError("backup_destination_insufficient_space")
        descriptor, probe_name = tempfile.mkstemp(prefix=".glafira-backup-probe-", dir=resolved)
        os.close(descriptor)
        Path(probe_name).unlink(missing_ok=True)
        return resolved

    def _write_manifest(self, archive_path: Path, recovery_key: str, metadata, kind: str, archive_id: str, started: datetime) -> Path:
        completed = self.clock()
        manifest = {
            "manifest_version": _MANIFEST_VERSION,
            "archive_id": archive_id,
            "archive_file": archive_path.name,
            "kind": "automatic" if kind == "automatic" else "manual",
            "trigger": kind,
            "source_product": "GLAFIRA Core Lite",
            "source_instance_id": self.source_instance_id,
            "application_version": self.application_version,
            "created_at": _utc_stamp(started),
            "completed_at": _utc_stamp(completed),
            "backup_mode": "full",
            "data_range_start": None,
            "data_range_end": None,
            "schema_version": metadata.schema_version,
            "migration_chain": [],
            "format_version": metadata.format_version,
            "cipher": metadata.cipher,
            "plaintext_size_bytes": metadata.plaintext_size_bytes,
            "archive_size_bytes": metadata.archive_size_bytes,
            "plaintext_sha256": metadata.plaintext_sha256,
            "archive_sha256": _sha256_file(archive_path),
            "object_inventory": [{
                "name": "core.sqlite3",
                "size_bytes": metadata.plaintext_size_bytes,
                "sha256": metadata.plaintext_sha256,
            }],
            "retention_policy": {
                "automatic_limit": self.config.automatic_retention,
                "manual_limit": self.config.manual_retention,
            },
            "storage_location_id": "core-lite-primary",
            "verified": True,
        }
        canonical = _canonical_json(manifest)
        tag = hmac.new(_manifest_mac_key(recovery_key), canonical, hashlib.sha256).hexdigest()
        envelope = _canonical_json({"manifest": manifest, "hmac_sha256": tag})
        if len(envelope) > _MANIFEST_LIMIT:
            raise BackupSchedulerError("backup_manifest_too_large")
        manifest_path = archive_path.with_name(archive_path.name + ".manifest.json")
        _atomic_write(manifest_path, envelope, replace=False)
        return manifest_path

    def _load_manifest(self, manifest_path: Path, recovery_key: str) -> dict:
        _reject_reparse_components(manifest_path)
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise BackupSchedulerError("backup_manifest_untrusted")
        with manifest_path.open("rb") as stream:
            raw = stream.read(_MANIFEST_LIMIT + 1)
        if not raw or len(raw) > _MANIFEST_LIMIT:
            raise BackupSchedulerError("backup_manifest_invalid")
        try:
            envelope = json.loads(raw.decode("ascii"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise BackupSchedulerError("backup_manifest_invalid") from error
        if (
            not isinstance(envelope, dict)
            or set(envelope) != {"manifest", "hmac_sha256"}
            or not isinstance(envelope["manifest"], dict)
            or not isinstance(envelope["hmac_sha256"], str)
        ):
            raise BackupSchedulerError("backup_manifest_invalid")
        manifest = envelope["manifest"]
        if manifest.get("manifest_version") != _MANIFEST_VERSION:
            raise BackupSchedulerError("backup_manifest_version_unsupported")
        expected = hmac.new(
            _manifest_mac_key(recovery_key), _canonical_json(manifest), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, envelope["hmac_sha256"]):
            raise BackupSchedulerError("backup_manifest_authentication_failed")
        archive_name = manifest.get("archive_file")
        if not isinstance(archive_name, str) or not _ARCHIVE_NAME.fullmatch(archive_name):
            raise BackupSchedulerError("backup_manifest_archive_name_invalid")
        archive_path = manifest_path.parent / archive_name
        _reject_reparse_components(archive_path)
        if archive_path.is_symlink() or not archive_path.is_file():
            raise BackupSchedulerError("backup_archive_missing")
        if (
            type(manifest.get("archive_size_bytes")) is not int
            or archive_path.stat().st_size != manifest["archive_size_bytes"]
            or _sha256_file(archive_path) != manifest.get("archive_sha256")
        ):
            raise BackupSchedulerError("backup_archive_hash_mismatch")
        required = {
            "archive_id", "kind", "trigger", "source_product", "source_instance_id",
            "application_version", "created_at", "completed_at", "backup_mode",
            "data_range_start", "data_range_end", "schema_version", "migration_chain",
            "format_version", "cipher", "plaintext_size_bytes", "archive_size_bytes",
            "plaintext_sha256", "archive_sha256", "object_inventory", "retention_policy",
            "storage_location_id", "verified",
        }
        if (
            set(manifest) != required | {"manifest_version", "archive_file"}
            or manifest.get("kind") not in {"automatic", "manual"}
            or manifest.get("trigger") not in {"automatic", "manual", "pre-update"}
            or manifest.get("verified") is not True
            or not isinstance(manifest.get("archive_id"), str)
            or not re.fullmatch(r"[a-f0-9]{32}", manifest.get("archive_id", ""))
            or not isinstance(manifest.get("source_instance_id"), str)
            or not manifest["source_instance_id"].strip()
            or len(manifest["source_instance_id"]) > 128
            or not isinstance(manifest.get("application_version"), str)
            or not manifest["application_version"].strip()
            or manifest.get("backup_mode") != "full"
            or manifest.get("data_range_start") is not None
            or manifest.get("data_range_end") is not None
            or manifest.get("migration_chain") != []
            or not isinstance(manifest.get("object_inventory"), list)
            or len(manifest["object_inventory"]) != 1
            or not isinstance(manifest.get("retention_policy"), dict)
            or manifest.get("storage_location_id") != "core-lite-primary"
            or type(manifest.get("schema_version")) is not int
            or type(manifest.get("format_version")) is not int
            or type(manifest.get("plaintext_size_bytes")) is not int
            or not isinstance(manifest.get("plaintext_sha256"), str)
        ):
            raise BackupSchedulerError("backup_manifest_fields_invalid")
        return manifest

    def verify_backup(self, manifest_path: str | Path, recovery_key: str) -> dict:
        """Authenticate the manifest, archive hash and SQLite restore in isolation."""
        manifest_file = Path(manifest_path).expanduser().absolute()
        manifest = self._load_manifest(manifest_file, recovery_key)
        archive_path = manifest_file.parent / str(manifest["archive_file"])
        with tempfile.TemporaryDirectory(prefix="glafira-backup-verify-") as directory:
            restored = Path(directory) / "verified.sqlite3"
            snapshot = restore_encrypted_backup(archive_path, restored, recovery_key)
            if (
                snapshot.schema_version != manifest["schema_version"]
                or snapshot.sha256 != manifest["plaintext_sha256"]
                or snapshot.size_bytes != manifest["plaintext_size_bytes"]
            ):
                raise BackupSchedulerError("backup_restore_verification_mismatch")
        return manifest

    def _inventory(self, directory: Path, recovery_key: str) -> tuple[SnapshotRecord, ...]:
        records: list[SnapshotRecord] = []
        for manifest_path in sorted(directory.glob("*.glbackup.manifest.json")):
            try:
                manifest = self._load_manifest(manifest_path, recovery_key)
                created = datetime.fromisoformat(
                    str(manifest["created_at"]).replace("Z", "+00:00")
                )
                archive_path = directory / str(manifest["archive_file"])
                records.append(
                    SnapshotRecord(
                        snapshot_id=str(manifest["archive_id"]),
                        created_at_epoch_seconds=int(created.timestamp()),
                        kind=str(manifest["kind"]),
                        verified=True,
                        size_bytes=archive_path.stat().st_size + manifest_path.stat().st_size,
                    )
                )
            except (OSError, ValueError, KeyError, TypeError, BackupSchedulerError):
                # Invalid manifests and archives are never treated as deletion candidates.
                continue
        return tuple(records)

    def _apply_retention(
        self, directory: Path, recovery_key: str, *, confirm_manual_deletion: bool
    ) -> tuple[str, ...]:
        records = self._inventory(directory, recovery_key)
        plan = plan_snapshot_retention(
            records,
            automatic_limit=self.config.automatic_retention,
            manual_limit=self.config.manual_retention,
        )
        warnings = list(plan.warnings)
        if plan.protected_recovery_point_id is None:
            return tuple(dict.fromkeys((*warnings, "no_verified_recovery_point")))
        by_id = {record.snapshot_id: record for record in records}
        candidates = list(plan.automatic_delete_candidate_ids)
        if confirm_manual_deletion:
            candidates.extend(plan.manual_review_candidate_ids)
        elif plan.manual_review_candidate_ids:
            warnings.append("manual_snapshots_require_owner_confirmation")

        total_bytes = sum(record.size_bytes for record in records)
        for snapshot_id in candidates:
            if snapshot_id in by_id:
                total_bytes -= by_id[snapshot_id].size_bytes
        if self.config.max_total_bytes is not None and total_bytes > self.config.max_total_bytes:
            extra = sorted(
                (
                    record for record in records
                    if record.kind == "automatic"
                    and record.snapshot_id != plan.protected_recovery_point_id
                    and record.snapshot_id not in candidates
                ),
                key=lambda record: (record.created_at_epoch_seconds, record.snapshot_id),
            )
            for record in extra:
                if total_bytes <= self.config.max_total_bytes:
                    break
                candidates.append(record.snapshot_id)
                total_bytes -= record.size_bytes
            if total_bytes > self.config.max_total_bytes:
                warnings.append("storage_limit_requires_owner_action")

        deleted = 0
        for snapshot_id in candidates:
            if snapshot_id == plan.protected_recovery_point_id or len(by_id) - deleted <= 1:
                continue
            record = by_id[snapshot_id]
            manifests = [
                path for path in directory.glob("*.glbackup.manifest.json")
                if path.name.endswith(".manifest.json")
            ]
            target_manifest = None
            for candidate in manifests:
                try:
                    value = self._load_manifest(candidate, recovery_key)
                    if value["archive_id"] == snapshot_id:
                        target_manifest = candidate
                        break
                except BackupSchedulerError:
                    continue
            if target_manifest is None:
                continue
            archive = directory / str(self._load_manifest(target_manifest, recovery_key)["archive_file"])
            try:
                archive.unlink()
                target_manifest.unlink()
                deleted += 1
            except OSError:
                warnings.append("retention_cleanup_failed")
        if self.config.max_total_bytes is not None:
            actual_total = sum(
                record.size_bytes
                for record in self._inventory(directory, recovery_key)
            )
            if actual_total > self.config.max_total_bytes:
                warnings.append("storage_limit_requires_owner_action")
        return tuple(dict.fromkeys(warnings))

    def _copy_optional_destination(
        self, source_archive: Path, source_manifest: Path, destination: Path
    ) -> None:
        target = self._prepare_destination(
            destination, create=False, estimated_bytes=source_archive.stat().st_size + source_manifest.stat().st_size
        )
        archive_target = target / source_archive.name
        manifest_target = target / source_manifest.name
        if archive_target.exists() or manifest_target.exists():
            raise FileExistsError("additional_destination_collision")
        created_archive = False
        try:
            for source, target_path in (
                (source_archive, archive_target),
                (source_manifest, manifest_target),
            ):
                descriptor, temporary_name = tempfile.mkstemp(
                    prefix=f".{target_path.name}.", suffix=".copy-tmp", dir=target
                )
                temporary = Path(temporary_name)
                try:
                    with os.fdopen(descriptor, "wb") as output, source.open("rb") as input_stream:
                        shutil.copyfileobj(input_stream, output, length=1024 * 1024)
                        output.flush()
                        os.fsync(output.fileno())
                    os.link(temporary, target_path)
                    temporary.unlink()
                    if target_path == archive_target:
                        created_archive = True
                finally:
                    temporary.unlink(missing_ok=True)
        except Exception:
            if created_archive:
                archive_target.unlink(missing_ok=True)
            raise

    def _storage_warnings(self, directory: Path) -> tuple[str, ...]:
        usage = shutil.disk_usage(directory)
        used_percent = 0 if usage.total <= 0 else int((usage.used * 100) / usage.total)
        warnings: list[str] = []
        if used_percent >= self.config.warning_used_percent:
            warnings.append("storage_warning_threshold_reached")
        if self.config.max_total_bytes is not None:
            total = sum(
                path.stat().st_size
                for pattern in ("*.glbackup", "*.glbackup.manifest.json")
                for path in directory.glob(pattern)
                if path.is_file() and not path.is_symlink()
            )
            if total > self.config.max_total_bytes:
                warnings.append("storage_limit_exceeded")
        return tuple(warnings)

    def run_backup(
        self,
        kind: str = "manual",
        *,
        now: datetime | None = None,
        confirm_manual_deletion: bool = False,
    ) -> BackupResult:
        if kind not in {"automatic", "manual", "pre-update"}:
            raise ValueError("kind must be automatic, manual or pre-update")
        if not self._run_lock.acquire(blocking=False):
            raise BackupSchedulerBusyError("A Core Lite backup is already running")
        started = now or self.clock()
        archive_id = uuid.uuid4().hex
        archive_path: Path | None = None
        manifest_path: Path | None = None
        verified = False
        warnings: list[str] = []
        try:
            try:
                recovery_key = self.recovery_key_provider()
            except Exception as error:
                raise BackupSchedulerError("backup_recovery_key_unavailable") from error
            _decode_recovery_key(recovery_key)
            estimated = self._estimated_source_bytes()
            primary = self._prepare_destination(
                self.backup_dir, create=True, estimated_bytes=estimated
            )
            local_now = started.astimezone()
            archive_name = f"{kind}-{local_now:%Y%m%d}-{archive_id}.glbackup"
            archive_path = primary / archive_name
            metadata = create_encrypted_backup(
                self.database_path, archive_path, recovery_key
            )
            with tempfile.TemporaryDirectory(prefix="glafira-backup-verify-") as directory:
                restored = Path(directory) / "verified.sqlite3"
                snapshot = restore_encrypted_backup(archive_path, restored, recovery_key)
                if (
                    snapshot.schema_version != metadata.schema_version
                    or snapshot.sha256 != metadata.plaintext_sha256
                    or snapshot.size_bytes != metadata.plaintext_size_bytes
                ):
                    raise BackupSchedulerError("backup_restore_verification_mismatch")
            manifest_path = self._write_manifest(
                archive_path, recovery_key, metadata, kind, archive_id, started
            )
            self.verify_backup(manifest_path, recovery_key)
            verified = True
            for optional in self.additional_destinations:
                try:
                    if optional.resolve(strict=True) == primary.resolve(strict=True):
                        continue
                    self._copy_optional_destination(archive_path, manifest_path, optional)
                except Exception:
                    warnings.append("additional_destination_unavailable")
            try:
                warnings.extend(
                    self._apply_retention(
                        primary, recovery_key,
                        confirm_manual_deletion=confirm_manual_deletion,
                    )
                )
            except Exception:
                warnings.append("retention_cleanup_failed")
            try:
                warnings.extend(self._storage_warnings(primary))
            except OSError:
                warnings.append("storage_status_unavailable")
            result = BackupResult(
                True, kind, archive_id, archive_path, manifest_path,
                warnings=tuple(dict.fromkeys(warnings)),
            )
            self._emit(
                BackupEvent(
                    "success", kind, _utc_stamp(self.clock()), archive_id,
                    warnings=result.warnings,
                )
            )
            return result
        except Exception as error:
            if not verified:
                if manifest_path is not None:
                    manifest_path.unlink(missing_ok=True)
                if archive_path is not None:
                    archive_path.unlink(missing_ok=True)
            code = self._error_code(error)
            result = BackupResult(
                False, kind, archive_id, archive_path, manifest_path,
                error_code=code, warnings=tuple(dict.fromkeys(warnings)),
            )
            self._emit(
                BackupEvent("failure", kind, _utc_stamp(self.clock()), archive_id, code)
            )
            return result
        finally:
            self._run_lock.release()

    @staticmethod
    def _error_code(error: Exception) -> str:
        if isinstance(error, PermissionError):
            return "backup_destination_not_writable"
        if isinstance(error, FileNotFoundError):
            return "backup_destination_unavailable"
        message = str(error)
        allowed = {
            "backup_destination_untrusted",
            "backup_destination_is_live_database_directory",
            "backup_destination_is_live_database",
            "backup_destination_insufficient_space",
            "backup_atomic_write_failed",
            "backup_manifest_too_large",
            "backup_manifest_authentication_failed",
            "backup_manifest_version_unsupported",
            "backup_manifest_invalid",
            "backup_manifest_fields_invalid",
            "backup_archive_missing",
            "backup_archive_hash_mismatch",
            "backup_restore_verification_mismatch",
            "backup_recovery_key_unavailable",
        }
        if message in allowed:
            return message
        if isinstance(error, ValueError):
            return "backup_key_or_archive_invalid"
        if isinstance(error, OSError) and (
            error.errno == errno.ENOSPC
            or "insufficient_space" in message
            or "insufficient free space" in message.lower()
        ):
            return "backup_destination_insufficient_space"
        return "backup_failed"

    def _read_state(self) -> dict:
        _reject_reparse_components(self.security_dir)
        if not self.state_path.exists():
            return {"version": _STATE_VERSION, "last_success_local_date": None, "last_attempt_epoch": None}
        if self.state_path.is_symlink() or not self.state_path.is_file():
            raise BackupSchedulerError("scheduler_state_untrusted")
        with self.state_path.open("rb") as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            raise BackupSchedulerError("scheduler_state_invalid")
        try:
            state = json.loads(raw.decode("ascii"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise BackupSchedulerError("scheduler_state_invalid") from error
        if (
            not isinstance(state, dict)
            or set(state) != {"version", "last_success_local_date", "last_attempt_epoch"}
            or type(state["version"]) is not int
            or state["version"] != _STATE_VERSION
            or (
                state["last_success_local_date"] is not None
                and not isinstance(state["last_success_local_date"], str)
            )
            or (
                state["last_attempt_epoch"] is not None
                and type(state["last_attempt_epoch"]) not in {int, float}
            )
        ):
            raise BackupSchedulerError("scheduler_state_invalid")
        return state

    def _write_state(self, state: dict) -> None:
        self.security_dir.mkdir(parents=True, exist_ok=True)
        _reject_reparse_components(self.security_dir)
        payload = _canonical_json(state)
        _atomic_write(self.state_path, payload, replace=True)

    def run_due(self, now: datetime | None = None) -> BackupResult | None:
        current = (now or self.clock()).astimezone()
        state = self._read_state()
        today = current.date().isoformat()
        if current.hour < self.config.automatic_hour or (
            current.hour == self.config.automatic_hour
            and current.minute < self.config.automatic_minute
        ):
            return None
        if state["last_success_local_date"] == today:
            return None
        last_attempt = state["last_attempt_epoch"]
        if last_attempt is not None and current.timestamp() - float(last_attempt) < self.config.retry_interval_seconds:
            return None
        result = self.run_backup("automatic", now=current)
        state["last_attempt_epoch"] = int(current.timestamp())
        if result.success:
            state["last_success_local_date"] = today
        self._write_state(state)
        return result

    def start(self) -> None:
        with self._lifecycle_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop, name="glafira-core-lite-backup", daemon=True
            )
            self._thread.start()

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.config.poll_interval_seconds):
            try:
                self.run_due()
            except BackupSchedulerBusyError:
                continue
            except Exception:
                self._emit(
                    BackupEvent(
                        "failure", "automatic", _utc_stamp(self.clock()),
                        error_code="backup_scheduler_loop_failed",
                    )
                )

    def stop(self, timeout: float = 5.0) -> bool:
        with self._lifecycle_lock:
            self._stop_event.set()
            thread = self._thread
        if thread is None:
            return True
        thread.join(timeout=max(0.0, timeout))
        stopped = not thread.is_alive()
        if stopped:
            with self._lifecycle_lock:
                if self._thread is thread:
                    self._thread = None
        return stopped
