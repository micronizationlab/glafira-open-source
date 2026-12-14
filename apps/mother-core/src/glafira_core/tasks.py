"""Durable local task records and state transitions.

This repository is deliberately not exposed through HTTP until owner/device
authentication and authorization are implemented.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Iterator, Mapping

from .database import Database


_FINGERPRINT = re.compile(r"^[a-f0-9]{64}$")
_SAFE_EVIDENCE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_MAX_CHECKPOINT_BYTES = 64 * 1024
MAX_TASK_ATTEMPTS = 5
MAX_RECOVERY_ROWS_PER_CLAIM = 16
MAX_PENDING_SCAN_ROWS_PER_CLAIM = 1000
RETRY_BACKOFF_BASE_SECONDS = 1.0
RETRY_BACKOFF_MAX_SECONDS = 60.0
_FAILURE_CODE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_ALLOWED_TRANSITIONS: dict["TaskStatus", frozenset["TaskStatus"]] = {}


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELLED = "cancelled"


_ALLOWED_TRANSITIONS = {
    TaskStatus.PENDING: frozenset({TaskStatus.RUNNING, TaskStatus.CANCELLED}),
    TaskStatus.RUNNING: frozenset(
        {TaskStatus.CANCEL_REQUESTED, TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.CANCEL_REQUESTED: frozenset({TaskStatus.CANCELLED}),
    TaskStatus.FAILED: frozenset({TaskStatus.PENDING}),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


class TaskNotFound(LookupError):
    """Raised when a task identifier does not exist."""


class TaskConflict(RuntimeError):
    """Raised for idempotency-key reuse or stale task updates."""


class TaskLeaseLost(RuntimeError):
    """Raised when a worker presents an expired, revoked or superseded lease."""


@dataclass(frozen=True, slots=True)
class LeaseRenewed:
    task_id: str
    lease_expires_at: str
    generation: int


class InvalidTaskTransition(ValueError):
    """Raised when a requested task state transition is not permitted."""


@dataclass(frozen=True, slots=True)
class TaskRecord:
    task_id: str
    idempotency_key: str
    task_type: str
    payload: dict[str, Any]
    status: TaskStatus
    attempt_count: int
    failure_code: str | None
    created_at: str
    updated_at: str

@dataclass(frozen=True, slots=True)
class TaskSummary:
    """Task metadata for owner-facing lists; never materializes private payloads."""

    task_id: str
    task_type: str
    status: TaskStatus
    attempt_count: int
    failure_code: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class TaskStateEvent:
    event_id: int
    task_id: str
    from_status: TaskStatus | None
    to_status: TaskStatus
    occurred_at: str


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = MAX_TASK_ATTEMPTS
    backoff_base_seconds: float = RETRY_BACKOFF_BASE_SECONDS
    backoff_max_seconds: float = RETRY_BACKOFF_MAX_SECONDS

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or not 1 <= self.max_attempts <= 100
        ):
            raise ValueError("max_attempts must be an integer between 1 and 100")
        if (
            isinstance(self.backoff_base_seconds, bool)
            or not isinstance(self.backoff_base_seconds, (int, float))
            or not math.isfinite(self.backoff_base_seconds)
            or self.backoff_base_seconds <= 0
        ):
            raise ValueError("backoff_base_seconds must be a finite positive number")
        if (
            isinstance(self.backoff_max_seconds, bool)
            or not isinstance(self.backoff_max_seconds, (int, float))
            or not math.isfinite(self.backoff_max_seconds)
            or self.backoff_max_seconds < self.backoff_base_seconds
            or self.backoff_max_seconds > 3600
        ):
            raise ValueError("backoff_max_seconds must be at least the base and at most 3600")


DEFAULT_RETRY_POLICY = RetryPolicy()


def _lease_token_digest(token: str) -> str:
    try:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as error:
        raise TaskLeaseLost("worker lease token is malformed") from error


def _utc_now_datetime() -> datetime:
    """Single clock seam for deterministic lease and retry timing tests."""
    return datetime.now(timezone.utc)


def _utc_now() -> str:
    return _utc_now_datetime().isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _retry_backoff_seconds(
    attempt_count: int, policy: RetryPolicy = DEFAULT_RETRY_POLICY
) -> float:
    exponent = min(max(0, attempt_count - 1), 16)
    return min(
        policy.backoff_base_seconds * (2 ** exponent),
        policy.backoff_max_seconds,
    )


def _required_text(value: str, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{field} must be a non-empty string of at most {maximum} characters")
    return value


def _validate_json_value(value: Any) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return
    if isinstance(value, list):
        for item in value:
            _validate_json_value(item)
        return
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("JSON object keys must be strings")
        for item in value.values():
            _validate_json_value(item)
        return
    raise ValueError("value is not representable as JSON")


def _canonical_payload(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise ValueError("task payload must be a JSON object")
    normalized = dict(payload)
    _validate_json_value(normalized)
    try:
        encoded = json.dumps(
            normalized,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        decoded = json.loads(encoded)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("task payload must contain only finite JSON values") from error
    if not isinstance(decoded, dict):
        raise ValueError("task payload must be a JSON object")
    return encoded


def _logical_status(row: sqlite3.Row) -> TaskStatus:
    if row["status"] == TaskStatus.RUNNING.value and row["cancel_requested_at"] is not None:
        return TaskStatus.CANCEL_REQUESTED
    return TaskStatus(row["status"])


def _to_record(row: sqlite3.Row) -> TaskRecord:
    return TaskRecord(
        task_id=row["task_id"],
        idempotency_key=row["idempotency_key"],
        task_type=row["task_type"],
        payload=json.loads(row["payload_json"]),
        status=_logical_status(row),
        attempt_count=int(row["attempt_count"]),
        failure_code=row["failure_code"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@contextmanager
def _connection_scope(
    database: Database,
    connection: sqlite3.Connection | None,
    *,
    write: bool = False,
) -> Iterator[sqlite3.Connection]:
    """Reuse a caller's authorized transaction or own a bounded repository transaction."""
    if connection is not None:
        yield connection
        return
    with database.connection() as owned:
        if write:
            owned.execute("BEGIN IMMEDIATE")
        yield owned




