"""Durable Stage 1 operation journal. Not exposed over HTTP before authentication."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from .database import Database
from .operation_schemas import validate_operation_payload

MAX_OPERATION_PAYLOAD_BYTES = 64 * 1024
IDEMPOTENCY_HORIZON_DAYS = 90
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_DEVICE_REFERENCE = re.compile(r"^[A-Za-z0-9_-]{16,80}$")
_DEVICE_SESSION_REFERENCE = re.compile(r"^s_[A-Za-z0-9_-]{24}$")
_OWNER_SCOPE_REFERENCE = re.compile(r"^owner_[A-Za-z0-9_-]{32}$")
_SECRET_KEY_PARTS = (
    "password", "passwd", "secret", "token", "apikey", "privatekey",
    "credential", "authorization", "bearer", "recovery", "mnemonic",
    "seedphrase", "signingkey", "encryptionkey",
)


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
    request_fingerprint: str
    owner_id: str
    device_id: str
    session_id: str
    domain: str
    aggregate_id: str
    operation_type: str
    schema_version: int
    policy_revision: int
    payload: dict[str, Any]
    payload_sha256: str
    base_version: int
    device_sequence: int
    causal_parent_id: str | None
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


def _device_reference(value: str, field: str) -> str:
    pattern = _DEVICE_REFERENCE if field == "device_id" else _DEVICE_SESSION_REFERENCE
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"{field} does not match the trusted-device identity format")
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
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("JSON object keys must be strings")
            normalized = re.sub(r"[^a-z0-9]", "", key.lower())
            if any(part in normalized for part in _SECRET_KEY_PARTS):
                raise ValueError("secret-bearing fields must use protected secret references, not payload values")
            _validate_json(item)
        return
    raise ValueError("value is not representable as JSON")


def _json(value: Mapping[str, Any], *, enforce_payload_limit: bool = True) -> str:
    if not isinstance(value, Mapping):
        raise ValueError("value must be a JSON object")
    plain = dict(value)
    _validate_json(plain)
    encoded = json.dumps(
        plain, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    if enforce_payload_limit and len(encoded.encode("utf-8")) > MAX_OPERATION_PAYLOAD_BYTES:
        raise ValueError("JSON object exceeds the 64 KiB limit")
    return encoded


def _record(row: sqlite3.Row) -> OperationRecord:
    return OperationRecord(
        operation_id=row["operation_id"],
        idempotency_key=row["idempotency_key"],
        request_fingerprint=row["request_fingerprint"],
        owner_id=row["owner_id"],
        device_id=row["device_id"],
        session_id=row["session_id"],
        domain=row["domain"],
        aggregate_id=row["aggregate_id"],
        operation_type=row["operation_type"],
        schema_version=int(row["schema_version"]),
        policy_revision=int(row["policy_revision"]),
        payload=json.loads(row["payload_json"]),
        payload_sha256=row["payload_sha256"],
        base_version=int(row["base_version"]),
        device_sequence=int(row["device_sequence"]),
        causal_parent_id=row["causal_parent_id"],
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

    @staticmethod
    def _cleanup_expired(connection: sqlite3.Connection, now: datetime) -> int:
        now_text = _stamp(now)
        connection.execute(
            """UPDATE operation_log
               SET status='expired', failure_code='idempotency_expired'
               WHERE status='pending' AND expires_at <= ?""",
            (now_text,),
        )
        cursor = connection.execute(
            """DELETE FROM operation_log
               WHERE expires_at <= ? AND status IN ('applied', 'quarantined', 'expired')""",
            (now_text,),
        )
        return cursor.rowcount

    def cleanup_expired(self) -> int:
        """Purge operation payloads/receipts after the 90-day horizon; retain tombstones."""
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            return self._cleanup_expired(connection, _now())

    @staticmethod
    def _current_policy_revision(connection: sqlite3.Connection) -> int:
        row = connection.execute(
            "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
        ).fetchone()
        if row is None:
            raise RuntimeError("Core policy revision is unavailable")
        try:
            revision = int(row["revision"])
        except (TypeError, ValueError, OverflowError) as error:
            raise RuntimeError("Core policy revision is invalid") from error
        if revision < 1:
            raise RuntimeError("Core policy revision is invalid")
        return revision

    @staticmethod
    def _has_live_device_write_grant(
        connection: sqlite3.Connection, *, owner_id: str, device_id: str,
        session_id: str, now: datetime,
    ) -> bool:
        """Revalidate the exact device session and owner grant inside the write transaction."""
        row = connection.execute(
            """SELECT s.scopes_json, s.absolute_expires_at
               FROM device_sessions s
               JOIN trusted_devices d ON d.device_id=s.device_id
               JOIN device_operation_grants g ON g.device_id=d.device_id
               WHERE s.session_id=? AND s.device_id=? AND s.owner_id=?
                 AND s.revoked_at IS NULL AND s.expires_at > ?
                 AND s.absolute_expires_at IS NOT NULL AND s.absolute_expires_at != ''
                 AND d.status='trusted' AND g.revoked_at IS NULL""",
            (session_id, device_id, owner_id, _stamp(now)),
        ).fetchone()
        if row is None or now.tzinfo is None or now.utcoffset() is None:
            return False
        try:
            absolute_expiry = datetime.fromisoformat(
                str(row["absolute_expires_at"]).replace("Z", "+00:00")
            )
        except (TypeError, ValueError, OverflowError):
            return False
        if absolute_expiry.tzinfo is None or absolute_expiry.utcoffset() is None:
            return False
        if absolute_expiry <= now:
            return False
        try:
            scopes = json.loads(str(row["scopes_json"]))
        except (TypeError, ValueError, json.JSONDecodeError):
            return False
        return (
            isinstance(scopes, list)
            and all(isinstance(scope, str) for scope in scopes)
            and "device:operations:write" in scopes
        )

    def record(
        self, *, operation_id: str, idempotency_key: str, owner_id: str, device_id: str,
        session_id: str, domain: str, aggregate_id: str, operation_type: str,
        schema_version: int, payload: Mapping[str, Any], base_version: int,
        device_sequence: int, causal_parent_id: str | None = None,
        owner_scope_id: str | None = None,
        require_device_write_grant: bool = False,
    ) -> OperationRecord:
        fields = {
            key: _identifier(value, key)
            for key, value in {
                "operation_id": operation_id, "idempotency_key": idempotency_key,
                "owner_id": owner_id, "domain": domain, "aggregate_id": aggregate_id,
                "operation_type": operation_type,
            }.items()
        }
        fields["device_id"] = _device_reference(device_id, "device_id")
        fields["session_id"] = _device_reference(session_id, "session_id")
        if owner_scope_id is not None and (
            not isinstance(owner_scope_id, str) or not _OWNER_SCOPE_REFERENCE.fullmatch(owner_scope_id)
        ):
            raise ValueError("owner_scope_id does not match the authenticated owner-scope format")
        if causal_parent_id is not None:
            causal_parent_id = _identifier(causal_parent_id, "causal_parent_id")
        if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
            raise ValueError("schema_version must be a positive integer")
        if isinstance(base_version, bool) or not isinstance(base_version, int) or base_version < 0:
            raise ValueError("base_version must be a non-negative integer")
        if isinstance(device_sequence, bool) or not isinstance(device_sequence, int) or device_sequence < 1:
            raise ValueError("device_sequence must be a positive integer")

        # Snapshot nested caller-owned containers once. Validation, hashing and
        # persistence must all observe this same payload even under concurrent mutation.
        payload_snapshot = copy.deepcopy(dict(payload))
        payload_json = _json(payload_snapshot)
        payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        fingerprint_data = dict(fields)
        fingerprint_data.pop("session_id")
        fingerprint_data.update(
            schema_version=schema_version, payload=json.loads(payload_json),
            base_version=base_version, device_sequence=device_sequence,
            causal_parent_id=causal_parent_id,
        )
        # Android's canonical request envelope names this opaque partition key
        # "owner_id". Keep the Core database owner_id internal, but hash the
        # authenticated owner_scope_id under the matching canonical field.
        if owner_scope_id is not None:
            fingerprint_data["owner_id"] = owner_scope_id
        fingerprint = hashlib.sha256(
            _json(fingerprint_data, enforce_payload_limit=False).encode("utf-8")
        ).hexdigest()
        now = _now()
        created_at = _stamp(now)
        expires_at = _stamp(now + timedelta(days=IDEMPOTENCY_HORIZON_DAYS))

        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._cleanup_expired(connection, now)
            if require_device_write_grant and not self._has_live_device_write_grant(
                connection,
                owner_id=fields["owner_id"],
                device_id=fields["device_id"],
                session_id=fields["session_id"],
                now=now,
            ):
                raise PermissionError("device operation write grant is not active")
            existing = connection.execute(
                "SELECT * FROM operation_log WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                if existing["request_fingerprint"] != fingerprint:
                    # Rows written before opaque owner-scope binding used the
                    # internal owner_id in the fingerprint. Permit only an exact
                    # legacy replay; all newly admitted rows bind the owner scope.
                    if owner_scope_id is None:
                        raise OperationConflict("idempotency key reused with different operation identity or content")
                    legacy_fingerprint_data = dict(fingerprint_data)
                    legacy_fingerprint_data["owner_id"] = fields["owner_id"]
                    legacy_fingerprint = hashlib.sha256(
                        _json(legacy_fingerprint_data, enforce_payload_limit=False).encode("utf-8")
                    ).hexdigest()
                    if existing["request_fingerprint"] != legacy_fingerprint:
                        raise OperationConflict("idempotency key reused with different operation identity or content")
                return _record(existing)
            # Preserve replay of already-recorded legacy operations before applying
            # the current allowlist to new writes.
            validate_operation_payload(
                domain=domain, operation_type=operation_type,
                schema_version=schema_version, payload=payload_snapshot,
            )
            if connection.execute(
                "SELECT 1 FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone():
                raise OperationConflict("operation_id is already assigned")

            policy_revision = self._current_policy_revision(connection)
            connection.execute(
                """INSERT INTO operation_log(
                    operation_id, idempotency_key, request_fingerprint, owner_id, device_id,
                    session_id, domain, aggregate_id, operation_type, schema_version, policy_revision,
                    payload_json, payload_sha256, base_version, device_sequence, causal_parent_id,
                    status, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)""",
                (
                    fields["operation_id"], fields["idempotency_key"], fingerprint,
                    fields["owner_id"], fields["device_id"], fields["session_id"],
                    fields["domain"], fields["aggregate_id"], fields["operation_type"],
                    schema_version, policy_revision, payload_json, payload_hash, base_version, device_sequence,
                    causal_parent_id, created_at, expires_at,
                ),
            )
            row = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            return _record(row)

    def get(self, operation_id: str) -> OperationRecord:
        operation_id = _identifier(operation_id, "operation_id")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            if row is None:
                raise OperationNotFound(operation_id)
            if row["status"] == "pending" and row["expires_at"] <= _stamp(_now()):
                connection.execute(
                    "UPDATE operation_log SET status='expired', failure_code='idempotency_expired' WHERE operation_id=?",
                    (operation_id,),
                )
                row = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
                ).fetchone()
            return _record(row)

    def apply(
        self,
        operation_id: str,
        handler: Callable[[sqlite3.Connection, OperationRecord], Mapping[str, Any]],
        *,
        require_device_write_grant: bool = False,
        authorized_session_id: str | None = None,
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
            now = _now()
            if require_device_write_grant and not self._has_live_device_write_grant(
                connection,
                owner_id=operation.owner_id,
                device_id=operation.device_id,
                session_id=authorized_session_id or operation.session_id,
                now=now,
            ):
                connection.execute(
                    "UPDATE operation_log SET status='quarantined', failure_code='permission_revoked' "
                    "WHERE operation_id=? AND status='pending'",
                    (operation_id,),
                )
                revoked = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id=?", (operation_id,)
                ).fetchone()
                return _record(revoked)
            try:
                current_policy_revision = self._current_policy_revision(connection)
            except RuntimeError:
                connection.execute(
                    "UPDATE operation_log SET status='quarantined', failure_code='policy_revision_unavailable' "
                    "WHERE operation_id=? AND status='pending'",
                    (operation_id,),
                )
                unavailable = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                return _record(unavailable)
            if current_policy_revision != operation.policy_revision:
                connection.execute(
                    "UPDATE operation_log SET status='quarantined', failure_code='policy_version_mismatch' "
                    "WHERE operation_id=? AND status='pending'",
                    (operation_id,),
                )
                stale = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                return _record(stale)
            if now >= datetime.fromisoformat(operation.expires_at.replace("Z", "+00:00")):
                connection.execute(
                    "UPDATE operation_log SET status='expired', failure_code='idempotency_expired' WHERE operation_id=?",
                    (operation_id,),
                )
                expired = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
                ).fetchone()
                return _record(expired)

            # This check is inside the same write transaction as the domain handler.
            tombstone = connection.execute(
                "SELECT 1 FROM operation_tombstones WHERE domain=? AND aggregate_id=?",
                (operation.domain, operation.aggregate_id),
            ).fetchone()
            if tombstone is not None:
                connection.execute(
                    "UPDATE operation_log SET status='quarantined', failure_code='aggregate_tombstoned' WHERE operation_id=?",
                    (operation_id,),
                )
                quarantined = connection.execute(
                    "SELECT * FROM operation_log WHERE operation_id = ?", (operation_id,)
                ).fetchone()
                return _record(quarantined)

            result_json = _json(handler(connection, operation))
            if operation.operation_type.endswith(".delete"):
                deleted = connection.execute(
                    "SELECT 1 FROM operation_tombstones WHERE domain=? AND aggregate_id=? AND operation_id=?",
                    (operation.domain, operation.aggregate_id, operation.operation_id),
                ).fetchone()
                if deleted is None:
                    raise RuntimeError("delete handlers must write their matching tombstone in the same transaction")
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
    def add_tombstone(connection: sqlite3.Connection, operation: OperationRecord) -> None:
        """Derive tombstone identity and causal metadata from the delete operation itself."""
        if not operation.operation_type.endswith(".delete"):
            raise ValueError("only delete operations may create tombstones")
        now = _now()
        # Tombstones are durable anti-resurrection records. The server cannot
        # infer that every offline device has advanced beyond a deletion, so
        # age-based cleanup is unsafe. Reclamation requires explicit device
        # cursor acknowledgements in a future protocol revision.
        connection.execute(
            """INSERT INTO operation_tombstones(
                   domain, aggregate_id, operation_id, base_version, device_sequence, created_at
               ) VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(domain, aggregate_id) DO NOTHING""",
            (
                operation.domain, operation.aggregate_id, operation.operation_id,
                operation.base_version, operation.device_sequence, _stamp(now),
            ),
        )

    def is_tombstoned(self, *, domain: str, aggregate_id: str) -> bool:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM operation_tombstones WHERE domain=? AND aggregate_id=?",
                (_identifier(domain, "domain"), _identifier(aggregate_id, "aggregate_id")),
            ).fetchone()
        return row is not None
