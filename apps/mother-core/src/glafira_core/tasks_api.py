"""Owner-only, bounded management API for durable local tasks."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .identity import IdentityStore
from .tasks import (
    InvalidTaskTransition,
    TaskConflict,
    TaskNotFound,
    TaskRepository,
    TaskStatus,
)

_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_TASK_API_MAX_BODY_BYTES = 64 * 1024
_TASK_API_SLOTS = threading.BoundedSemaphore(4)
_TASK_API_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-owner-tasks")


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


async def _run_bounded(operation, *args, **kwargs):
    if not _TASK_API_SLOTS.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Owner task API capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        )
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(
            _TASK_API_EXECUTOR, partial(operation, *args, **kwargs)
        )
    except BaseException:
        _TASK_API_SLOTS.release()
        raise

    def release(completed: asyncio.Future) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            _TASK_API_SLOTS.release()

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


def _owner_session_is_valid(database, token: str) -> bool:
    identity = IdentityStore(database)
    with database.connection() as connection:
        connection.execute("BEGIN")
        return identity.owner_session_is_valid_in_connection(connection, token)


async def _authorize_owner(request: Request, authorization: str | None) -> None:
    token = _bearer(authorization)
    application = request.app
    database = getattr(application.state, "database", None)
    if database is None:
        raise HTTPException(status_code=503, detail="Core database is unavailable")
    if not await _run_bounded(_owner_session_is_valid, database, token):
        raise HTTPException(status_code=401, detail="Owner session is invalid or expired")


async def _read_bounded_body(request: Request) -> bytes:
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


def _repository(request: Request) -> TaskRepository:
    return TaskRepository(request.app.state.database)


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
        await _authorize_owner(request, authorization)
        raw_body = await _read_bounded_body(request)
        try:
            body = TaskCreateBody.model_validate_json(raw_body)
        except ValidationError as error:
            raise HTTPException(status_code=422, detail="Task request is invalid") from error
        repository = _repository(request)
        try:
            record = await _run_bounded(
                repository.create,
                task_id=uuid.uuid4().hex,
                idempotency_key=body.idempotency_key,
                task_type=body.task_type,
                payload=body.payload,
            )
        except (TaskConflict, ValueError) as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    @router.get("/owner/v1/task-queue")
    async def list_tasks(
        request: Request,
        response: Response,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=1000),
        authorization: str | None = Header(default=None),
    ):
        await _authorize_owner(request, authorization)
        repository = _repository(request)
        records = await _run_bounded(repository.list, limit=limit, offset=offset)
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
        await _authorize_owner(request, authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        try:
            record = await _run_bounded(_repository(request).get, task_id)
        except TaskNotFound as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    @router.get("/owner/v1/task-queue/{task_id}/events")
    async def get_task_events(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        await _authorize_owner(request, authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        try:
            events = await _run_bounded(_repository(request).events, task_id)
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
        await _authorize_owner(request, authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")

        def cancel():
            repository = _repository(request)
            current = repository.get(task_id)
            if current.status is TaskStatus.CANCELLED:
                return current
            if current.status is not TaskStatus.PENDING:
                raise TaskConflict("only pending tasks can be cancelled by the owner")
            return repository.transition(
                task_id=task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.CANCELLED,
            )

        try:
            record = await _run_bounded(cancel)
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
        await _authorize_owner(request, authorization)
        if not _TASK_ID.fullmatch(task_id):
            raise HTTPException(status_code=404, detail="Task not found")

        def retry():
            repository = _repository(request)
            current = repository.get(task_id)
            if current.status is TaskStatus.PENDING:
                return current
            if current.status is not TaskStatus.FAILED:
                raise TaskConflict("only failed tasks can be retried by the owner")
            return repository.transition(
                task_id=task_id,
                expected_status=TaskStatus.FAILED,
                new_status=TaskStatus.PENDING,
            )

        try:
            record = await _run_bounded(retry)
        except (TaskNotFound, TaskConflict, InvalidTaskTransition, ValueError) as error:
            _raise_task_error(error)
        response.headers["Cache-Control"] = "no-store"
        return _safe_task(record)

    return router
