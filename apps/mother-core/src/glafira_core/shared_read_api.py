"""Authenticated, allowlisted reads for Stage 1 shared projects and tasks."""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response

from .identity import IdentityStore

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_READ_SLOTS = threading.BoundedSemaphore(4)
_READ_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-shared-reads")
_FIELDS = {
    "projects": frozenset({"name", "description"}),
    "tasks": frozenset({"title", "description", "project_id", "status", "due_at", "labels"}),
}


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


async def _run_bounded(function, *args):
    if not _READ_SLOTS.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Shared read capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        )
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(_READ_EXECUTOR, partial(function, *args))
    except BaseException:
        _READ_SLOTS.release()
        raise

    def release(completed: asyncio.Future) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            _READ_SLOTS.release()

    future.add_done_callback(release)
    try:
        return await asyncio.shield(future)
    except sqlite3.OperationalError as error:
        message = str(error).lower()
        if "locked" in message or "busy" in message:
            raise HTTPException(
                status_code=503,
                detail="Core database is temporarily busy",
                headers={"Retry-After": "1"},
            ) from error
        raise


def _public_record(row, domain: str) -> dict:
    try:
        payload = json.loads(str(row["payload_json"]))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Shared data is unavailable") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=503, detail="Shared data is unavailable")
    filtered = {key: value for key, value in payload.items() if key in _FIELDS[domain]}
    return {
        "id": str(row["aggregate_id"]),
        "version": int(row["version"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
        **filtered,
    }


def _list_entities(database, domain: str, limit: int, offset: int) -> list[dict]:
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT aggregate_id, version, payload_json, created_at, updated_at
               FROM shared_entities WHERE domain=?
               ORDER BY updated_at DESC, aggregate_id ASC LIMIT ? OFFSET ?""",
            (domain, limit + 1, offset),
        ).fetchall()
    return [_public_record(row, domain) for row in rows]


def _get_entity(database, domain: str, aggregate_id: str) -> dict | None:
    with database.connection() as connection:
        row = connection.execute(
            """SELECT aggregate_id, version, payload_json, created_at, updated_at
               FROM shared_entities WHERE domain=? AND aggregate_id=?""",
            (domain, aggregate_id),
        ).fetchone()
    return _public_record(row, domain) if row is not None else None


def create_shared_read_router() -> APIRouter:
    router = APIRouter()

    async def authorize(request: Request, authorization: str | None, domain: str) -> None:
        token = _bearer(authorization)
        identity = IdentityStore(request.app.state.database)
        session = await _run_bounded(identity.get_device_session, token)
        if session is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        if not await _run_bounded(
            identity.device_session_has_scope, token, f"device:{domain}:read"
        ):
            raise HTTPException(status_code=403, detail="Shared data read access is not granted")

    async def list_domain(
        domain: str,
        request: Request,
        response: Response,
        authorization: str | None,
        limit: int,
        offset: int,
    ):
        response.headers["Cache-Control"] = "no-store"
        await authorize(request, authorization, domain)
        rows = await _run_bounded(
            _list_entities, request.app.state.database, domain, limit, offset
        )
        has_more = len(rows) > limit
        return {
            "domain": domain,
            "freshness": "current",
            "items": rows[:limit],
            "limit": limit,
            "offset": offset,
            "has_more": has_more,
        }

    async def get_domain(
        domain: str,
        aggregate_id: str,
        request: Request,
        response: Response,
        authorization: str | None,
    ):
        response.headers["Cache-Control"] = "no-store"
        if not _ID.fullmatch(aggregate_id):
            raise HTTPException(status_code=404, detail="Shared record not found")
        await authorize(request, authorization, domain)
        record = await _run_bounded(
            _get_entity, request.app.state.database, domain, aggregate_id
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Shared record not found")
        return {"domain": domain, "freshness": "current", "item": record}

    @router.get("/bridge/v1/projects")
    async def list_projects(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=10000),
    ):
        return await list_domain("projects", request, response, authorization, limit, offset)

    @router.get("/bridge/v1/projects/{aggregate_id}")
    async def get_project(
        aggregate_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return await get_domain("projects", aggregate_id, request, response, authorization)

    @router.get("/bridge/v1/tasks")
    async def list_tasks(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=10000),
    ):
        return await list_domain("tasks", request, response, authorization, limit, offset)

    @router.get("/bridge/v1/tasks/{aggregate_id}")
    async def get_task(
        aggregate_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return await get_domain("tasks", aggregate_id, request, response, authorization)

    return router
