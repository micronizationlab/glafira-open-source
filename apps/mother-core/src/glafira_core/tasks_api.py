"""Owner-only, bounded management API for durable local tasks."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, Callable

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
_TASK_API_BODY_TIMEOUT_SECONDS = 10.0
_TASK_API_SHUTDOWN_TIMEOUT_SECONDS = 5.0
_TASK_API_MAX_WORKERS = 2
_TASK_API_MAX_IN_FLIGHT = 4
_TASK_API_MAX_BODY_READS = 4


class TaskApiRuntime:
    """Per-FastAPI-app executor, admission limits and bounded shutdown lifecycle."""

    def __init__(
        self,
        *,
        max_workers: int = _TASK_API_MAX_WORKERS,
        max_in_flight: int = _TASK_API_MAX_IN_FLIGHT,
        max_body_reads: int = _TASK_API_MAX_BODY_READS,
    ) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="glafira-owner-tasks"
        )
        self._operation_slots = threading.BoundedSemaphore(max_in_flight)
        self._body_slots = threading.BoundedSemaphore(max_body_reads)
        self._lock = threading.Lock()
        self._accepting = True
        self._in_flight = 0
        self._shutdown_started = False
        self._shutdown_result: dict[str, Any] | None = None

    @property
    def in_flight(self) -> int:
        with self._lock:
            return self._in_flight

    @property
    def accepting(self) -> bool:
        with self._lock:
            return self._accepting

    def close_admission(self) -> None:
        with self._lock:
            self._accepting = False

    def acquire_operation(self) -> str:
        with self._lock:
            if not self._accepting:
                return "closed"
            if not self._operation_slots.acquire(blocking=False):
                return "full"
            self._in_flight += 1
            return "acquired"

    def release_operation(self, completed: asyncio.Future) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            with self._lock:
                self._in_flight = max(0, self._in_flight - 1)
                self._operation_slots.release()

    def acquire_body_slot(self) -> str:
        with self._lock:
            if not self._accepting:
                return "closed"
            if not self._body_slots.acquire(blocking=False):
                return "full"
            return "acquired"

    def release_body_slot(self) -> None:
        self._body_slots.release()

    async def shutdown(
        self, timeout: float = _TASK_API_SHUTDOWN_TIMEOUT_SECONDS
    ) -> dict[str, Any]:
        """Close admission, drain until one deadline, then cancel queued work only."""
        self.close_admission()
        with self._lock:
            if self._shutdown_result is not None:
                return dict(self._shutdown_result)
            if self._shutdown_started:
                return {"status": "already_shutting_down", "in_flight": self._in_flight}
            self._shutdown_started = True

        loop = asyncio.get_running_loop()
        deadline = loop.time() + max(0.0, float(timeout))
        while self.in_flight:
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            await asyncio.sleep(min(0.01, remaining))

        drained = self.in_flight == 0
        # wait=True is used only after every submitted worker has completed.
        # On timeout, queued futures are cancelled but running threads are not
        # abandoned by closing their database/resources; their connections are
        # operation-scoped and remain valid until the worker returns.
        self._executor.shutdown(wait=drained, cancel_futures=not drained)
        await asyncio.sleep(0)
        result = {
            "status": "drained" if drained else "incomplete",
            "in_flight": self.in_flight,
        }
        with self._lock:
            self._shutdown_result = result
        return dict(result)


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


async def _run_bounded(runtime: TaskApiRuntime, operation, *args, **kwargs):
    admission = runtime.acquire_operation()
    if admission == "closed":
        raise HTTPException(status_code=503, detail="Owner task API is shutting down")
    if admission == "full":
        raise HTTPException(
            status_code=429,
            detail="Owner task API capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        )
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(
            runtime._executor, partial(operation, *args, **kwargs)
        )
    except BaseException:
        with runtime._lock:
            runtime._in_flight = max(0, runtime._in_flight - 1)
            runtime._operation_slots.release()
        raise

    future.add_done_callback(runtime.release_operation)
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        if future.cancelled():
            raise HTTPException(
                status_code=503, detail="Owner task operation was cancelled during shutdown"
            )
        raise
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
    if not await _run_bounded(
        request.app.state.task_api_runtime, _owner_session_is_valid, database, token
    ):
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
            request.app.state.task_api_runtime,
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


async def _read_bounded_body(request: Request, runtime: TaskApiRuntime) -> bytes:
    # Slow clients must not consume admission capacity reserved for SQLite work.
    admission = runtime.acquire_body_slot()
    if admission == "closed":
        raise HTTPException(status_code=503, detail="Owner task API is shutting down")
    if admission == "full":
        raise HTTPException(
            status_code=429,
            detail="Owner task API capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        )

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
        runtime.release_body_slot()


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
        raw_body = await _read_bounded_body(request, request.app.state.task_api_runtime)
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
            if current.status is not TaskStatus.PENDING:
                raise TaskConflict("only pending tasks can be cancelled by the owner")
            return repository.transition(
                task_id=task_id,
                expected_status=TaskStatus.PENDING,
                new_status=TaskStatus.CANCELLED,
                connection=connection,
            )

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
