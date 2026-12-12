"""Owner-authorized, allowlisted reads of Stage 1 shared projects and tasks."""
from __future__ import annotations

import base64
import json
import re
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response

from .identity import IdentityStore

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CURSOR_LIMIT = 512
_CHANGE_CURSOR_VERSION = 2
_FEED_GENERATION_RE = re.compile(r"^[0-9a-f]{32}$")
_MAX_CHANGE_PAGE_SIZE = 500
_MAX_SNAPSHOT_RECORDS = 5_000
_MAX_SNAPSHOT_PAYLOAD_BYTES = 4 * 1024 * 1024
_PROJECT_FIELDS = frozenset({"name", "description"})
_TASK_FIELDS = frozenset({"title", "description", "project_id", "status", "due_at", "labels"})


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def _authorize(connection: sqlite3.Connection, request: Request, authorization: str | None) -> None:
    token = _bearer(authorization)
    identity = IdentityStore(request.app.state.database)
    if identity.get_device_session_in_connection(connection, token) is None:
        raise HTTPException(status_code=401, detail="Device session is invalid or expired")
    if not identity.device_session_has_scope_in_connection(
        connection, token, "device:projects:read"
    ):
        raise HTTPException(status_code=403, detail="Shared project and task read access is not granted")


def _authorize_owner(
    connection: sqlite3.Connection, request: Request, authorization: str | None
) -> None:
    token = _bearer(authorization)
    identity = IdentityStore(request.app.state.database)
    if not identity.owner_session_is_valid_in_connection(connection, token):
        raise HTTPException(status_code=401, detail="Owner session is invalid or expired")


