"""Atomic application of shared project and task operations."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .operations import OperationConflict, OperationJournal, OperationRecord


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
        return {
            "domain": operation.domain,
            "aggregate_id": operation.aggregate_id,
            "deleted": True,
            "version": operation.base_version + 1,
        }

    raise ValueError("unsupported shared operation")
