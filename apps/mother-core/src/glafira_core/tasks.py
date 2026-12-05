"""Durable local task records and state transitions.

This repository is deliberately not exposed through HTTP until owner/device
authentication and authorization are implemented.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Mapping

from .database import Database


_FAILURE_CODE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_ALLOWED_TRANSITIONS: dict["TaskStatus", frozenset["TaskStatus"]] = {}


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_ALLOWED_TRANSITIONS = {
    TaskStatus.PENDING: frozenset({TaskStatus.RUNNING, TaskStatus.CANCELLED}),
    TaskStatus.RUNNING: frozenset(
        {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.FAILED: frozenset({TaskStatus.PENDING}),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


class TaskNotFound(LookupError):
    """Raised when a task identifier does not exist."""


class TaskConflict(RuntimeError):
    """Raised for idempotency-key reuse or stale task updates."""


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
class TaskStateEvent:
    event_id: int
    task_id: str
    from_status: TaskStatus | None
    to_status: TaskStatus
    occurred_at: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _required_text(value: str, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{field} must be a non-empty string of at most {maximum} characters")
    return value


def _canonical_payload(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise ValueError("task payload must be a JSON object")
    try:
        encoded = json.dumps(
            payload,
            ensure_ascii=False,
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


def _to_record(row: sqlite3.Row) -> TaskRecord:
    return TaskRecord(
        task_id=row["task_id"],
        idempotency_key=row["idempotency_key"],
        task_type=row["task_type"],
        payload=json.loads(row["payload_json"]),
        status=TaskStatus(row["status"]),
        attempt_count=int(row["attempt_count"]),
        failure_code=row["failure_code"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class TaskRepository:
    """SQLite-backed task state store with atomic, idempotent transitions."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def create(
        self,
        *,
        task_id: str,
        idempotency_key: str,
        task_type: str,
        payload: Mapping[str, Any],
    ) -> TaskRecord:
        task_id = _required_text(task_id, "task_id", 128)
        idempotency_key = _required_text(idempotency_key, "idempotency_key", 128)
        task_type = _required_text(task_type, "task_type", 64)
        payload_json = _canonical_payload(payload)
        now = _utc_now()

        try:
            with self._database.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                existing = connection.execute(
                    "SELECT * FROM tasks WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if existing is not None:
                    if (
                        existing["task_id"] == task_id
                        and existing["task_type"] == task_type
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

    def get(self, task_id: str) -> TaskRecord:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            raise TaskNotFound(task_id)
        return _to_record(row)

    def transition(
        self,
        *,
        task_id: str,
        expected_status: TaskStatus,
        new_status: TaskStatus,
        failure_code: str | None = None,
    ) -> TaskRecord:
        if not isinstance(expected_status, TaskStatus) or not isinstance(new_status, TaskStatus):
            raise ValueError("task statuses must use TaskStatus values")
        if new_status not in _ALLOWED_TRANSITIONS[expected_status]:
            raise InvalidTaskTransition(
                f"transition from {expected_status.value} to {new_status.value} is not allowed"
            )
        if new_status is TaskStatus.FAILED:
            if not isinstance(failure_code, str) or not _FAILURE_CODE.fullmatch(failure_code):
                raise ValueError("failed tasks require a bounded machine-readable failure_code")
        elif failure_code is not None:
            raise ValueError("failure_code is only valid when transitioning to failed")

        now = _utc_now()
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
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

            attempt_increment = 1 if new_status is TaskStatus.RUNNING else 0
            cursor = connection.execute(
                """
                UPDATE tasks
                SET status = ?, attempt_count = attempt_count + ?,
                    failure_code = ?, updated_at = ?
                WHERE task_id = ? AND status = ?
                """,
                (
                    new_status.value,
                    attempt_increment,
                    failure_code,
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

    def events(self, task_id: str) -> tuple[TaskStateEvent, ...]:
        with self._database.connection() as connection:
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
                """,
                (task_id,),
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
