"""Owner-only HTTP boundary for the local persistent memory domain."""
from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .owner_memory import (
    MAX_CONTENT_CHARS,
    MAX_SOURCE_LABEL_CHARS,
    MAX_SOURCE_REFERENCE_CHARS,
    MAX_TITLE_CHARS,
    MemoryConflict,
    MemoryNotFound,
    OwnerMemoryRepository,
)
from .tasks_api import (
    _authorize_owner,
    _bearer,
    _database,
    _execute_owner_task,
    _read_bounded_body,
)


class _MemoryRateLimiter:
    """A small process-local sliding window shared by every memory route."""

    def __init__(self, *, max_requests: int = 120, window_seconds: float = 60.0) -> None:
        if type(max_requests) is not int or max_requests < 1:
            raise ValueError("max_requests must be positive")
        if type(window_seconds) not in (int, float) or window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._max_requests = max_requests
        self._window_seconds = float(window_seconds)
        self._events: deque[float] = deque()
        self._lock = Lock()

    def check(self) -> None:
        now = time.monotonic()
        with self._lock:
            cutoff = now - self._window_seconds
            while self._events and self._events[0] <= cutoff:
                self._events.popleft()
            if len(self._events) >= self._max_requests:
                retry_after = max(1, int(self._events[0] + self._window_seconds - now + 0.999))
                raise HTTPException(
                    status_code=429,
                    detail="Owner memory request rate limit exceeded",
                    headers={"Retry-After": str(retry_after)},
                )
            self._events.append(now)


class _StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MemoryCreateBody(_StrictBody):
    title: str = Field(min_length=1, max_length=MAX_TITLE_CHARS)
    content: str = Field(min_length=1, max_length=MAX_CONTENT_CHARS)
    source_label: str | None = Field(default=None, max_length=MAX_SOURCE_LABEL_CHARS)
    source_reference: str | None = Field(default=None, max_length=MAX_SOURCE_REFERENCE_CHARS)


class MemoryUpdateBody(MemoryCreateBody):
    expected_version: int = Field(ge=1)


class MemoryRollbackBody(_StrictBody):
    expected_version: int = Field(ge=1)
    target_version: int = Field(ge=1)


class MemoryDeleteBody(_StrictBody):
    expected_version: int = Field(ge=1)


class MemoryPurgeBody(_StrictBody):
    expected_version: int = Field(ge=1)
    confirmation: str = Field(pattern=r"^PERMANENTLY PURGE$")


async def _authorize_and_rate_limit(request: Request, authorization: str | None, limiter: _MemoryRateLimiter) -> str:
    token = _bearer(authorization)
    await _authorize_owner(request, token)
    limiter.check()
    return token


def _parse_body(model, raw: bytes):
    try:
        return model.model_validate_json(raw)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail="Memory request is invalid") from None


def _raise_memory_error(error: Exception) -> None:
    if isinstance(error, MemoryNotFound):
        raise HTTPException(status_code=404, detail="Memory entry or version not found") from error
    if isinstance(error, MemoryConflict):
        raise HTTPException(status_code=409, detail="Memory state conflicts with the requested operation") from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=422, detail="Memory request is invalid") from error
    raise error


def _entry_payload(record) -> dict[str, Any]:
    return {
        "memory_id": record.memory_id,
        "title": record.title,
        "content": record.content,
        "source_label": record.source_label,
        "source_reference": record.source_reference,
        "version": record.version,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
        "deleted_at": record.deleted_at,
    }


