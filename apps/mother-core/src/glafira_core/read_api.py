"""Owner-authorized, allowlisted reads of Stage 1 shared projects and tasks."""
from __future__ import annotations

import base64
import ipaddress
import json
import re
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response

from .identity import IdentityStore

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CURSOR_LIMIT = 512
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
    client = request.client
    if client is None:
        raise HTTPException(status_code=403, detail="Owner reads are loopback-only")
    try:
        address = ipaddress.ip_address(client.host)
    except ValueError as error:
        raise HTTPException(status_code=403, detail="Owner reads are loopback-only") from error
    loopback = address.is_loopback or (
        isinstance(address, ipaddress.IPv6Address)
        and address.ipv4_mapped is not None
        and address.ipv4_mapped.is_loopback
    )
    if not loopback:
        raise HTTPException(status_code=403, detail="Owner reads are loopback-only")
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