def _encode_cursor(domain: str, created_at: str, aggregate_id: str) -> str:
    payload = json.dumps([domain, created_at, aggregate_id], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_cursor(value: str | None, domain: str) -> tuple[str, str] | None:
    if value is None:
        return None
    if (
        not isinstance(value, str) or not value or len(value) > _CURSOR_LIMIT
        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for character in value)
    ):
        raise HTTPException(status_code=400, detail="Invalid page cursor")
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
        payload = json.loads(decoded.decode("utf-8"))
        if (
            not isinstance(payload, list) or len(payload) != 3
            or payload[0] != domain
            or not isinstance(payload[1], str) or len(payload[1]) > 40
            or not isinstance(payload[2], str) or not _ID_RE.fullmatch(payload[2])
        ):
            raise ValueError
        parsed = datetime.fromisoformat(payload[1].replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
        return payload[1], payload[2]
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid page cursor") from error


def _encode_change_cursor(
    domain: str, feed_generation: str, after_sequence: int, through_sequence: int
) -> str:
    payload = json.dumps(
        [_CHANGE_CURSOR_VERSION, domain, feed_generation, after_sequence, through_sequence],
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_change_cursor(
    value: str | None, domain: str
) -> tuple[str | None, int, int] | None:
    if value is None:
        return None
    if (
        not isinstance(value, str) or not value or len(value) > _CURSOR_LIMIT
        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
               for character in value)
    ):
        raise HTTPException(status_code=400, detail="Invalid change cursor")
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
        payload = json.loads(decoded.decode("utf-8"))
        if not isinstance(payload, list) or len(payload) < 2 or payload[1] != domain:
            raise ValueError
        version = payload[0]
        if isinstance(version, bool):
            raise ValueError
        if version == 1 and len(payload) == 4:
            generation: str | None = None
            after_sequence, through_sequence = payload[2], payload[3]
        elif version == _CHANGE_CURSOR_VERSION and len(payload) == 5:
            generation = payload[2]
            after_sequence, through_sequence = payload[3], payload[4]
            if not isinstance(generation, str) or not _FEED_GENERATION_RE.fullmatch(generation):
                raise ValueError
        else:
            raise ValueError
        if (
            isinstance(after_sequence, bool) or not isinstance(after_sequence, int) or after_sequence < 0
            or isinstance(through_sequence, bool) or not isinstance(through_sequence, int)
            or through_sequence < 0 or after_sequence > through_sequence
        ):
            raise ValueError
        return generation, after_sequence, through_sequence
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid change cursor") from error


def _public_entity(row: sqlite3.Row, domain: str) -> dict:
    try:
        payload = json.loads(str(row["payload_json"]))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Core shared data is unavailable") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=503, detail="Core shared data is unavailable")
    allowed = _PROJECT_FIELDS if domain == "projects" else _TASK_FIELDS
    item = {
        "id": str(row["aggregate_id"]),
        "version": int(row["version"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }
    string_fields = (
        {"name", "description"} if domain == "projects"
        else {"title", "description", "project_id", "status", "due_at"}
    )
    for key in allowed:
        if key not in payload:
            continue
        value = payload[key]
        if key in string_fields and not isinstance(value, str):
            raise HTTPException(status_code=503, detail="Core shared data is unavailable")
        if key == "labels" and (
            not isinstance(value, list)
            or len(value) > 64
            or any(not isinstance(label, str) or not label.strip() or len(label) > 128 for label in value)
        ):
            raise HTTPException(status_code=503, detail="Core shared data is unavailable")
        item[key] = value
    return item


def create_shared_read_router() -> APIRouter:
    router = APIRouter()

    def list_entities(
        domain: str,
        request: Request,
        response: Response,
        authorization: str | None,
        limit: int,
        cursor: str | None,
        owner: bool = False,
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        after = _decode_cursor(cursor, domain)
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                if owner:
                    _authorize_owner(connection, request, authorization)
                else:
                    _authorize(connection, request, authorization)
                if after is None:
                    rows = connection.execute(
                        """SELECT aggregate_id, version, payload_json, created_at, updated_at
                           FROM shared_entities WHERE domain=?
                           ORDER BY created_at, aggregate_id LIMIT ?""",
                        (domain, limit + 1),
                    ).fetchall()
                else:
                    rows = connection.execute(
                        """SELECT aggregate_id, version, payload_json, created_at, updated_at
                           FROM shared_entities
                           WHERE domain=? AND (created_at>? OR (created_at=? AND aggregate_id>?))
                           ORDER BY created_at, aggregate_id LIMIT ?""",
                        (domain, after[0], after[0], after[1], limit + 1),
                    ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise
        has_more = len(rows) > limit
        page = rows[:limit]
        result = {"items": [_public_entity(row, domain) for row in page], "limit": limit}
        if has_more and page:
            last = page[-1]
            result["next_cursor"] = _encode_cursor(domain, str(last["created_at"]), str(last["aggregate_id"]))
        else:
            result["next_cursor"] = None
        return result

    def get_entity(
        domain: str,
        aggregate_id: str,
        request: Request,
        response: Response,
        authorization: str | None,
        owner: bool = False,
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        if not _ID_RE.fullmatch(aggregate_id):
            raise HTTPException(status_code=404, detail="Shared item not found")
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                if owner:
                    _authorize_owner(connection, request, authorization)
                else:
                    _authorize(connection, request, authorization)
                row = connection.execute(
                    """SELECT aggregate_id, version, payload_json, created_at, updated_at
                       FROM shared_entities WHERE domain=? AND aggregate_id=?""",
                    (domain, aggregate_id),
                ).fetchone()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise
        if row is None:
            raise HTTPException(status_code=404, detail="Shared item not found")
        return _public_entity(row, domain)


    @router.get("/bridge/v1/changes/{domain}")
    def list_changes(
        domain: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=100, ge=1, le=_MAX_CHANGE_PAGE_SIZE),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        response.headers["Cache-Control"] = "no-store"
        if domain not in {"projects", "tasks"}:
            raise HTTPException(status_code=404, detail="Shared change domain not found")
        decoded_cursor = _decode_change_cursor(cursor, domain)
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                _authorize(connection, request, authorization)
                metadata = connection.execute(
                    """SELECT retained_floor_sequence, baseline_required, feed_generation
                       FROM shared_change_feed_metadata WHERE singleton_id=1"""
                ).fetchone()
                if metadata is None:
                    raise HTTPException(status_code=503, detail="Shared change feed is unavailable")
                retained_floor = int(metadata["retained_floor_sequence"])
                feed_generation = str(metadata["feed_generation"])
                if not _FEED_GENERATION_RE.fullmatch(feed_generation):
                    raise HTTPException(status_code=503, detail="Shared change feed generation is unavailable")
                max_sequence = int(connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM shared_change_log"
                ).fetchone()[0])
                if decoded_cursor is None:
                    if bool(metadata["baseline_required"]):
                        raise HTTPException(
                            status_code=410,
                            detail="Initial shared-data snapshot required before incremental sync",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    after_sequence = 0
                    through_sequence = max_sequence
                else:
                    cursor_generation, after_sequence, through_sequence = decoded_cursor
                    if cursor_generation is None or cursor_generation != feed_generation:
                        raise HTTPException(
                            status_code=410,
                            detail="Change cursor belongs to a previous Core generation; request a full snapshot",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    if through_sequence > max_sequence:
                        raise HTTPException(
                            status_code=410,
                            detail="Change cursor is ahead of the restored Core watermark; request a full snapshot",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    # A completed cursor starts a new bounded window. An incomplete
                    # cursor retains its original watermark across all pages.
                    if after_sequence == through_sequence:
                        through_sequence = max_sequence
                if after_sequence < retained_floor - 1:
                    raise HTTPException(
                        status_code=410,
                        detail="Change cursor expired; request a full snapshot",
                        headers={"X-GLAFIRA-Resync": "required"},
                    )
                rows = connection.execute(
                    """SELECT sequence, domain, aggregate_id, change_type, version,
                              payload_json, created_at, updated_at, occurred_at
                       FROM shared_change_log
                       WHERE domain=? AND sequence>? AND sequence<=?
                       ORDER BY sequence LIMIT ?""",
                    (domain, after_sequence, through_sequence, limit + 1),
                ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise

        has_more = len(rows) > limit
        page = rows[:limit]
        items: list[dict] = []
        for row in page:
            sequence = int(row["sequence"])
            if row["change_type"] == "upsert":
                item = _public_entity(row, domain)
                item.update({"sequence": sequence, "domain": domain, "type": "upsert"})
            else:
                item = {
                    "sequence": sequence,
                    "domain": domain,
                    "id": str(row["aggregate_id"]),
                    "version": int(row["version"]),
                    "type": "delete",
                    "deleted_at": str(row["occurred_at"]),
                }
            items.append(item)
        next_after = int(page[-1]["sequence"]) if has_more and page else through_sequence
        return {
            "items": items,
            "limit": limit,
            "next_cursor": _encode_change_cursor(
                domain, feed_generation, next_after, through_sequence
            ),
            "window_watermark": through_sequence,
            "retained_floor_sequence": retained_floor,
            "complete": not has_more,
        }

    @router.get("/bridge/v1/snapshot")
    def shared_snapshot(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Return live entities and tombstones from one SQLite read snapshot."""
        response.headers["Cache-Control"] = "no-store"
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                _authorize(connection, request, authorization)
                watermark = int(connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM shared_change_log"
                ).fetchone()[0])
                metadata = connection.execute(
                    """SELECT retained_floor_sequence, feed_generation
                       FROM shared_change_feed_metadata WHERE singleton_id=1"""
                ).fetchone()
                if metadata is None:
                    raise HTTPException(status_code=503, detail="Shared change feed is unavailable")
                retained_floor = int(metadata["retained_floor_sequence"])
                feed_generation = str(metadata["feed_generation"])
                if not _FEED_GENERATION_RE.fullmatch(feed_generation):
                    raise HTTPException(status_code=503, detail="Shared change feed generation is unavailable")
                live_stats = connection.execute(
                    """SELECT COUNT(*) AS record_count,
                              COALESCE(SUM(length(CAST(payload_json AS BLOB))), 0) AS payload_bytes
                       FROM shared_entities"""
                ).fetchone()
                tombstone_count = int(connection.execute(
                    """SELECT COUNT(*) FROM operation_tombstones
                       WHERE domain IN ('projects', 'tasks')"""
                ).fetchone()[0])
                live_record_count = int(live_stats["record_count"])
                # Tombstones are small metadata records and are not charged
                # against the live-entity count cap. Their bytes remain inside
                # the total response budget so a long deletion history cannot
                # make the full-resync response unbounded.
                estimated_bytes = (
                    int(live_stats["payload_bytes"])
                    + live_record_count * 256
                    + tombstone_count * 128
                )
                if (
                    live_record_count > _MAX_SNAPSHOT_RECORDS
                    or estimated_bytes > _MAX_SNAPSHOT_PAYLOAD_BYTES
                ):
                    raise HTTPException(
                        status_code=413,
                        detail="Full snapshot exceeds the bounded record or payload limit",
                    )
                live_rows = connection.execute(
                    """SELECT domain, aggregate_id, version, payload_json, created_at, updated_at
                       FROM shared_entities
                       ORDER BY domain, created_at, aggregate_id"""
                ).fetchall()
                tombstone_rows = connection.execute(
                    """SELECT domain, aggregate_id, base_version, created_at
                       FROM operation_tombstones
                       WHERE domain IN ('projects', 'tasks')
                       ORDER BY domain, aggregate_id"""
                ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise

        projects = [
            _public_entity(row, "projects") for row in live_rows
            if row["domain"] == "projects"
        ]
        tasks = [
            _public_entity(row, "tasks") for row in live_rows
            if row["domain"] == "tasks"
        ]
        tombstones = [
            {
                "domain": str(row["domain"]),
                "id": str(row["aggregate_id"]),
                "version": int(row["base_version"]) + 1,
                "deleted_at": str(row["created_at"]),
            }
            for row in tombstone_rows
        ]
        return {
            "projects": projects,
            "tasks": tasks,
            "tombstones": tombstones,
            "watermark_sequence": watermark,
            "retained_floor_sequence": retained_floor,
            "cursors": {
                "projects": _encode_change_cursor(
                    "projects", feed_generation, watermark, watermark
                ),
                "tasks": _encode_change_cursor(
                    "tasks", feed_generation, watermark, watermark
                ),
            },
        }

    @router.get("/owner/v1/projects")
    def list_owner_projects(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("projects", request, response, authorization, limit, cursor, owner=True)

    @router.get("/owner/v1/projects/{project_id}")
    def get_owner_project(
        project_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("projects", project_id, request, response, authorization, owner=True)

    @router.get("/owner/v1/tasks")
    def list_owner_tasks(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("tasks", request, response, authorization, limit, cursor, owner=True)

    @router.get("/owner/v1/tasks/{task_id}")
    def get_owner_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("tasks", task_id, request, response, authorization, owner=True)

    @router.get("/bridge/v1/projects")
    def list_projects(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("projects", request, response, authorization, limit, cursor)

    @router.get("/bridge/v1/projects/{project_id}")
    def get_project(
        project_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("projects", project_id, request, response, authorization)

    @router.get("/bridge/v1/tasks")
    def list_tasks(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("tasks", request, response, authorization, limit, cursor)

    @router.get("/bridge/v1/tasks/{task_id}")
    def get_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("tasks", task_id, request, response, authorization)

    return router
