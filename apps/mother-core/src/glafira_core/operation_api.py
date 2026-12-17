"""Authenticated Bridge intake for shared project and task operations."""
from __future__ import annotations

import asyncio
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .identity import IdentityStore
from .operations import (
    OperationConflict,
    OperationJournal,
    OperationNotFound,
    OperationNotReplayable,
)
from .shared_entities import apply_shared_entity_operation

_OPERATION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_OPERATION_SLOTS = threading.BoundedSemaphore(4)
_OPERATION_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-bridge-operations")


class OperationSubmissionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    domain: Literal["projects", "tasks"]
    aggregate_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    operation_type: Literal[
        "project.create", "project.update", "project.delete",
        "task.create", "task.update", "task.delete",
    ]
    schema_version: StrictInt = Field(ge=1, le=1)
    payload: dict
    base_version: StrictInt = Field(ge=0)
    device_sequence: StrictInt = Field(ge=1)
    causal_parent_id: str | None = Field(default=None, min_length=1, max_length=128)


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


async def _run_bounded(operation, *args, **kwargs):
    if not _OPERATION_SLOTS.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Bridge operation capacity is temporarily exhausted",
            headers={"Retry-After": "1"},
        )
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(_OPERATION_EXECUTOR, partial(operation, *args, **kwargs))
    except BaseException:
        _OPERATION_SLOTS.release()
        raise

    def release(completed: asyncio.Future) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            _OPERATION_SLOTS.release()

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


def _receipt(record) -> dict:
    return {
        "operation_id": record.operation_id,
        "idempotency_key": record.idempotency_key,
        "request_fingerprint": record.request_fingerprint,
        "domain": record.domain,
        "aggregate_id": record.aggregate_id,
        "status": record.status,
        "result": record.result,
        "failure_code": record.failure_code,
        "created_at": record.created_at,
        "expires_at": record.expires_at,
        "committed_at": record.committed_at,
    }


def create_operation_router() -> APIRouter:
    router = APIRouter()

    @router.post("/bridge/v1/operations", status_code=200)
    async def submit_operation(
        body: OperationSubmissionBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        identity = IdentityStore(request.app.state.database)
        session = await _run_bounded(identity.get_device_session, token)
        if session is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        has_scope = await _run_bounded(
            identity.device_session_has_scope, token, "device:operations:write"
        )
        if not has_scope:
            raise HTTPException(status_code=403, detail="Device operation write access is not granted")
        if body.domain == "projects" and not body.operation_type.startswith("project."):
            raise HTTPException(status_code=422, detail="Operation type does not match domain")
        if body.domain == "tasks" and not body.operation_type.startswith("task."):
            raise HTTPException(status_code=422, detail="Operation type does not match domain")

        journal: OperationJournal = request.app.state.operation_journal
        operation = None
        try:
            operation = await _run_bounded(
                journal.record,
                operation_id=body.operation_id,
                idempotency_key=body.idempotency_key,
                owner_id="1",
                owner_scope_id=session["owner_scope_id"],
                device_id=session["device_id"],
                session_id=session["session_id"],
                domain=body.domain,
                aggregate_id=body.aggregate_id,
                operation_type=body.operation_type,
                schema_version=body.schema_version,
                payload=body.payload,
                base_version=body.base_version,
                device_sequence=body.device_sequence,
                causal_parent_id=body.causal_parent_id,
                require_device_write_grant=True,
            )
            applied = await _run_bounded(
                journal.apply,
                operation.operation_id,
                apply_shared_entity_operation,
                require_device_write_grant=True,
                authorized_session_id=session["session_id"],
            )
            if applied.failure_code == "permission_revoked":
                raise HTTPException(status_code=403, detail="Device operation write access was revoked")
            if applied.failure_code == "policy_version_mismatch":
                raise HTTPException(status_code=409, detail="POLICY_VERSION_MISMATCH")
            if applied.failure_code == "policy_revision_unavailable":
                raise HTTPException(status_code=503, detail="POLICY_REVISION_UNAVAILABLE")
            if applied.status == "quarantined":
                raise HTTPException(status_code=409, detail="Operation was quarantined by Core")
        except OperationConflict as error:
            if operation is not None and operation.status == "pending":
                try:
                    await _run_bounded(journal.quarantine, operation.operation_id, "domain_conflict")
                except (OperationNotReplayable, OperationNotFound):
                    pass
            raise HTTPException(status_code=409, detail="Operation conflicts with current Core state") from error
        except OperationNotReplayable as error:
            latest = None
            if operation is not None:
                try:
                    latest = await _run_bounded(journal.get, operation.operation_id)
                except OperationNotFound:
                    pass
            if latest is not None and latest.failure_code == "policy_version_mismatch":
                raise HTTPException(status_code=409, detail="POLICY_VERSION_MISMATCH") from error
            if latest is not None and latest.failure_code == "policy_revision_unavailable":
                raise HTTPException(status_code=503, detail="POLICY_REVISION_UNAVAILABLE") from error
            raise HTTPException(status_code=409, detail="Operation is no longer replayable") from error
        except PermissionError as error:
            raise HTTPException(status_code=403, detail="Device operation write access is not granted") from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Operation payload is invalid") from error
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail="Operation sequence or identity conflicts") from error
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(status_code=503, detail="Core database is temporarily busy",
                                    headers={"Retry-After": "1"}) from error
            raise
        return _receipt(applied)

    @router.get("/bridge/v1/operations/{operation_id}")
    async def get_operation_receipt(
        operation_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        if not _OPERATION_ID.fullmatch(operation_id):
            raise HTTPException(status_code=404, detail="Operation not found")
        token = _bearer(authorization)
        identity = IdentityStore(request.app.state.database)
        session = await _run_bounded(identity.get_device_session, token)
        if session is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        has_self_scope = await _run_bounded(
            identity.device_session_has_scope, token, "device:session:self"
        )
        if not has_self_scope:
            raise HTTPException(status_code=403, detail="Device session read access is not granted")
        journal: OperationJournal = request.app.state.operation_journal
        try:
            record = await _run_bounded(journal.get, operation_id)
        except OperationNotFound as error:
            raise HTTPException(status_code=404, detail="Operation not found") from error
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(status_code=503, detail="Core database is temporarily busy",
                                    headers={"Retry-After": "1"}) from error
            raise
        if record.device_id != session["device_id"]:
            raise HTTPException(status_code=404, detail="Operation not found")
        return _receipt(record)

    return router
