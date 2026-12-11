"""Fail-closed pre-update recovery checks and isolated restore drills."""
from __future__ import annotations

import json
import os
import re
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