def _summary_payload(record) -> dict[str, Any]:
    return {
        "memory_id": record.memory_id,
        "title": record.title,
        "source_label": record.source_label,
        "source_reference": record.source_reference,
        "version": record.version,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def _version_payload(record) -> dict[str, Any]:
    return {
        "memory_id": record.memory_id,
        "version": record.version,
        "title": record.title,
        "content": record.content,
        "source_label": record.source_label,
        "source_reference": record.source_reference,
        "change_type": record.change_type,
        "created_at": record.created_at,
    }


def create_owner_memory_router() -> APIRouter:
    limiter = _MemoryRateLimiter()
    router = APIRouter()

    @router.post("/owner/v1/memory")
    async def create_memory(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        body = _parse_body(MemoryCreateBody, await _read_bounded_body(request))
        repository = OwnerMemoryRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request, token,
                lambda connection: repository.create(
                    title=body.title, content=body.content,
                    source_label=body.source_label, source_reference=body.source_reference,
                    connection=connection,
                ),
                write=True,
            )
        except (MemoryNotFound, MemoryConflict, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _entry_payload(record)

    @router.get("/owner/v1/memory")
    async def list_memory(
        request: Request,
        response: Response,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=1000),
        query: str | None = Query(default=None, min_length=1, max_length=128),
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        repository = OwnerMemoryRepository(_database(request))
        try:
            records = await _execute_owner_task(
                request, token,
                lambda connection: repository.list(
                    query=query, limit=limit, offset=offset, connection=connection
                ),
                write=False,
            )
        except ValueError as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return {
            "items": [_summary_payload(record) for record in records],
            "limit": limit,
            "offset": offset,
        }

    @router.get("/owner/v1/memory/{memory_id}")
    async def get_memory(
        memory_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        repository = OwnerMemoryRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request, token,
                lambda connection: repository.get(memory_id, connection=connection),
                write=False,
            )
        except (MemoryNotFound, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _entry_payload(record)

    @router.get("/owner/v1/memory/{memory_id}/versions")
    async def list_memory_versions(
        memory_id: str,
        request: Request,
        response: Response,
        limit: int = Query(default=100, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=1000),
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        repository = OwnerMemoryRepository(_database(request))
        try:
            records = await _execute_owner_task(
                request, token,
                lambda connection: repository.versions(
                    memory_id, limit=limit, offset=offset, connection=connection
                ),
                write=False,
            )
        except (MemoryNotFound, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return {"items": [_version_payload(record) for record in records]}

    @router.put("/owner/v1/memory/{memory_id}")
    async def update_memory(
        memory_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        body = _parse_body(MemoryUpdateBody, await _read_bounded_body(request))
        repository = OwnerMemoryRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request, token,
                lambda connection: repository.update(
                    memory_id, expected_version=body.expected_version,
                    title=body.title, content=body.content,
                    source_label=body.source_label, source_reference=body.source_reference,
                    connection=connection,
                ),
                write=True,
            )
        except (MemoryNotFound, MemoryConflict, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _entry_payload(record)

    @router.post("/owner/v1/memory/{memory_id}/rollback")
    async def rollback_memory(
        memory_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        body = _parse_body(MemoryRollbackBody, await _read_bounded_body(request))
        repository = OwnerMemoryRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request, token,
                lambda connection: repository.rollback(
                    memory_id, expected_version=body.expected_version,
                    target_version=body.target_version, connection=connection,
                ),
                write=True,
            )
        except (MemoryNotFound, MemoryConflict, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _entry_payload(record)

    @router.delete("/owner/v1/memory/{memory_id}")
    async def delete_memory(
        memory_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        body = _parse_body(MemoryDeleteBody, await _read_bounded_body(request))
        repository = OwnerMemoryRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request, token,
                lambda connection: repository.delete(
                    memory_id, expected_version=body.expected_version, connection=connection
                ),
                write=True,
            )
        except (MemoryNotFound, MemoryConflict, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _entry_payload(record)

    @router.post("/owner/v1/memory/{memory_id}/purge")
    async def purge_memory(
        memory_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = await _authorize_and_rate_limit(request, authorization, limiter)
        body = _parse_body(MemoryPurgeBody, await _read_bounded_body(request))
        repository = OwnerMemoryRepository(_database(request))
        try:
            await _execute_owner_task(
                request, token,
                lambda connection: repository.purge(
                    memory_id, expected_version=body.expected_version,
                    confirmation=body.confirmation, connection=connection,
                ),
                write=True,
            )
        except (MemoryNotFound, MemoryConflict, ValueError) as error:
            _raise_memory_error(error)
        response.headers["Cache-Control"] = "no-store"
        return {"memory_id": memory_id, "status": "permanently_purged"}

    return router