class EffectState(str, Enum):
    PREPARED = "PREPARED"
    IN_FLIGHT = "IN_FLIGHT"
    COMMITTED = "COMMITTED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    COMPENSATED = "COMPENSATED"
    NOT_COMMITTED = "NOT_COMMITTED"


@dataclass(frozen=True, slots=True)
class TaskEffect:
    effect_id: str
    task_id: str
    idempotency_key: str
    effect_type: str
    request_fingerprint: str | None
    status: EffectState
    provider_reference: str | None
    reconciliation_evidence: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True, repr=False)
class Claimed:
    task_id: str
    lease_token: str
    lease_expires_at: str
    attempt: int
    checkpoint: dict[str, Any] | None = None
    checkpoint_revision: int = 0

    def __repr__(self) -> str:
        return (
            "Claimed("
            f"task_id={self.task_id!r}, lease_token=<redacted>, "
            f"lease_expires_at={self.lease_expires_at!r}, attempt={self.attempt!r}, "
            "checkpoint=<redacted>, "
            f"checkpoint_revision={self.checkpoint_revision!r})"
        )


@dataclass(frozen=True, slots=True)
class NoWork:
    retry_after: float = 1.0


TaskClaim = Claimed | NoWork


class TaskRepository:
    """SQLite-backed task state store with atomic, idempotent transitions."""

    def __init__(
        self,
        database: Database,
        *,
        retry_policies: Mapping[str, RetryPolicy] | None = None,
    ) -> None:
        self._database = database
        self._retry_policies: dict[str, RetryPolicy] = {}
        for task_type, policy in (retry_policies or {}).items():
            normalized_type = _required_text(task_type, "task_type", 64)
            if not isinstance(policy, RetryPolicy):
                raise ValueError("retry_policies values must be RetryPolicy instances")
            self._retry_policies[normalized_type] = policy

    def _retry_policy_for(self, task_type: str) -> RetryPolicy:
        return self._retry_policies.get(task_type, DEFAULT_RETRY_POLICY)

    def create(
        self,
        *,
        task_id: str,
        idempotency_key: str,
        task_type: str,
        payload: Mapping[str, Any],
        connection: sqlite3.Connection | None = None,
    ) -> TaskRecord:
        task_id = _required_text(task_id, "task_id", 128)
        idempotency_key = _required_text(idempotency_key, "idempotency_key", 128)
        task_type = _required_text(task_type, "task_type", 64)
        payload_json = _canonical_payload(payload)
        now = _utc_now()

        try:
            with _connection_scope(self._database, connection, write=True) as connection:
                existing = connection.execute(
                    "SELECT * FROM tasks WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if existing is not None:
                    if (
                        existing["task_type"] == task_type
                        and existing["payload_json"] == payload_json
                    ):
                        return _to_record(existing)
                    raise TaskConflict("idempotency key was already used for different task content")

                duplicate_id = connection.execute(
                    "SELECT 1 FROM tasks WHERE task_id = ?", (task_id,)
                ).fetchone()
                if duplicate_id is not None:
                    raise TaskConflict("task_id already exists")

                connection.execute(
                    """
                    INSERT INTO tasks (
                        task_id, idempotency_key, task_type, payload_json,
                        status, attempt_count, failure_code, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'pending', 0, NULL, ?, ?)
                    """,
                    (task_id, idempotency_key, task_type, payload_json, now, now),
                )
                connection.execute(
                    """
                    INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                    VALUES (?, NULL, 'pending', ?)
                    """,
                    (task_id, now),
                )
                row = connection.execute(
                    "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
                ).fetchone()
                assert row is not None
                return _to_record(row)
        except sqlite3.IntegrityError as error:
            raise TaskConflict("task identity or idempotency key conflicts with an existing task") from error


    def claim(
        self,
        *,
        worker_id: str,
        lease_duration_seconds: float = 60.0,
        allowed_task_types: tuple[str, ...] | set[str] | frozenset[str] | None = None,
    ) -> TaskClaim:
        """Atomically claim pending work, optionally limited to handler-owned types.

        Filtering is applied before lease recovery or effect reconciliation so a
        worker can never lease an unsupported task merely to inspect its type.
        """
        worker_id = _required_text(worker_id, "worker_id", 128)
        if allowed_task_types is None:
            task_type_filter = ""
            task_type_params: tuple[str, ...] = ()
        else:
            if not isinstance(allowed_task_types, (tuple, set, frozenset)):
                raise ValueError("allowed_task_types must be a non-empty finite collection")
            normalized_types = tuple(sorted({
                _required_text(task_type, "task_type", 64)
                for task_type in allowed_task_types
            }))
            if not normalized_types or len(normalized_types) > 32:
                raise ValueError("allowed_task_types must contain between 1 and 32 task types")
            task_type_filter = " AND task_type IN (" + ",".join("?" for _ in normalized_types) + ")"
            task_type_params = normalized_types
        if (isinstance(lease_duration_seconds, bool)
            or not isinstance(lease_duration_seconds, (int, float))
            or not 1.0 <= float(lease_duration_seconds) <= 3600.0):
            raise ValueError("lease_duration_seconds must be between 1 and 3600")
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_dt = _utc_now_datetime()
            now = now_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
            deferred_retry_after: float | None = None
            recovery_scan_count = 0
            pending_failure_count = 0
            while True:
                if recovery_scan_count >= MAX_RECOVERY_ROWS_PER_CLAIM:
                    candidates = connection.execute(
                        """SELECT * FROM tasks
                           WHERE ((status='pending'
                                   AND (lease_expires_at IS NULL OR lease_expires_at <= ?))
                               OR (status='running' AND cancel_requested_at IS NOT NULL
                                   AND lease_expires_at IS NOT NULL AND lease_expires_at <= ?))"""
                        + task_type_filter + " ORDER BY updated_at, created_at, task_id LIMIT ?",
                        (now, now, *task_type_params, MAX_PENDING_SCAN_ROWS_PER_CLAIM),
                    ).fetchall()
                    row = None
                    for candidate in candidates:
                        if (
                            candidate["status"] == TaskStatus.RUNNING.value
                            and candidate["cancel_requested_at"] is not None
                        ):
                            row = candidate
                            break
                        candidate_policy = self._retry_policy_for(candidate["task_type"])
                        if int(candidate["attempt_count"]) < candidate_policy.max_attempts:
                            row = candidate
                            break
                        candidate_unknown = connection.execute(
                            """SELECT 1 FROM task_effects WHERE task_id=?
                               AND status IN ('IN_FLIGHT', 'OUTCOME_UNKNOWN') LIMIT 1""",
                            (candidate["task_id"],),
                        ).fetchone()
                        if candidate_unknown is not None:
                            row = candidate
                            break
                        if pending_failure_count >= MAX_RECOVERY_ROWS_PER_CLAIM:
                            continue
                        failed_at = _utc_now_datetime().isoformat(
                            timespec="milliseconds"
                        ).replace("+00:00", "Z")
                        cursor = connection.execute(
                            """UPDATE tasks SET status='failed', failure_code=?,
                               lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL,
                               updated_at=? WHERE task_id=? AND status='pending'
                               AND lease_generation=?""",
                            (
                                "worker.max_attempts_exceeded",
                                failed_at,
                                candidate["task_id"],
                                candidate["lease_generation"],
                            ),
                        )
                        if cursor.rowcount == 1:
                            connection.execute(
                                """INSERT INTO task_state_events(
                                       task_id, from_status, to_status, occurred_at
                                   ) VALUES (?, 'pending', 'failed', ?)""",
                                (candidate["task_id"], failed_at),
                            )
                            pending_failure_count += 1
                    if row is None:
                        future = connection.execute(
                            """SELECT MIN(lease_expires_at) FROM tasks
                               WHERE lease_expires_at > ?
                                 AND (status='pending' OR
                                      (status='running' AND lease_token_hash IS NULL))"""
                            + task_type_filter,
                            (now, *task_type_params),
                        ).fetchone()[0]
                        retry_after = deferred_retry_after
                        if future is not None:
                            future_dt = datetime.fromisoformat(future.replace("Z", "+00:00"))
                            remaining = max(
                                0.05, (future_dt - _utc_now_datetime()).total_seconds()
                            )
                            retry_after = (
                                remaining if retry_after is None
                                else min(retry_after, remaining)
                            )
                        if candidates:
                            retry_after = 0.05
                        return NoWork(retry_after=retry_after or 1.0)
                else:
                    row = connection.execute(
                        """SELECT * FROM tasks
                           WHERE ((status='pending' AND
                                   (lease_expires_at IS NULL OR lease_expires_at <= ?))
                              OR (status='running' AND lease_expires_at IS NOT NULL
                                  AND lease_expires_at <= ?))"""
                        + task_type_filter + " ORDER BY updated_at, created_at, task_id LIMIT 1",
                        (now, now, *task_type_params),
                    ).fetchone()
                if row is None:
                    future = connection.execute(
                        """SELECT MIN(lease_expires_at) FROM tasks
                           WHERE lease_expires_at > ?
                             AND (status='pending' OR
                                  (status='running' AND lease_token_hash IS NULL))"""
                        + task_type_filter,
                        (now, *task_type_params),
                    ).fetchone()[0]
                    retry_after = deferred_retry_after
                    if future is not None:
                        future_dt = datetime.fromisoformat(future.replace("Z", "+00:00"))
                        remaining = max(
                            0.05, (future_dt - _utc_now_datetime()).total_seconds()
                        )
                        retry_after = (
                            remaining if retry_after is None
                            else min(retry_after, remaining)
                        )
                    return NoWork(retry_after=retry_after or 1.0)

                previous_status = TaskStatus(row["status"])
                policy = self._retry_policy_for(row["task_type"])
                if previous_status is TaskStatus.RUNNING:
                    recovery_scan_count += 1
                if previous_status is TaskStatus.PENDING:
                    attempts = int(row["attempt_count"])
                    if row["cancel_requested_at"] is None and attempts >= policy.max_attempts:
                        unresolved = connection.execute(
                            """SELECT 1 FROM task_effects WHERE task_id=?
                               AND status IN ('IN_FLIGHT', 'OUTCOME_UNKNOWN') LIMIT 1""",
                            (row["task_id"],),
                        ).fetchone()
                        if unresolved is None:
                            failed_at = _utc_now_datetime().isoformat(
                                timespec="milliseconds"
                            ).replace("+00:00", "Z")
                            connection.execute(
                                """UPDATE tasks SET status='failed', failure_code=?,
                                   lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL,
                                   updated_at=? WHERE task_id=? AND status='pending'
                                   AND lease_generation=?""",
                                ("worker.max_attempts_exceeded", failed_at,
                                 row["task_id"], row["lease_generation"]),
                            )
                            connection.execute(
                                """INSERT INTO task_state_events(
                                       task_id, from_status, to_status, occurred_at
                                   ) VALUES (?, 'pending', 'failed', ?)""",
                                (row["task_id"], failed_at),
                            )
                            recovery_scan_count += 1
                            pending_failure_count += 1
                            continue
                if previous_status is TaskStatus.RUNNING:
                    defer_now_dt = _utc_now_datetime()
                    defer_now = defer_now_dt.isoformat(
                        timespec="milliseconds"
                    ).replace("+00:00", "Z")
                    connection.execute(
                        """UPDATE task_effects SET status='OUTCOME_UNKNOWN', updated_at=?
                           WHERE task_id=? AND status='IN_FLIGHT'""",
                        (defer_now, row["task_id"]),
                    )
                    unresolved = connection.execute(
                        """SELECT 1 FROM task_effects WHERE task_id=?
                           AND status='OUTCOME_UNKNOWN' LIMIT 1""",
                        (row["task_id"],),
                    ).fetchone()
                    attempts = int(row["attempt_count"])
                    if row["cancel_requested_at"] is None and attempts >= policy.max_attempts and unresolved is None:
                        connection.execute(
                            """UPDATE tasks SET status='failed', failure_code=?,
                               lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL,
                               updated_at=? WHERE task_id=? AND status='running'
                               AND lease_generation=?""",
                            ("worker.max_attempts_exceeded", defer_now, row["task_id"],
                             row["lease_generation"]),
                        )
                        connection.execute(
                            """INSERT INTO task_state_events(
                                   task_id, from_status, to_status, occurred_at
                               ) VALUES (?, 'running', 'failed', ?)""",
                            (row["task_id"], defer_now),
                        )
                        continue

                    # Confirmed NOT_COMMITTED effects are known outcomes, not
                    # unknown external effects; only OUTCOME_UNKNOWN bypasses
                    # the normal attempt ceiling for reconciliation.
                    delay = (
                        _retry_backoff_seconds(attempts, policy)
                        if attempts >= 2 and row["cancel_requested_at"] is None else 0.0
                    )
                    if delay and row["lease_token_hash"] is not None:
                        retry_at = (
                            defer_now_dt + timedelta(seconds=delay)
                        ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
                        connection.execute(
                            """UPDATE tasks SET lease_token_hash=NULL, worker_id=NULL,
                               lease_expires_at=?, updated_at=?
                               WHERE task_id=? AND status='running' AND lease_generation=?""",
                            (retry_at, defer_now, row["task_id"], row["lease_generation"]),
                        )
                        deferred_retry_after = (
                            delay if deferred_retry_after is None
                            else min(deferred_retry_after, delay)
                        )
                        continue

                # Calculate the lease only after scanning/defering older work so
                # the returned token always has its full requested lifetime.
                claim_now_dt = _utc_now_datetime()
                claim_now = claim_now_dt.isoformat(
                    timespec="milliseconds"
                ).replace("+00:00", "Z")
                expires = (
                    claim_now_dt + timedelta(seconds=float(lease_duration_seconds))
                ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
                generation = int(row["lease_generation"]) + 1
                cursor = connection.execute(
                    """UPDATE tasks SET status='running',
                       attempt_count=attempt_count + CASE WHEN cancel_requested_at IS NULL THEN 1 ELSE 0 END,
                       lease_generation=?, lease_token_hash=?, lease_expires_at=?, worker_id=?,
                       failure_code=NULL, updated_at=?
                       WHERE task_id=? AND lease_generation=?
                         AND ((status='pending' AND
                               (lease_expires_at IS NULL OR lease_expires_at <= ?))
                              OR (status='running' AND lease_expires_at <= ?))""",
                    (generation, token_hash, expires, worker_id, claim_now, row["task_id"],
                     row["lease_generation"], claim_now, claim_now),
                )
                if cursor.rowcount != 1:
                    raise TaskConflict("task lease changed while it was being claimed")
                if previous_status is TaskStatus.PENDING:
                    connection.execute(
                        """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                           VALUES (?, 'pending', 'running', ?)""", (row["task_id"], claim_now)
                    )
                return Claimed(
                    task_id=row["task_id"], lease_token=token, lease_expires_at=expires,
                    attempt=int(row["attempt_count"]) + (
                        0 if row["cancel_requested_at"] is not None else 1
                    ),
                    checkpoint=json.loads(row["checkpoint_json"]) if row["checkpoint_json"] else None,
                    checkpoint_revision=int(row["checkpoint_revision"]),
                )



    def heartbeat(
        self,
        *,
        task_id: str,
        lease_token: str,
        lease_duration_seconds: float = 60.0,
    ) -> LeaseRenewed:
        """Renew only the current, unexpired lease using its opaque token."""
        if not isinstance(lease_token, str) or not lease_token:
            raise TaskLeaseLost("worker lease is invalid")
        if (
            isinstance(lease_duration_seconds, bool)
            or not isinstance(lease_duration_seconds, (int, float))
            or not 1.0 <= float(lease_duration_seconds) <= 3600.0
        ):
            raise ValueError("lease_duration_seconds must be between 1 and 3600")

        supplied_hash = _lease_token_digest(lease_token)

        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_dt = _utc_now_datetime()
            now = now_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
            expires = (now_dt + timedelta(seconds=float(lease_duration_seconds))).isoformat(
                timespec="milliseconds"
            ).replace("+00:00", "Z")
            row = connection.execute(
                "SELECT lease_generation, lease_token_hash, lease_expires_at, cancel_requested_at "
                "FROM tasks WHERE task_id = ? AND status = 'running'",
                (task_id,),
            ).fetchone()
            if row is None or row["lease_token_hash"] is None:
                raise TaskLeaseLost("worker lease is no longer active")
            if row["lease_expires_at"] is None or row["lease_expires_at"] <= now:
                raise TaskLeaseLost("worker lease has expired")
            if not secrets.compare_digest(row["lease_token_hash"], supplied_hash):
                raise TaskLeaseLost("worker lease has been superseded")

            cursor = connection.execute(
                """UPDATE tasks SET lease_expires_at = ?, updated_at = ?
                   WHERE task_id = ? AND status = 'running'
                     AND lease_generation = ? AND lease_token_hash = ?
                     AND lease_expires_at > ?""",
                (expires, now, task_id, row["lease_generation"],
                 row["lease_token_hash"], now),
            )
            if cursor.rowcount != 1:
                raise TaskLeaseLost("worker lease changed during heartbeat")
            return LeaseRenewed(
                task_id=task_id,
                lease_expires_at=expires,
                generation=int(row["lease_generation"]),
            )


    def cancellation_requested(self, *, task_id: str, lease_token: str) -> bool:
        """Return a non-secret cancellation signal for the current lease holder."""
        with self._database.connection() as connection:
            now = _utc_now()
            row = self._require_active_lease(
                connection,
                task_id=task_id,
                lease_token=lease_token,
                now=now,
                allow_cancel_requested=True,
            )
            return row["cancel_requested_at"] is not None

    def save_checkpoint(
        self,
        *,
        task_id: str,
        lease_token: str,
        checkpoint: Mapping[str, Any],
        revision: int,
    ) -> str:
        """Persist a resumable JSON checkpoint under the current worker lease."""
        if not isinstance(lease_token, str) or not lease_token:
            raise TaskLeaseLost("worker lease is invalid")
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("checkpoint revision must be a positive integer")
        checkpoint_json = _canonical_payload(checkpoint)
        if len(checkpoint_json.encode("utf-8")) > _MAX_CHECKPOINT_BYTES:
            raise ValueError("checkpoint exceeds the 65536-byte limit")
        supplied_hash = _lease_token_digest(lease_token)
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            row = connection.execute(
                """SELECT lease_generation, lease_token_hash, lease_expires_at,
                          checkpoint_revision, checkpoint_json, checkpoint_updated_at
                   FROM tasks WHERE task_id = ? AND status = 'running'""",
                (task_id,),
            ).fetchone()
            if row is None or row["lease_token_hash"] is None:
                raise TaskLeaseLost("worker lease is no longer active")
            if row["lease_expires_at"] is None or row["lease_expires_at"] <= now:
                raise TaskLeaseLost("worker lease has expired")
            if not secrets.compare_digest(row["lease_token_hash"], supplied_hash):
                raise TaskLeaseLost("worker lease has been superseded")
            current_revision = int(row["checkpoint_revision"])
            if revision < current_revision:
                raise TaskConflict("checkpoint revision is older than the committed revision")
            if revision == current_revision:
                if row["checkpoint_json"] == checkpoint_json:
                    return row["checkpoint_updated_at"] or now
                raise TaskConflict("checkpoint revision was reused with different content")
            cursor = connection.execute(
                """UPDATE tasks SET checkpoint_json = ?, checkpoint_updated_at = ?,
                   checkpoint_revision = ?, updated_at = ?
                   WHERE task_id = ? AND status = 'running' AND lease_generation = ?
                     AND lease_token_hash = ? AND lease_expires_at > ?
                     AND checkpoint_revision < ?""",
                (checkpoint_json, now, revision, now, task_id, row["lease_generation"],
                 row["lease_token_hash"], now, revision),
            )
            if cursor.rowcount != 1:
                raise TaskLeaseLost("worker lease changed while saving checkpoint")
        return now


    @staticmethod
    def _require_active_lease(
        connection: sqlite3.Connection,
        *,
        task_id: str,
        lease_token: str,
        now: str,
        allow_cancel_requested: bool = False,
    ) -> sqlite3.Row:
        if not isinstance(lease_token, str) or not lease_token:
            raise TaskLeaseLost("worker lease is invalid")
        row = connection.execute(
            """SELECT lease_generation, lease_token_hash, lease_expires_at,
                      cancel_requested_at
               FROM tasks WHERE task_id = ? AND status = 'running'""",
            (task_id,),
        ).fetchone()
        supplied_hash = _lease_token_digest(lease_token)
        if row is None or row["lease_token_hash"] is None:
            raise TaskLeaseLost("worker lease is no longer active")
        if row["lease_expires_at"] is None or row["lease_expires_at"] <= now:
            raise TaskLeaseLost("worker lease has expired")
        if not secrets.compare_digest(row["lease_token_hash"], supplied_hash):
            raise TaskLeaseLost("worker lease has been superseded")
        if row["cancel_requested_at"] is not None and not allow_cancel_requested:
            raise TaskConflict("task cancellation has been requested")
        return row

    @staticmethod
    def _effect_from_row(row: sqlite3.Row) -> TaskEffect:
        return TaskEffect(
            effect_id=row["effect_id"],
            task_id=row["task_id"],
            idempotency_key=row["idempotency_key"],
            effect_type=row["effect_type"],
            request_fingerprint=row["request_fingerprint"],
            status=EffectState(row["status"]),
            provider_reference=row["provider_reference"],
            reconciliation_evidence=row["reconciliation_evidence"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def prepare_effect(
        self,
        *,
        task_id: str,
        lease_token: str,
        effect_id: str,
        idempotency_key: str,
        effect_type: str,
        request_fingerprint: str,
    ) -> TaskEffect:
        effect_id = _required_text(effect_id, "effect_id", 128)
        idempotency_key = _required_text(idempotency_key, "idempotency_key", 128)
        effect_type = _required_text(effect_type, "effect_type", 96)
        request_fingerprint = _required_text(request_fingerprint, "request_fingerprint", 64)
        if not _FINGERPRINT.fullmatch(request_fingerprint):
            raise ValueError("request_fingerprint must be a lowercase SHA-256 hex digest")
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now
            )
            duplicate_id = connection.execute(
                "SELECT task_id, idempotency_key FROM task_effects WHERE effect_id = ?",
                (effect_id,),
            ).fetchone()
            if duplicate_id is not None and (
                duplicate_id["task_id"] != task_id
                or duplicate_id["idempotency_key"] != idempotency_key
            ):
                raise TaskConflict("effect_id already exists")
            existing = connection.execute(
                "SELECT * FROM task_effects WHERE task_id = ? AND idempotency_key = ?",
                (task_id, idempotency_key),
            ).fetchone()
            if existing is not None:
                if (
                    existing["effect_type"] == effect_type
                    and existing["request_fingerprint"] == request_fingerprint
                ):
                    # The idempotency key identifies the logical provider action.
                    # A caller may generate a fresh effect_id while replaying the
                    # same request; return the original journal record unchanged.
                    return self._effect_from_row(existing)
                raise TaskConflict("effect idempotency key was reused with different effect content")
            task = connection.execute(
                "SELECT task_type, attempt_count FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
            if task is not None and int(task["attempt_count"]) > self._retry_policy_for(
                task["task_type"]
            ).max_attempts:
                raise TaskConflict(
                    "task exceeded its maximum attempt count; new effects cannot be prepared"
                )
            connection.execute(
                """INSERT INTO task_effects(
                    effect_id, task_id, idempotency_key, effect_type, request_fingerprint,
                    status, provider_reference, reconciliation_evidence, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'PREPARED', NULL, NULL, ?, ?)""",
                (effect_id, task_id, idempotency_key, effect_type, request_fingerprint, now, now),
            )
            row = connection.execute(
                "SELECT * FROM task_effects WHERE effect_id = ?", (effect_id,)
            ).fetchone()
            assert row is not None
            return self._effect_from_row(row)



    def start_effect(
        self, *, task_id: str, lease_token: str, effect_id: str
    ) -> TaskEffect:
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now
            )
            task = connection.execute(
                "SELECT task_type, attempt_count FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if task is not None and int(task["attempt_count"]) > self._retry_policy_for(
                task["task_type"]
            ).max_attempts:
                raise TaskConflict("task exceeded its maximum attempt count; external effects cannot be started")
            cursor = connection.execute(
                """UPDATE task_effects
                   SET status='IN_FLIGHT', provider_reference=NULL,
                       reconciliation_evidence=NULL, updated_at=?
                   WHERE effect_id=? AND task_id=?
                     AND status IN ('PREPARED', 'NOT_COMMITTED')
                     AND request_fingerprint IS NOT NULL""",
                (now, effect_id, task_id),
            )
            if cursor.rowcount != 1:
                legacy = connection.execute(
                    "SELECT status, request_fingerprint FROM task_effects "
                    "WHERE effect_id=? AND task_id=?", (effect_id, task_id)
                ).fetchone()
                if (
                    legacy is not None
                    and legacy["status"] in {"PREPARED", "NOT_COMMITTED"}
                    and legacy["request_fingerprint"] is None
                ):
                    raise TaskConflict(
                        "legacy effect has no request fingerprint and cannot be retried safely"
                    )
                raise TaskConflict("effect is missing or is not in a retryable state")
            row = connection.execute(
                "SELECT * FROM task_effects WHERE effect_id=?", (effect_id,)
            ).fetchone()
            assert row is not None
            return self._effect_from_row(row)

    def record_effect_outcome(
        self,
        *,
        task_id: str,
        lease_token: str,
        effect_id: str,
        outcome: EffectState,
        provider_reference: str | None = None,
    ) -> TaskEffect:
        if not isinstance(outcome, EffectState) or outcome not in {
            EffectState.COMMITTED, EffectState.OUTCOME_UNKNOWN
        }:
            raise ValueError("effect outcome must be COMMITTED or OUTCOME_UNKNOWN")
        if outcome is EffectState.COMMITTED:
            provider_reference = _required_text(
                provider_reference, "provider_reference", 256
            )
        elif provider_reference is not None:
            raise ValueError("unknown effect outcome cannot include a provider reference")
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now,
                allow_cancel_requested=True,
            )
            cursor = connection.execute(
                """UPDATE task_effects SET status=?, provider_reference=?, updated_at=?
                   WHERE effect_id=? AND task_id=? AND status='IN_FLIGHT'""",
                (outcome.value, provider_reference, now, effect_id, task_id),
            )
            if cursor.rowcount != 1:
                raise TaskConflict("effect is missing or is not IN_FLIGHT")
            row = connection.execute(
                "SELECT * FROM task_effects WHERE effect_id=?", (effect_id,)
            ).fetchone()
            assert row is not None
            return self._effect_from_row(row)

    def reconcile_effect(
        self,
        *,
        task_id: str,
        lease_token: str,
        effect_id: str,
        outcome: EffectState,
        evidence: str,
        provider_reference: str | None = None,
    ) -> TaskEffect:
        if not isinstance(outcome, EffectState) or outcome not in {
            EffectState.COMMITTED, EffectState.COMPENSATED, EffectState.NOT_COMMITTED
        }:
            raise ValueError(
                "reconciled outcome must be COMMITTED, COMPENSATED or NOT_COMMITTED"
            )
        evidence = _required_text(evidence, "evidence", 128)
        if not _SAFE_EVIDENCE.fullmatch(evidence):
            raise ValueError("evidence must be a safe opaque reference, not free text")
        if outcome is EffectState.COMMITTED:
            provider_reference = _required_text(
                provider_reference, "provider_reference", 256
            )
        elif provider_reference is not None:
            raise ValueError(
                "non-committed or compensated effect cannot include a provider reference"
            )
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now,
                allow_cancel_requested=True,
            )
            cursor = connection.execute(
                """UPDATE task_effects SET status=?, provider_reference=?,
                   reconciliation_evidence=?, updated_at=?
                   WHERE effect_id=? AND task_id=? AND status='OUTCOME_UNKNOWN'""",
                (outcome.value, provider_reference, evidence, now, effect_id, task_id),
            )
            if cursor.rowcount != 1:
                raise TaskConflict("effect is missing or is not OUTCOME_UNKNOWN")
            row = connection.execute(
                "SELECT * FROM task_effects WHERE effect_id=?", (effect_id,)
            ).fetchone()
            assert row is not None
            return self._effect_from_row(row)


    def request_cancellation(
        self,
        task_id: str,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> TaskRecord:
        """Durably request cooperative cancellation without revoking the active lease."""
        with _connection_scope(self._database, connection, write=True) as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise TaskNotFound(task_id)
            current = _logical_status(row)
            if current is TaskStatus.CANCEL_REQUESTED:
                return _to_record(row)
            if current is not TaskStatus.RUNNING:
                raise TaskConflict("only running tasks can receive a cancellation request")
            now = _utc_now()
            cursor = connection.execute(
                """UPDATE tasks SET cancel_requested_at=?, updated_at=?
                   WHERE task_id=? AND status='running' AND cancel_requested_at IS NULL""",
                (now, now, task_id),
            )
            if cursor.rowcount != 1:
                raise TaskConflict("task state changed while requesting cancellation")
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'running', 'cancel_requested', ?)""",
                (task_id, now),
            )
            updated = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            assert updated is not None
            return _to_record(updated)

    def acknowledge_cancellation(
        self, *, task_id: str, lease_token: str
    ) -> TaskRecord:
        """Finalize a requested cancellation only under the current lease and after reconciliation."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            lease = self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now,
                allow_cancel_requested=True,
            )
            if lease["cancel_requested_at"] is None:
                raise TaskConflict("task has no cancellation request")
            unresolved = connection.execute(
                """SELECT 1 FROM task_effects WHERE task_id = ?
                   AND status IN ('IN_FLIGHT', 'OUTCOME_UNKNOWN') LIMIT 1""",
                (task_id,),
            ).fetchone()
            if unresolved is not None:
                raise TaskConflict("task has an external effect requiring reconciliation")
            cursor = connection.execute(
                """UPDATE tasks SET status='cancelled', lease_generation=lease_generation+1,
                   lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL,
                   failure_code=NULL, updated_at=?
                   WHERE task_id=? AND status='running' AND cancel_requested_at IS NOT NULL
                     AND lease_generation=? AND lease_token_hash=? AND lease_expires_at > ?""",
                (now, task_id, lease["lease_generation"], lease["lease_token_hash"], now),
            )
            if cursor.rowcount != 1:
                raise TaskLeaseLost("worker lease changed while acknowledging cancellation")
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'cancel_requested', 'cancelled', ?)""",
                (task_id, now),
            )
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            assert row is not None
            return _to_record(row)

    def effects(self, task_id: str) -> tuple[TaskEffect, ...]:
        """Return effect metadata so a reclaimed worker can reconcile uncertainty."""
        with self._database.connection() as connection:
            exists = connection.execute(
                "SELECT 1 FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if exists is None:
                raise TaskNotFound(task_id)
            rows = connection.execute(
                "SELECT * FROM task_effects WHERE task_id = ? ORDER BY created_at, effect_id",
                (task_id,),
            ).fetchall()
        return tuple(self._effect_from_row(row) for row in rows)

    def get(
        self,
        task_id: str,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> TaskRecord:
        with _connection_scope(self._database, connection) as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise TaskNotFound(task_id)
            return _to_record(row)


    def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        connection: sqlite3.Connection | None = None,
    ) -> tuple[TaskRecord, ...]:
        """Return a bounded page of full task records for trusted internal callers."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1000:
            raise ValueError("offset must be an integer between 0 and 1000")
        with _connection_scope(self._database, connection) as connection:
            rows = connection.execute(
                """SELECT * FROM tasks
                   ORDER BY created_at DESC, task_id DESC
                   LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
            return tuple(_to_record(row) for row in rows)


    def list_summaries(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        connection: sqlite3.Connection | None = None,
    ) -> tuple[TaskSummary, ...]:
        """Return bounded metadata only, avoiding private payload reads and JSON decoding."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1000:
            raise ValueError("offset must be an integer between 0 and 1000")
        with _connection_scope(self._database, connection) as connection:
            rows = connection.execute(
                """SELECT task_id, task_type, status, cancel_requested_at,
                          attempt_count, failure_code, created_at, updated_at
                   FROM tasks
                   ORDER BY created_at DESC, task_id DESC
                   LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
            return tuple(
                TaskSummary(
                    task_id=row["task_id"],
                    task_type=row["task_type"],
                    status=_logical_status(row),
                    attempt_count=int(row["attempt_count"]),
                    failure_code=row["failure_code"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            )


    def _finish_with_lease(
        self,
        *,
        task_id: str,
        lease_token: str,
        new_status: TaskStatus,
        failure_code: str | None = None,
    ) -> TaskRecord:
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            lease = self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now
            )
            blocked_statuses = (
                ("IN_FLIGHT", "OUTCOME_UNKNOWN", "NOT_COMMITTED")
                if new_status is TaskStatus.COMPLETED
                else ("IN_FLIGHT", "OUTCOME_UNKNOWN", None)
            )
            unresolved = connection.execute(
                """SELECT 1 FROM task_effects WHERE task_id = ?
                   AND status IN (?, ?, ?) LIMIT 1""",
                (task_id, *blocked_statuses),
            ).fetchone()
            if unresolved is not None:
                raise TaskConflict("task has an external effect requiring reconciliation")
            cursor = connection.execute(
                """UPDATE tasks SET status=?, failure_code=?, lease_token_hash=NULL,
                   lease_expires_at=NULL, worker_id=NULL, updated_at=?
                   WHERE task_id=? AND status='running' AND lease_generation=?
                     AND lease_token_hash=?""",
                (new_status.value, failure_code, now, task_id,
                 lease["lease_generation"], lease["lease_token_hash"]),
            )
            if cursor.rowcount != 1:
                raise TaskLeaseLost("worker lease changed while finishing task")
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'running', ?, ?)""",
                (task_id, new_status.value, now),
            )
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            assert row is not None
            return _to_record(row)



    def complete(self, *, task_id: str, lease_token: str) -> TaskRecord:
        """Commit success exactly once for the current, reconciled worker lease."""
        return self._finish_with_lease(
            task_id=task_id, lease_token=lease_token, new_status=TaskStatus.COMPLETED
        )

    def fail(
        self, *, task_id: str, lease_token: str, failure_code: str
    ) -> TaskRecord:
        """Commit a bounded failure code for the current worker lease."""
        if not isinstance(failure_code, str) or not _FAILURE_CODE.fullmatch(failure_code):
            raise ValueError("failed tasks require a bounded machine-readable failure_code")
        return self._finish_with_lease(
            task_id=task_id, lease_token=lease_token,
            new_status=TaskStatus.FAILED, failure_code=failure_code,
        )

    def cancel_running(
        self, *, task_id: str, lease_token: str
    ) -> TaskRecord:
        """Cancel a running task only under its active lease and without unresolved effects."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _utc_now()
            lease = self._require_active_lease(
                connection, task_id=task_id, lease_token=lease_token, now=now
            )
            unresolved = connection.execute(
                """SELECT 1 FROM task_effects WHERE task_id = ?
                   AND status IN ('IN_FLIGHT', 'OUTCOME_UNKNOWN') LIMIT 1""",
                (task_id,),
            ).fetchone()
            if unresolved is not None:
                raise TaskConflict("task has an external effect requiring reconciliation")
            cursor = connection.execute(
                """UPDATE tasks SET status='cancelled', lease_generation=lease_generation+1,
                   lease_token_hash=NULL, lease_expires_at=NULL, worker_id=NULL,
                   failure_code=NULL, updated_at=?
                   WHERE task_id=? AND status='running' AND lease_generation=?
                     AND lease_token_hash=? AND lease_expires_at > ?""",
                (now, task_id, lease["lease_generation"], lease["lease_token_hash"], now),
            )
            if cursor.rowcount != 1:
                raise TaskLeaseLost("worker lease changed while cancelling task")
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'running', 'cancel_requested', ?)""",
                (task_id, now),
            )
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'cancel_requested', 'cancelled', ?)""",
                (task_id, now),
            )
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            assert row is not None
            return _to_record(row)



    def transition(
        self,
        *,
        task_id: str,
        expected_status: TaskStatus,
        new_status: TaskStatus,
        failure_code: str | None = None,
        connection: sqlite3.Connection | None = None,
    ) -> TaskRecord:
        if not isinstance(expected_status, TaskStatus) or not isinstance(new_status, TaskStatus):
            raise ValueError("task statuses must use TaskStatus values")
        if expected_status is TaskStatus.RUNNING or new_status is TaskStatus.RUNNING:
            raise InvalidTaskTransition(
                "running tasks must be claimed and finished with a valid worker lease"
            )
        if new_status not in _ALLOWED_TRANSITIONS[expected_status]:
            raise InvalidTaskTransition(
                f"transition from {expected_status.value} to {new_status.value} is not allowed"
            )
        if new_status is TaskStatus.FAILED:
            if not isinstance(failure_code, str) or not _FAILURE_CODE.fullmatch(failure_code):
                raise ValueError("failed tasks require a bounded machine-readable failure_code")
        elif failure_code is not None:
            raise ValueError("failure_code is only valid when transitioning to failed")

        with _connection_scope(self._database, connection, write=True) as connection:
            now_dt = _utc_now_datetime()
            now = now_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise TaskNotFound(task_id)
            current_status = TaskStatus(row["status"])
            if current_status is not expected_status:
                raise TaskConflict(
                    f"task state changed: expected {expected_status.value}, "
                    f"found {current_status.value}"
                )

            policy = self._retry_policy_for(row["task_type"])
            if (
                expected_status is TaskStatus.FAILED
                and new_status is TaskStatus.PENDING
                and int(row["attempt_count"]) >= policy.max_attempts
            ):
                raise TaskConflict("task exhausted its maximum attempt count")

            attempt_increment = 1 if new_status is TaskStatus.RUNNING else 0
            retry_at = None
            if expected_status is TaskStatus.FAILED and new_status is TaskStatus.PENDING:
                delay = _retry_backoff_seconds(int(row["attempt_count"]), policy)
                retry_at = (
                    now_dt + timedelta(seconds=delay)
                ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            cursor = connection.execute(
                """
                UPDATE tasks
                SET status = ?, attempt_count = attempt_count + ?,
                    failure_code = ?, lease_token_hash = NULL,
                    lease_expires_at = ?, worker_id = NULL, updated_at = ?
                WHERE task_id = ? AND status = ?
                """,
                (
                    new_status.value,
                    attempt_increment,
                    failure_code,
                    retry_at,
                    now,
                    task_id,
                    expected_status.value,
                ),
            )
            if cursor.rowcount != 1:
                raise TaskConflict("task state changed during transition")

            connection.execute(
                """
                INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                VALUES (?, ?, ?, ?)
                """,
                (task_id, expected_status.value, new_status.value, now),
            )
            updated = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            assert updated is not None
            return _to_record(updated)



    def events(
        self,
        task_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
        connection: sqlite3.Connection | None = None,
    ) -> tuple[TaskStateEvent, ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("task event limit must be between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1000:
            raise ValueError("task event offset must be between 0 and 1000")
        with _connection_scope(self._database, connection) as connection:
            exists = connection.execute(
                "SELECT 1 FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if exists is None:
                raise TaskNotFound(task_id)
            rows = connection.execute(
                """
                SELECT event_id, task_id, from_status, to_status, occurred_at
                FROM task_state_events
                WHERE task_id = ?
                ORDER BY event_id
                LIMIT ? OFFSET ?
                """,
                (task_id, limit, offset),
            ).fetchall()
            return tuple(
                TaskStateEvent(
                    event_id=int(row["event_id"]),
                    task_id=row["task_id"],
                    from_status=TaskStatus(row["from_status"]) if row["from_status"] else None,
                    to_status=TaskStatus(row["to_status"]),
                    occurred_at=row["occurred_at"],
                )
                for row in rows
            )
