"""Restart-safe scheduled encrypted backups for the Windows Core Lite profile."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .backup_key_store import BackupRecoveryKeyStore, RecoveryKeyStoreError
from .backup_retention import SnapshotRecord, plan_snapshot_retention
from .encrypted_backup import create_encrypted_backup, restore_encrypted_backup

_CATALOG_VERSION = 1
_STATUS_VERSION = 1
_MAX_CATALOG_BYTES = 1024 * 1024
_ARCHIVE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.glafira\.enc$")
_SNAPSHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_RETRY_DELAYS_SECONDS = (300, 900, 3600)


class BackupScheduler:
    """Own one UTC daily schedule and a non-secret durable backup catalog."""

    def __init__(
        self,
        database_path: str | Path,
        data_dir: str | Path,
        key_store: BackupRecoveryKeyStore,
        *,
        daily_utc_hour: int = 2,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        backup_factory: Callable = create_encrypted_backup,
        restore_factory: Callable = restore_encrypted_backup,
        poll_interval_seconds: float = 30.0,
    ) -> None:
        if type(daily_utc_hour) is not int or not 0 <= daily_utc_hour <= 23:
            raise ValueError("daily_utc_hour must be between 0 and 23")
        if poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be positive")
        self.database_path = Path(database_path).expanduser().absolute()
        self.data_dir = Path(data_dir).expanduser().absolute()
        self.backup_dir = self.data_dir / "backups"
        self.catalog_path = self.backup_dir / "backup-catalog.json"
        self.status_path = self.backup_dir / "backup-status.json"
        self.key_store = key_store
        self.daily_utc_hour = daily_utc_hour
        self.clock = clock
        self.backup_factory = backup_factory
        self.restore_factory = restore_factory
        self.poll_interval_seconds = poll_interval_seconds
        self._run_lock = threading.Lock()
        self._lifecycle_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start one daemon worker; repeated calls never create duplicate threads."""
        with self._lifecycle_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name="glafira-core-backup-scheduler",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout_seconds: float = 10.0) -> None:
        with self._lifecycle_lock:
            thread = self._thread
            if thread is None:
                return
            self._stop_event.set()
        thread.join(timeout_seconds)
        if thread.is_alive():
            raise TimeoutError("Core Lite backup scheduler did not stop cleanly")
        with self._lifecycle_lock:
            if self._thread is thread:
                self._thread = None

    def status(self) -> dict:
        """Return only persisted non-secret scheduler health fields."""
        try:
            self._ensure_backup_directory()
            if not self.status_path.exists():
                return self._default_status()
            raw = self.status_path.read_bytes()
            if len(raw) > 64 * 1024:
                raise ValueError("status_size")
            value = json.loads(raw.decode("utf-8"))
            if not isinstance(value, dict) or value.get("format_version") != _STATUS_VERSION:
                raise ValueError("status_format")
            return {
                key: value.get(key)
                for key in (
                    "state", "last_attempt_at", "last_success_at",
                    "last_failure_at", "last_error_code", "last_success_window",
                    "attempts_for_window", "next_retry_at", "automatic_count",
                    "manual_review_count", "protected_recovery_point_id",
                )
            } | {"format_version": _STATUS_VERSION}
        except Exception:
            return {
                "format_version": _STATUS_VERSION,
                "state": "status_unavailable",
                "last_error_code": "backup_status_unavailable",
            }

    def run_due(self, now: datetime | None = None) -> dict:
        """Run the due daily window once; safe to call repeatedly from tests or startup."""
        if not self._run_lock.acquire(blocking=False):
            return {"state": "already_running"}
        try:
            current = now or self.clock()
            if current.tzinfo is None or current.utcoffset() is None:
                raise ValueError("scheduler clock must return an aware datetime")
            current = current.astimezone(timezone.utc)
            window = self._scheduled_window(current)
            window_id = window.strftime("%Y%m%dT%H%M%SZ")
            status = self._read_status()
            if status.get("last_success_window") == window_id:
                return {"state": "already_complete", "window": window_id}
            if status.get("attempt_window") == window_id:
                retry_at = self._parse_time(status.get("next_retry_at"))
                if retry_at is not None and current < retry_at:
                    return {"state": "retry_wait", "next_retry_at": status["next_retry_at"]}
                attempts = int(status.get("attempts_for_window", 0))
                if attempts >= len(_RETRY_DELAYS_SECONDS) + 1:
                    self._set_status(
                        status,
                        state="retry_exhausted",
                        last_error_code=status.get("last_error_code") or "backup_failed",
                    )
                    return {"state": "retry_exhausted", "window": window_id}
            else:
                attempts = 0

            try:
                recovery_key = self.key_store.load_current_key()
            except (OSError, RecoveryKeyStoreError):
                self._set_status(
                    status,
                    state="blocked_key_unavailable",
                    last_attempt_at=self._iso(current),
                    last_error_code="recovery_key_unavailable",
                    attempt_window=window_id,
                    next_retry_at=None,
                )
                return {"state": "blocked_key_unavailable", "window": window_id}
            if not recovery_key:
                self._set_status(
                    status,
                    state="blocked_key_not_configured",
                    last_attempt_at=self._iso(current),
                    last_error_code="recovery_key_not_configured",
                    attempt_window=window_id,
                    next_retry_at=None,
                )
                return {"state": "blocked_key_not_configured", "window": window_id}

            attempts += 1
            status.update({
                "state": "running",
                "last_attempt_at": self._iso(current),
                "attempt_window": window_id,
                "attempts_for_window": attempts,
                "next_retry_at": None,
                "last_error_code": None,
            })
            self._write_status(status)
            try:
                self._ensure_backup_directory()
                self._preflight_destination()
                records = self._read_catalog()
                existing = next(
                    (
                        record for record in records
                        if record.get("window_id") == window_id
                        and record.get("verified") is True
                    ),
                    None,
                )
                if existing is None:
                    snapshot_id = f"auto-{window_id}-a{attempts}"
                    archive_name = snapshot_id + ".glafira.enc"
                    archive_path = self._archive_path(archive_name)
                    if not archive_path.exists():
                        self.backup_factory(self.database_path, archive_path, recovery_key)
                    if archive_path.is_symlink() or not archive_path.is_file():
                        raise ValueError("archive_verification_failed")
                    with tempfile.TemporaryDirectory(prefix="glafira-scheduled-restore-") as temp_dir:
                        restored_path = Path(temp_dir) / "verified.sqlite3"
                        restored = self.restore_factory(archive_path, restored_path, recovery_key)
                        if not restored_path.is_file() or restored.size_bytes <= 0:
                            raise ValueError("archive_verification_failed")
                    record = {
                        "snapshot_id": snapshot_id,
                        "window_id": window_id,
                        "archive_name": archive_name,
                        "created_at_epoch_seconds": int(current.timestamp()),
                        "kind": "automatic",
                        "verified": True,
                        "size_bytes": archive_path.stat().st_size,
                    }
                    records.append(record)
                    self._write_catalog(records)

                retained_records, plan = self._apply_retention(records)
                self._write_catalog(retained_records)
                automatic_count = sum(
                    1 for record in retained_records
                    if record.get("kind") == "automatic" and record.get("verified") is True
                )
                manual_review_count = len(plan.manual_review_candidate_ids)
                success_status = self._read_status()
                self._set_status(
                    success_status,
                    state="success",
                    last_success_at=self._iso(current),
                    last_success_window=window_id,
                    last_failure_at=success_status.get("last_failure_at"),
                    last_error_code=None,
                    attempts_for_window=attempts,
                    next_retry_at=None,
                    automatic_count=automatic_count,
                    manual_review_count=manual_review_count,
                    protected_recovery_point_id=plan.protected_recovery_point_id,
                )
                return {
                    "state": "success",
                    "window": window_id,
                    "automatic_count": automatic_count,
                    "manual_review_count": manual_review_count,
                }
            except Exception as error:
                error_code = self._safe_error_code(error)
                retry_delay = _RETRY_DELAYS_SECONDS[min(attempts - 1, len(_RETRY_DELAYS_SECONDS) - 1)]
                next_retry = current + timedelta(seconds=retry_delay)
                failed_status = self._read_status()
                self._set_status(
                    failed_status,
                    state="retry_wait" if attempts <= len(_RETRY_DELAYS_SECONDS) else "retry_exhausted",
                    last_failure_at=self._iso(current),
                    last_error_code=error_code,
                    attempt_window=window_id,
                    attempts_for_window=attempts,
                    next_retry_at=self._iso(next_retry) if attempts <= len(_RETRY_DELAYS_SECONDS) else None,
                )
                return {"state": "retry_wait" if attempts <= len(_RETRY_DELAYS_SECONDS) else "retry_exhausted",
                        "window": window_id, "error_code": error_code}
        finally:
            self._run_lock.release()

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.run_due()
            except Exception:
                # Never let an unexpected scheduler error terminate the Core process.
                pass
            self._stop_event.wait(self.poll_interval_seconds)

    def _scheduled_window(self, now: datetime) -> datetime:
        today = now.replace(hour=self.daily_utc_hour, minute=0, second=0, microsecond=0)
        return today if now >= today else today - timedelta(days=1)

    def _ensure_backup_directory(self) -> None:
        self._reject_untrusted_components(self.data_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._reject_untrusted_components(self.backup_dir)
        if not self.backup_dir.is_dir():
            raise OSError("backup_directory_unavailable")

    @staticmethod
    def _reject_untrusted_components(path: Path) -> None:
        for component in reversed((path.absolute(), *path.absolute().parents)):
            try:
                metadata = component.lstat()
            except FileNotFoundError:
                continue
            attributes = int(getattr(metadata, "st_file_attributes", 0))
            if stat.S_ISLNK(metadata.st_mode) or attributes & 0x400:
                raise OSError("backup_path_untrusted")

    def _preflight_destination(self) -> None:
        if not self.database_path.is_file():
            raise FileNotFoundError("source_database_missing")
        if not os.access(self.backup_dir, os.W_OK):
            raise PermissionError("backup_destination_not_writable")
        required = self.database_path.stat().st_size + 1024 * 1024
        if shutil.disk_usage(self.backup_dir).free < required:
            raise OSError("backup_destination_low_space")

    def _archive_path(self, archive_name: str) -> Path:
        if not _ARCHIVE_NAME_RE.fullmatch(archive_name):
            raise ValueError("archive_name_invalid")
        path = self.backup_dir / archive_name
        if path.parent != self.backup_dir or path.is_symlink():
            raise OSError("backup_archive_path_untrusted")
        return path

    def _read_catalog(self) -> list[dict]:
        if not self.catalog_path.exists():
            return []
        if self.catalog_path.is_symlink() or not self.catalog_path.is_file():
            raise OSError("backup_catalog_untrusted")
        raw = self.catalog_path.read_bytes()
        if len(raw) > _MAX_CATALOG_BYTES:
            raise ValueError("backup_catalog_too_large")
        payload = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.get("format_version") != _CATALOG_VERSION
            or not isinstance(payload.get("snapshots"), list)
        ):
            raise ValueError("backup_catalog_invalid")
        records: list[dict] = []
        for record in payload["snapshots"]:
            if not isinstance(record, dict):
                raise ValueError("backup_catalog_invalid")
            snapshot_id = record.get("snapshot_id")
            archive_name = record.get("archive_name")
            if (
                not isinstance(snapshot_id, str) or not _SNAPSHOT_ID_RE.fullmatch(snapshot_id)
                or not isinstance(archive_name, str) or not _ARCHIVE_NAME_RE.fullmatch(archive_name)
                or record.get("kind") not in {"automatic", "manual"}
                or type(record.get("verified")) is not bool
                or type(record.get("created_at_epoch_seconds")) is not int
                or type(record.get("size_bytes")) is not int
                or record["size_bytes"] < 0
            ):
                raise ValueError("backup_catalog_invalid")
            records.append(record)
        if len({record["snapshot_id"] for record in records}) != len(records):
            raise ValueError("backup_catalog_duplicate_ids")
        return records

    def _write_catalog(self, records: list[dict]) -> None:
        self._atomic_write(
            self.catalog_path,
            json.dumps(
                {"format_version": _CATALOG_VERSION, "snapshots": records},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
            ".backup-catalog-",
        )

    def _apply_retention(self, records: list[dict]) -> tuple[list[dict], object]:
        snapshots = [
            SnapshotRecord(
                snapshot_id=record["snapshot_id"],
                created_at_epoch_seconds=record["created_at_epoch_seconds"],
                kind=record["kind"],
                verified=record["verified"],
                size_bytes=record["size_bytes"],
            )
            for record in records
        ]
        plan = plan_snapshot_retention(snapshots)
        delete_ids = set(plan.automatic_delete_candidate_ids)
        retained: list[dict] = []
        for record in records:
            if record["snapshot_id"] not in delete_ids:
                retained.append(record)
                continue
            archive_path = self._archive_path(record["archive_name"])
            if archive_path.exists():
                if archive_path.is_symlink() or not archive_path.is_file():
                    raise OSError("backup_archive_path_untrusted")
                archive_path.unlink()
        return retained, plan

    def _read_status(self) -> dict:
        if not self.status_path.exists():
            return self._default_status()
        if self.status_path.is_symlink() or not self.status_path.is_file():
            raise OSError("backup_status_untrusted")
        raw = self.status_path.read_bytes()
        if len(raw) > 64 * 1024:
            raise ValueError("backup_status_too_large")
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict) or value.get("format_version") != _STATUS_VERSION:
            raise ValueError("backup_status_invalid")
        return value

    def _set_status(self, status: dict, **updates) -> None:
        status.update(updates)
        status["format_version"] = _STATUS_VERSION
        self._write_status(status)

    def _write_status(self, status: dict) -> None:
        allowed = {
            "format_version", "state", "last_attempt_at", "last_success_at",
            "last_failure_at", "last_error_code", "last_success_window",
            "attempt_window", "attempts_for_window", "next_retry_at",
            "automatic_count", "manual_review_count", "protected_recovery_point_id",
        }
        safe = {key: value for key, value in status.items() if key in allowed}
        self._atomic_write(
            self.status_path,
            json.dumps(safe, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            ".backup-status-",
        )

    def _atomic_write(self, path: Path, payload: bytes, prefix: str) -> None:
        self._ensure_backup_directory()
        if path.is_symlink():
            raise OSError("backup_metadata_path_untrusted")
        descriptor, temporary_name = tempfile.mkstemp(prefix=prefix, suffix=".tmp", dir=self.backup_dir)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(payload)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def _default_status(self) -> dict:
        return {
            "format_version": _STATUS_VERSION,
            "state": "idle",
            "last_attempt_at": None,
            "last_success_at": None,
            "last_failure_at": None,
            "last_error_code": None,
            "last_success_window": None,
            "attempt_window": None,
            "attempts_for_window": 0,
            "next_retry_at": None,
            "automatic_count": 0,
            "manual_review_count": 0,
            "protected_recovery_point_id": None,
        }

    @staticmethod
    def _safe_error_code(error: Exception) -> str:
        if isinstance(error, RecoveryKeyStoreError):
            return "recovery_key_unavailable"
        if isinstance(error, FileNotFoundError):
            return "source_database_missing"
        if isinstance(error, PermissionError):
            return "backup_destination_not_writable"
        if isinstance(error, ValueError):
            return "archive_verification_failed"
        if isinstance(error, OSError):
            return "backup_io_error"
        return "backup_failed"

    @staticmethod
    def _parse_time(value: object) -> datetime | None:
        if not isinstance(value, str):
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.astimezone(timezone.utc)
        except ValueError:
            return None

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
