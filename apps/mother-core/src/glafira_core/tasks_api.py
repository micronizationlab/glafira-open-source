"""Owner-only, bounded management API for durable local tasks."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import uuid
from typing import Any, Callable

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .identity import IdentityStore
from .task_api_runtime import TaskApiCapacityError, TaskApiShuttingDown
from .tasks import (
    InvalidTaskTransition,
    TaskConflict,
    TaskNotFound,
    TaskRepository,
    TaskStatus,
)

_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_TASK_API_MAX_BODY_BYTES = 64 * 1024
_TASK_API_BODY_TIMEOUT_SECONDS = 10.0


class _OwnerSessionInvalid(RuntimeError):
    """The owner session was revoked before the task transaction committed."""


class TaskCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$",
    )
    task_type: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z][a-z0-9_.-]{0,63}$",
    )
    payload: dict[str, Any]


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


async def _run_bounded(request: Request, operation, *args, **kwargs):
    runtime = getattr(request.app.state, "task_api_runtime", None)
    if runtime is None:
        raise HTTPException(status_code=503, detail="Owner task API is unavailable")
    try:
        concurrent_future = runtime.submit(operation, *args, **kwargs)
    except TaskApiCapacityError as error:
        raise HTTPException(
            status_code=429,
            detail="Owner task API capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        ) from error
    except TaskApiShuttingDown as error:
        raise HTTPException(
            status_code=503,
            detail="Owner task API is shutting down",
            headers={"Retry-After": "1"},
        ) from error

    future = asyncio.wrap_future(concurrent_future)
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError as error:
        if concurrent_future.cancelled():
            raise HTTPException(
                status_code=503,
                detail="Owner task API is shutting down",
                headers={"Retry-After": "1"},
            ) from error
        raise
    except TaskApiShuttingDown as error:
        raise HTTPException(
            status_code=503,
            detail="Owner task API is shutting down",
            headers={"Retry-After": "1"},
        ) from error
    except sqlite3.OperationalError as error:
        message = str(error).lower()
        if "locked" in message or "busy" in message:
            raise HTTPException(
                status_code=503,
                detail="Core database is temporarily busy",
                headers={"Retry-After": "1"},
            ) from error
        raise


def _database(request: Request):
    database = getattr(request.app.state, "database", None)
    if database is None:
        raise HTTPException(status_code=503, detail="Core database is unavailable")
    return database


def _owner_session_is_valid(database, token: str) -> bool:
    identity = IdentityStore(database)
    with database.connection() as connection:
        connection.execute("BEGIN")
        return identity.owner_session_is_valid_in_connection(connection, token)


async def _authorize_owner(request: Request, token: str) -> None:
    database = _database(request)
    if not await _run_bounded(request, _owner_session_is_valid, database, token):
        raise HTTPException(status_code=401, detail="Owner session is invalid or expired")


def _run_owner_task_operation(database, token: str, operation: Callable, *, write: bool):
    """Revalidate owner authority in the same SQLite transaction as the task operation."""
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if not IdentityStore(database).owner_session_is_valid_in_connection(connection, token):
            raise _OwnerSessionInvalid
        return operation(connection)


async def _execute_owner_task(
    request: Request,
    token: str,
    operation: Callable,
    *,
    write: bool,
):
    try:
        return await _run_bounded(
            request,
            _run_owner_task_operation,
            _database(request),
            token,
            operation,
            write=write,
        )
    except _OwnerSessionInvalid as error:
        raise HTTPException(
            status_code=401, detail="Owner session is invalid or expired"
        ) from error


async def _read_bounded_body(request: Request) -> bytes:
    runtime = getattr(request.app.state, "task_api_runtime", None)
    if runtime is None:
        raise HTTPException(status_code=503, detail="Owner task API is unavailable")
    try:
        runtime.acquire_body()
    except TaskApiShuttingDown as error:
        raise HTTPException(status_code=503, detail="Owner task API is shutting down") from error
    except TaskApiCapacityError as error:
        raise HTTPException(
            status_code=429,
            detail="Owner task API capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        ) from error

    async def read_body() -> bytes:
        raw_length = request.headers.get("content-length")
        if raw_length is not None:
            try:
                content_length = int(raw_length)
            except ValueError as error:
                raise HTTPException(status_code=400, detail="Invalid request body length") from error
            if content_length < 0 or content_length > _TASK_API_MAX_BODY_BYTES:
                raise HTTPException(status_code=413, detail="Task request body exceeds 64 KiB")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > _TASK_API_MAX_BODY_BYTES:
                raise HTTPException(status_code=413, detail="Task request body exceeds 64 KiB")
            body.extend(chunk)
        if not body:
            raise HTTPException(status_code=422, detail="Task request body is required")
        return bytes(body)

    try:
        try:
            return await asyncio.wait_for(
                read_body(), timeout=_TASK_API_BODY_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError as error:
            raise HTTPException(
                status_code=408, detail="Task request body timed out"
            ) from error
    finally:
        runtime.release_body()


def _safe_task(record) -> dict[str, Any]:
    # Payloads and idempotency/worker/lease/effect internals are intentionally omitted.
    return {
        "task_id": record.task_id,
        "task_type": record.task_type,
        "status": record.status.value,
        "attempt_count": record.attempt_count,
        "failure_code": record.failure_code,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def _safe_event(event) -> dict[str, Any]:
    return {
        "event_id": event.event_id,
        "task_id": event.task_id,
        "from_status": event.from_status.value if event.from_status else None,
        "to_status": event.to_status.value,
        "occurred_at": event.occurred_at,
    }


def _raise_task_error(error: Exception) -> None:
    if isinstance(error, TaskNotFound):
        raise HTTPException(status_code=404, detail="Task not found") from error
    if isinstance(error, (TaskConflict, InvalidTaskTransition)):
        raise HTTPException(status_code=409, detail="Task state conflicts with the requested operation") from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=422, detail="Task request is invalid") from error
    raise error


def create_task_router() -> APIRouter:
    router = APIRouter()

    @router.post("/owner/v1/task-queue")
    async def create_task(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        # Reject unauthenticated callers before buffering any request body.
        await _authorize_owner(request, token)
        raw_body = await _read_bounded_body(request)
        try:
            body = TaskCreateBody.model_validate_json(raw_body)
        except ValidationError as error:
            raise HTTPException(status_code=422, detail="Task request is invalid") from error

        repository = TaskRepository(_database(request))

        def create(connection):
            return repository.create(
                task_id=uuid.uuid4().hex,
                idempotency_key=body.idempotency_key,
                task_type=body.task_type,
                payload=body.payload,
                connection=connection,
            )

        try:
            record = await _execute_owner_task(request, token, create, write=True)
        except (TaskConflict, ValueError) as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    @router.get("/owner/v1/task-workers/status")
    async def task_worker_status(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        runtime = getattr(request.app.state, "task_worker_runtime", None)
        if runtime is None:
            raise HTTPException(status_code=503, detail="Task worker runtime is unavailable")
        diagnostics = await _execute_owner_task(
            request,
            token,
            lambda _connection: runtime.diagnostics(),
            write=False,
        )
        response.headers["Cache-Control"] = "no-store"
        return diagnostics

    @router.get("/owner/v1/task-queue")
    async def list_tasks(
        request: Request,
        response: Response,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=1000),
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        repository = TaskRepository(_database(request))
        records = await _execute_owner_task(
            request,
            token,
            lambda connection: repository.list_summaries(
                limit=limit, offset=offset, connection=connection
            ),
            write=False,
        )
        response.headers["Cache-Control"] = "no-store"
        return {
            "items": [_safe_task(record) for record in records],
            "limit": limit,
            "offset": offset,
        }

    @router.get("/owner/v1/task-queue/{task_id}")
    async def get_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        repository = TaskRepository(_database(request))
        try:
            record = await _execute_owner_task(
                request,
                token,
                lambda connection: repository.get(task_id, connection=connection),
                write=False,
            )
        except TaskNotFound as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    @router.get("/owner/v1/task-queue/{task_id}/events")
    async def get_task_events(
        task_id: str,
        request: Request,
        response: Response,
        limit: int = Query(default=100, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=1000),
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        repository = TaskRepository(_database(request))
        try:
            events = await _execute_owner_task(
                request,
                token,
                lambda connection: repository.events(task_id, limit=limit, offset=offset, connection=connection),
                write=False,
            )
        except TaskNotFound as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return {"items": [_safe_event(event) for event in events]}

    @router.post("/owner/v1/task-queue/{task_id}/cancel")
    async def cancel_pending_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        repository = TaskRepository(_database(request))
        # Fail invalid sessions before waiting for SQLite's writer lock; the
        # transaction below still revalidates authority at commit time.
        await _authorize_owner(request, token)

        def cancel(connection):
            current = repository.get(task_id, connection=connection)
            if current.status is TaskStatus.CANCELLED:
                return current
            if current.status is TaskStatus.PENDING:
                return repository.transition(
                    task_id=task_id,
                    expected_status=TaskStatus.PENDING,
                    new_status=TaskStatus.CANCELLED,
                    connection=connection,
                )
            if current.status in {TaskStatus.RUNNING, TaskStatus.CANCEL_REQUESTED}:
                return repository.request_cancellation(task_id, connection=connection)
            raise TaskConflict("only pending or running tasks can be cancelled by the owner")

        try:
            record = await _execute_owner_task(request, token, cancel, write=True)
        except (TaskNotFound, TaskConflict, InvalidTaskTransition, ValueError) as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    @router.post("/owner/v1/task-queue/{task_id}/retry")
    async def retry_failed_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        repository = TaskRepository(_database(request))
        # Fail invalid sessions before waiting for SQLite's writer lock; the
        # transaction below still revalidates authority at commit time.
        await _authorize_owner(request, token)

        def retry(connection):
            current = repository.get(task_id, connection=connection)
            if current.status is TaskStatus.PENDING:
                return current
            if current.status is not TaskStatus.FAILED:
                raise TaskConflict("only failed tasks can be retried by the owner")
            return repository.transition(
                task_id=task_id,
                expected_status=TaskStatus.FAILED,
                new_status=TaskStatus.PENDING,
                connection=connection,
            )

        try:
            record = await _execute_owner_task(request, token, retry, write=True)
        except (TaskNotFound, TaskConflict, InvalidTaskTransition, ValueError) as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    return router
