"""Owner authentication API for the loopback-only Core Lite profile.

Device enrollment data is prepared by the identity store, but LAN access and
device-issued sessions remain disabled until the authenticated Bridge slice.
"""
from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .identity import IdentityError, IdentityStore


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)


def _store(request: Request) -> IdentityStore:
    return IdentityStore(request.app.state.database)


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def _require_owner(request: Request, authorization: str | None) -> str:
    token = _bearer(authorization)
    if not _store(request).session_is_valid(token):
        raise HTTPException(status_code=401, detail="Session is invalid or expired")
    return token


def create_identity_router() -> APIRouter:
    router = APIRouter()
    configured_setup_token = os.environ.get("GLAFIRA_OWNER_SETUP_TOKEN", "")

    @router.post("/auth/setup", status_code=201)
    def setup_owner(
        body: PasswordBody,
        request: Request,
        setup_token: str | None = Header(default=None, alias="X-GLAFIRA-Setup-Token"),
    ):
        if len(configured_setup_token) < 32:
            raise HTTPException(status_code=503, detail="Trusted setup channel is not configured")
        if not isinstance(setup_token, str) or not hmac.compare_digest(setup_token, configured_setup_token):
            raise HTTPException(status_code=403, detail="Bootstrap token is invalid")
        try:
            _store(request).setup_owner(body.password)
        except IdentityError as error:
            raise HTTPException(status_code=409, detail="Owner credentials are already initialized") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Owner password is invalid") from error
        return {"initialized": True}

    @router.post("/auth/login")
    def login_owner(body: PasswordBody, request: Request):
        token = _store(request).authenticate(body.password)
        if token is None:
            raise HTTPException(status_code=401, detail="Credentials are invalid or login is temporarily unavailable")
        return {"access_token": token, "token_type": "Bearer", "expires_in": 43200}

    @router.get("/auth/session")
    def get_owner_session(
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        token = _require_owner(request, authorization)
        remaining = _store(request).session_remaining_seconds(token)
        if remaining is None:
            raise HTTPException(status_code=401, detail="Session is invalid or expired")
        return {"authenticated": True, "expires_in": remaining}

    @router.post("/auth/logout", status_code=204)
    def logout_owner(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _require_owner(request, authorization)
        _store(request).revoke_session(token)
        response.status_code = 204
        return response

    return router
