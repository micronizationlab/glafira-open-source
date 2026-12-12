"""Atomic application of shared project and task operations."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .operations import OperationConflict, OperationJournal, OperationRecord

_CHANGE_LOG_RETENTION_LIMIT = 10_000
_CHANGE_LOG_RETENTION_BYTES = 16 * 1024 * 1024
_PROJECT_PUBLIC_FIELDS = frozenset({"name", "description"})
_TASK_PUBLIC_FIELDS = frozenset({"title", "description", "project_id", "status", "due_at", "labels"})


def _append_shared_change(
    connection: sqlite3.Connection,
    *,
    domain: str,
    aggregate_id: str,
    change_type: str,
    version: int,
    payload: dict[str, Any],
    created_at: str,
    updated_at: str,
) -> int:
    """Append one immutable change and compact only a contiguous old prefix."""
    allowed = _PROJECT_PUBLIC_FIELDS if domain == "projects" else _TASK_PUBLIC_FIELDS
    public_payload = {key: value for key, value in payload.items() if key in allowed}
    payload_json = json.dumps(
        public_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    inserted = connection.execute(
        """INSERT INTO shared_change_log(
               domain, aggregate_id, change_type, version, payload_json,
               created_at, updated_at, occurred_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (domain, aggregate_id, change_type, version, payload_json,
         created_at, updated_at, _stamp()),
    )
    payload_bytes = len(payload_json.encode("utf-8"))
    metadata = connection.execute(
        """SELECT retained_floor_sequence, retained_event_count, retained_payload_bytes
           FROM shared_change_feed_metadata WHERE singleton_id=1"""
    ).fetchone()
    if metadata is None:
        raise RuntimeError("shared change-feed metadata is missing")
    retained_count = int(metadata["retained_event_count"]) + 1
    retained_bytes = int(metadata["retained_payload_bytes"]) + payload_bytes
    floor = int(metadata["retained_floor_sequence"])
    if retained_count > _CHANGE_LOG_RETENTION_LIMIT or retained_bytes > _CHANGE_LOG_RETENTION_BYTES:
        evict_count = 0
        evict_bytes = 0
        cutoff: int | None = None
        for row in connection.execute(
            """SELECT sequence, length(CAST(payload_json AS BLOB)) AS payload_bytes
               FROM shared_change_log ORDER BY sequence"""
        ):
            if (
                retained_count - evict_count <= _CHANGE_LOG_RETENTION_LIMIT
                and retained_bytes - evict_bytes <= _CHANGE_LOG_RETENTION_BYTES
            ):
                break
            cutoff = int(row["sequence"])
            evict_count += 1
            evict_bytes += int(row["payload_bytes"])
        if cutoff is not None:
            connection.execute("DELETE FROM shared_change_log WHERE sequence<=?", (cutoff,))
            retained_count -= evict_count
            retained_bytes -= evict_bytes
            floor = max(floor, cutoff + 1)
    connection.execute(
        """UPDATE shared_change_feed_metadata
           SET retained_floor_sequence=?, retained_event_count=?, retained_payload_bytes=?
           WHERE singleton_id=1""",
        (floor, retained_count, retained_bytes),
    )
    return int(inserted.lastrowid)


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def apply_shared_entity_operation(
    connection: sqlite3.Connection, operation: OperationRecord
) -> dict[str, Any]:
    """Apply one allowlisted project/task mutation inside the journal transaction."""
    if operation.domain not in {"projects", "tasks"}:
        raise ValueError("only shared projects and tasks can be applied")
    expected_prefix = "project." if operation.domain == "projects" else "task."
    if not operation.operation_type.startswith(expected_prefix):
        raise ValueError("operation type does not match its domain")

    existing = connection.execute(
        "SELECT version, payload_json, created_at FROM shared_entities "
        "WHERE domain=? AND aggregate_id=?",
        (operation.domain, operation.aggregate_id),
    ).fetchone()
    now = _stamp()

    if operation.operation_type.endswith(".create"):
        if existing is not None or operation.base_version != 0:
            raise OperationConflict("shared entity already exists or create base version is stale")
        payload = dict(operation.payload)
        if operation.domain == "projects":
            payload.setdefault("description", "")
        else:
            payload.setdefault("description", "")
            payload.setdefault("status", "todo")
            payload.setdefault("labels", [])
            project_id = payload.get("project_id")
            if project_id is not None and connection.execute(
                "SELECT 1 FROM shared_entities WHERE domain='projects' AND aggregate_id=?",
                (project_id,),
            ).fetchone() is None:
                raise OperationConflict("referenced project does not exist")
        connection.execute(
            """INSERT INTO shared_entities(
                   domain, aggregate_id, version, payload_json, created_at, updated_at
               ) VALUES (?, ?, 1, ?, ?, ?)""",
            (
                operation.domain,
                operation.aggregate_id,
                json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                now,
                now,
            ),
        )
        _append_shared_change(
            connection,
            domain=operation.domain,
            aggregate_id=operation.aggregate_id,
            change_type="upsert",
            version=1,
            payload=payload,
            created_at=now,
            updated_at=now,
        )
        return {"domain": operation.domain, "aggregate_id": operation.aggregate_id, "version": 1}

    if existing is None or int(existing["version"]) != operation.base_version:
        raise OperationConflict("shared entity base version is stale or entity is missing")

    if operation.operation_type.endswith(".update"):
        payload = json.loads(str(existing["payload_json"]))
        payload.update(operation.payload)
        project_id = payload.get("project_id")
        if operation.domain == "tasks" and project_id is not None and connection.execute(
            "SELECT 1 FROM shared_entities WHERE domain='projects' AND aggregate_id=?",
            (project_id,),
        ).fetchone() is None:
            raise OperationConflict("referenced project does not exist")
        next_version = operation.base_version + 1
        connection.execute(
            """UPDATE shared_entities SET version=?, payload_json=?, updated_at=?
               WHERE domain=? AND aggregate_id=? AND version=?""",
            (
                next_version,
                json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                now,
                operation.domain,
                operation.aggregate_id,
                operation.base_version,
            ),
        )
        _append_shared_change(
            connection,
            domain=operation.domain,
            aggregate_id=operation.aggregate_id,
            change_type="upsert",
            version=next_version,
            payload=payload,
            created_at=str(existing["created_at"]),
            updated_at=now,
        )
        return {
            "domain": operation.domain,
            "aggregate_id": operation.aggregate_id,
            "version": next_version,
        }

    if operation.operation_type.endswith(".delete"):
        if operation.domain == "projects":
            linked_tasks = connection.execute(
                """SELECT 1 FROM shared_entities
                   WHERE domain='tasks' AND json_extract(payload_json, '$.project_id')=?
                   LIMIT 1""",
                (operation.aggregate_id,),
            ).fetchone()
            if linked_tasks is not None:
                raise OperationConflict("project still has linked tasks")
        connection.execute(
            "DELETE FROM shared_entities WHERE domain=? AND aggregate_id=? AND version=?",
            (operation.domain, operation.aggregate_id, operation.base_version),
        )
        OperationJournal.add_tombstone(connection, operation)
        redacted_stats = connection.execute(
            """SELECT COALESCE(SUM(length(CAST(payload_json AS BLOB))-2), 0) AS redacted_bytes,
                      COALESCE(MAX(sequence), 0) AS last_redacted_sequence
               FROM shared_change_log
               WHERE domain=? AND aggregate_id=? AND change_type='upsert'""",
            (operation.domain, operation.aggregate_id),
        ).fetchone()
        redacted_bytes = int(redacted_stats["redacted_bytes"])
        last_redacted_sequence = int(redacted_stats["last_redacted_sequence"])
        # Erase deleted entity payloads, but never rewrite historical event
        # types or sequence numbers. Cursors that could observe redacted
        # upserts are invalidated by advancing the global retained floor below.
        connection.execute(
            """UPDATE shared_change_log SET payload_json='{}'
               WHERE domain=? AND aggregate_id=? AND change_type='upsert'""",
            (operation.domain, operation.aggregate_id),
        )
        connection.execute(
            """UPDATE shared_change_feed_metadata
               SET retained_payload_bytes=MAX(0, retained_payload_bytes-?)
               WHERE singleton_id=1""",
            (redacted_bytes,),
        )
        delete_sequence = _append_shared_change(
            connection,
            domain=operation.domain,
            aggregate_id=operation.aggregate_id,
            change_type="delete",
            version=operation.base_version + 1,
            payload={},
            created_at=str(existing["created_at"]),
            updated_at=now,
        )
        # Invalidate only cursors that predate the last redacted upsert.
        # A cursor immediately before this delete must still be able to read
        # the delete event incrementally instead of being forced to resnapshot.
        connection.execute(
            """UPDATE shared_change_feed_metadata
               SET retained_floor_sequence=MAX(retained_floor_sequence, ?)
               WHERE singleton_id=1""",
            (last_redacted_sequence + 1,),
        )
        return {
            "domain": operation.domain,
            "aggregate_id": operation.aggregate_id,
            "deleted": True,
            "version": operation.base_version + 1,
        }

    raise ValueError("unsupported shared operation")
