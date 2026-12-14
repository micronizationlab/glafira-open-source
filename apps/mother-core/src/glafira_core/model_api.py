"""Owner-authenticated, bounded local model generation endpoint."""

from __future__ import annotations

import asyncio
import sqlite3
import threading
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from .identity import IdentityStore
from .model_router import (
    MAX_MODEL_REQUEST_BYTES,
    ModelHealth,
    ModelMessage,
    ModelRequest,
    ModelResult,
    ModelRouterError,
)

MODEL_OPERATION_DEADLINE_SECONDS = 600
MODEL_GENERATE_PATH = "/owner/v1/model/generate"
MODEL_HEALTH_PATH = "/owner/v1/model/health"


class ModelMessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    role: Literal["system", "user", "assistant"]
    content: StrictStr = Field(min_length=1, max_length=64 * 1024)


class ModelGenerateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    purpose: StrictStr = Field(min_length=1, max_length=64)
    messages: list[ModelMessageInput] = Field(min_length=1, max_length=128)
    profile: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    max_output_tokens: StrictInt = Field(default=1024, ge=1, le=8192)


def _bearer_token(value: str | None) -> str:
    if not isinstance(value, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = value.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def _owner_session_is_valid(database, token: str) -> bool:
    identity = IdentityStore(database)
    with database.connection() as connection:
        connection.execute("BEGIN")
        return identity.owner_session_is_valid_in_connection(connection, token)


def _safe_model_error(error: ModelRouterError) -> tuple[int, dict[str, object]]:
    code = error.code
    responses = {
        "model_unavailable": (503, "No local model adapter is available.", False),
        "model_timeout": (504, "The local model request exceeded its deadline.", True),
        "model_policy_denied": (403, "The model request was denied by local policy.", False),
        "model_invalid_response": (502, "The local model returned an invalid response.", False),
        "model_request_too_large": (413, "The model request exceeds the size limit.", False),
        "model_adapter_failure": (502, "The local model request failed.", error.retryable),
        "model_cancelled": (409, "The local model request was cancelled.", False),
    }
    status, message, retryable = responses.get(
        code, (502, "The local model request failed.", bool(error.retryable))
    )
    return status, {"code": code, "message": message, "retryable": retryable}


def _release_slot_when_finished(task: asyncio.Task, slots: threading.BoundedSemaphore) -> None:
    def release(completed: asyncio.Task) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            slots.release()

    task.add_done_callback(release)


def create_model_router() -> APIRouter:
    router = APIRouter()

    @router.get(MODEL_HEALTH_PATH)
    async def health(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer_token(authorization)
        try:
            valid_owner = await asyncio.to_thread(
                _owner_session_is_valid,
                request.app.state.database,
                token,
            )
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503,
                    detail={"code": "core_busy", "message": "Core database is temporarily busy."},
                    headers={"Retry-After": "1"},
                ) from error
            raise HTTPException(
                status_code=503,
                detail="Owner authentication is temporarily unavailable",
            ) from error
        if not valid_owner:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired")

        health_check = getattr(request.app.state.model_router, "health_check", None)
        if not callable(health_check):
            return {"state": "error", "message": "Local model health check is unavailable."}
        try:
            result = await asyncio.to_thread(health_check)
        except Exception:
            return {"state": "error", "message": "Local model health check failed."}
        if not isinstance(result, ModelHealth):
            return {"state": "error", "message": "Local model health response is invalid."}
        return {"state": result.state, "message": result.message}

    @router.post(MODEL_GENERATE_PATH)
    async def generate(
        body: ModelGenerateInput,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer_token(authorization)
        try:
            valid_owner = await asyncio.to_thread(
                _owner_session_is_valid,
                request.app.state.database,
                token,
            )
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503,
                    detail={"code": "core_busy", "message": "Core database is temporarily busy."},
                    headers={"Retry-After": "1"},
                ) from error
            raise HTTPException(
                status_code=503,
                detail="Owner authentication is temporarily unavailable",
            ) from error
        if not valid_owner:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired")

        messages: list[ModelMessage] = []
        total_bytes = 0
        try:
            for item in body.messages:
                message = ModelMessage(role=item.role, content=item.content)
                total_bytes += len(message.content.encode("utf-8")) + len(message.role) + 4
                if total_bytes > MAX_MODEL_REQUEST_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail={
                            "code": "model_request_too_large",
                            "message": "Model request exceeds the 1 MiB limit.",
                        },
                    )
                messages.append(message)
            model_request = ModelRequest(
                purpose=body.purpose,
                messages=tuple(messages),
                profile=body.profile,
                max_output_tokens=body.max_output_tokens,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail={"code": "model_request_invalid", "message": "Model request is invalid."},
            ) from error

        slots = request.app.state.model_request_slots
        if not slots.acquire(blocking=False):
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "model_busy",
                    "message": "The local model is already processing a request.",
                },
                headers={"Retry-After": "1"},
            )

        try:
            task = asyncio.create_task(request.app.state.model_router.generate(model_request))
        except BaseException:
            slots.release()
            raise
        _release_slot_when_finished(task, slots)

        try:
            result = await asyncio.wait_for(
                asyncio.shield(task),
                timeout=MODEL_OPERATION_DEADLINE_SECONDS,
            )
        except asyncio.TimeoutError as error:
            raise HTTPException(
                status_code=504,
                detail={
                    "code": "model_timeout",
                    "message": "The local model request exceeded its deadline.",
                },
            ) from error
        except ModelRouterError as error:
            status, detail = _safe_model_error(error)
            raise HTTPException(status_code=status, detail=detail) from error
        except asyncio.CancelledError:
            # The shielded task keeps the admission slot until the adapter really ends.
            # This also covers ASGI cancellation after a client disconnect.
            raise
        except Exception as error:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "model_adapter_failure",
                    "message": "The local model request failed.",
                    "retryable": True,
                },
            ) from error

        if not isinstance(result, ModelResult):
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "model_invalid_response",
                    "message": "The local model returned an invalid response.",
                },
            )
        return {
            "content": result.content,
            "profile": result.profile,
            "model_id": result.model_id,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": result.latency_ms,
        }

    return router
