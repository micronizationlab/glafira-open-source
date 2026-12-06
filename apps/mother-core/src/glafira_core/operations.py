"""Durable Stage 1 operation journal. Not exposed over HTTP before authentication."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from .database import Database

MAX_OPERATION_PAYLOAD_BYTES = 64 * 1024
IDEMPOTENCY_HORIZON_DAYS = 90
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class OperationConflict(RuntimeError):
    """An operation or idempotency key was reused with different content."""


class OperationNotFound(LookupError):
    """An operation identifier is unknown."""


class OperationNotReplayable(RuntimeError):
    """An operation is terminal or expired."""


@dataclass(frozen=True, slots=True)
class OperationRecord:
    operation_id: str
    idempotency_key: str
    owner_id: str
    device_id: str
    session_id: str
    domain: str
    aggregate_id: str
    operation_type: str
    schema_version: int
    payload: dict[str, Any]
    payload_sha256: str
    base_version: int | None
    status: str
    result: dict[str, Any] | None
    failure_code: str | None
    created_at: str
    expires_at: str
    committed_at: str | None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _identifier(value: str, field: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"{field} must be a safe identifier of at most 128 characters")
    return value


def _validate_json(value: Any) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return
    if isinstance(value, list):
        for item in value:
            _validate_json(item)
        return
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("JSON object keys must be strings")
        for item in value.values():
            _validate_json(item)
        return
    raise ValueError("value is not representable as JSON")


def _json(value: Mapping[str, Any]) -> str:
    if not isinstance(value, Mapping):
        raise ValueError("value must be a JSON object")
    plain = dict(value)
    _validate_json(plain)
    encoded = json.dumps(
        plain, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    if len(encoded.encode("utf-8")) > MAX_OPERATION_PAYLOAD_BYTES:
        raise ValueError("JSON object exceeds the 64 KiB limit")
    return encoded


def _record(row: sqlite3.Row) -> OperationRecord:
    return OperationRecord(
        operation_id=row["operation_id"],
        idempotency_key=row["idempotency_key"],
        owner_id=row["owner_id"],
        device_id=row["device_id"],
        session_id=row["session_id"],
        domain=row["domain"],
        aggregate_id=row["aggregate_id"],
        operation_type=row["operation_type"],
        schema_version=int(row["schema_version"]),
        payload=json.loads(row["payload_json"]),
        payload_sha256=row["payload_sha256"],
        base_version=row["base_version"],
        status=row["status"],
        result=json.loads(row["result_json"]) if row["result_json"] is not None else None,
        failure_code=row["failure_code"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        committed_at=row["committed_at"],
    )


class OperationJournal:
    """SQLite-backed journal; domain effects and durable receipt share one transaction."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def record(
        self, *, operation_id: str, idempotency_key: str, owner_id: str, device_id: str,
        session_id: str, domain: str, aggregate_id: str, operation_type: str,
        schema_version: int, payload: Mapping[str, Any], base_version: int | None = None,
    ) -> OperationRecord:
        fields = {
            key: _identifier(value, key)
            for key, value in {
                "operation_id": operation_id, "idempotency_key": idempotency_key,
                "owner_id": owner_id, "device_id": device_id, "session_id": session_id,
                "domain": domain, "aggregate_id": aggregate_id, "operation_type": operation_type,
            }.items()
        }
        if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
            raise ValueError("schema_version must be a positive integer")
        if base_version is not None and (
            isinstance(base_version, bool) or not isinstance(base_version, int) or base_version < 0
        ):
            raise ValueError("base_version must be a non-negative integer or None")

        payload_json = _json(payload)
        payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        fingerprint_data = {\n            key: value for key, value in fields.items()\n            if key not in {"operation_id", "session_id"}\n        }
        fingerprint_data.update(
            schema_version=schema_version, payload=json.loads(payload_json), base_version=base_version
        )
        fingerprint = hashlib.sha256(_json(fingerprint_data).encode("utf-8")).hexdigest()
        now = _now()
        created_at = _stamp(now)
        expires_at = _stamp(now + timedelta(days=IDEMPOTENCY_HORIZON_DAYS))

        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM operation_log WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                if existing["request_fingerprint"] != fingerprint:
                    raise OperationConflict("idempotency key reused with different content")
                return _record(existing)
            if connection.execute(
                "SELECT 1 FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone():
                raise OperationConflict("operation_id is already assigned")

            connection.execute(
                """INSERT INTO operation_log(
                    operation_id, idempotency_key, request_fingerprint, owner_id, device_id,
                    session_id, domain, aggregate_id, operation_type, schema_version,
                    payload_json, payload_sha256, base_version, status, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
                (
                    fields["operation_id"], fields["idempotency_key"], fingerprint,
                    fields["owner_id"], fields["device_id"], fields["session_id"],
                    fields["domain"], fields["aggregate_id"], fields["operation_type"],
                    schema_version, payload_json, payload_hash, base_version, created_at, expires_at,
                ),
            )
            row = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            return _record(row)

    def get(self, operation_id: str) -> OperationRecord:
        operation_id = _identifier(operation_id, "operation_id")
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
        if row is None:
            raise OperationNotFound(operation_id)
        return _record(row)

    def apply(
        self,
        operation_id: str,
        handler: Callable[[sqlite3.Connection, OperationRecord], Mapping[str, Any]],
    ) -> OperationRecord:
        """Apply domain writes and the durable receipt atomically."""
        operation_id = _identifier(operation_id, "operation_id")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            if row is None:
                raise OperationNotFound(operation_id)
            operation = _record(row)
            if operation.status == "applied":
                return operation
            if operation.status != "pending":
                raise OperationNotReplayable(f"operation is terminal: {operation.status}")
            if _now() >= datetime.fromisoformat(operation.expires_at.replace("Z", "+00:00")):
                connection.execute(
                    "UPDATE operation_log SET status='expired', failure_code='idempotency_expired' WHERE operation_id=?",
                    (operation_id,),
                )
                expired = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
                ).fetchone()
                return _record(expired)

            result_json = _json(handler(connection, operation))
            committed_at = _stamp(_now())
            connection.execute(
                """UPDATE operation_log SET status='applied', result_json=?, committed_at=?
                   WHERE operation_id=? AND status='pending'""",
                (result_json, committed_at, operation_id),
            )
            updated = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            return _record(updated)

    def quarantine(self, operation_id: str, failure_code: str) -> OperationRecord:
        operation_id = _identifier(operation_id, "operation_id")
        failure_code = _identifier(failure_code, "failure_code")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT status FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            if row is None:
                raise OperationNotFound(operation_id)
            if row["status"] != "pending":
                raise OperationNotReplayable(f"operation is terminal: {row['status']}")
            connection.execute(
                "UPDATE operation_log SET status='quarantined', failure_code=? WHERE operation_id=?",
                (failure_code, operation_id),
            )
            updated = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            return _record(updated)

    @staticmethod
    def add_tombstone(
        connection: sqlite3.Connection, *, domain: str, aggregate_id: str, operation_id: str
    ) -> None:
        """Call inside the apply handler's transaction."""
        connection.execute(
            """INSERT INTO operation_tombstones(domain, aggregate_id, operation_id, created_at)
               VALUES (?, ?, ?, ?) ON CONFLICT(domain, aggregate_id) DO NOTHING""",
            (
                _identifier(domain, "domain"), _identifier(aggregate_id, "aggregate_id"),
                _identifier(operation_id, "operation_id"), _stamp(_now()),
            ),
        )

    def is_tombstoned(self, *, domain: str, aggregate_id: str) -> bool:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM operation_tombstones WHERE domain=? AND aggregate_id=?",
                (_identifier(domain, "domain"), _identifier(aggregate_id, "aggregate_id")),
            ).fetchone()
        return row is not None
