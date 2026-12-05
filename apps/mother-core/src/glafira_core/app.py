"""FastAPI application factory for the local Mother Core."""

from __future__ import annotations

import hmac
import ipaddress
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import Settings, load_settings
from .database import Database
from .identity import IdentityError, IdentityStore


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)


class PairingClaimBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pairing_code: str = Field(min_length=20, max_length=256)
    device_name: str = Field(min_length=1, max_length=80)
    public_key: str = Field(min_length=40, max_length=128)
    signature: str = Field(min_length=80, max_length=128)


class DeviceAuthChallengeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=16, max_length=80)


class DeviceAuthExchangeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=16, max_length=80)
    challenge_id: str = Field(min_length=20, max_length=80)
    signature: str = Field(min_length=80, max_length=128)


def _is_loopback_host_header(value: str | None) -> bool:
    if not value or value.endswith(":") or "," in value or "@" in value:
        return False
    if "?" in value or "#" in value:
        return False
    try:
        parsed = urlsplit(f"//{value}")
        if parsed.path or parsed.query or parsed.fragment or not parsed.hostname:
            return False
        _ = parsed.port
    except ValueError:
        return False

    hostname = parsed.hostname.lower()
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _is_loopback_client(value: str | None) -> bool:
    if not value:
        return False
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def create_app(
    data_dir: Path | None = None,
    *,
    settings: Settings | None = None,
) -> FastAPI:
    # Explicit settings must remain usable even if ambient process variables are invalid.
    active_settings = settings if settings is not None else load_settings()
    database = Database(
        active_settings.database_path if data_dir is None else data_dir / "mother-core.sqlite3"
    )
    identity = IdentityStore(database)
    setup_secret = os.getenv("GLAFIRA_OWNER_SETUP_TOKEN", "")
    ready = False

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        nonlocal ready
        database.initialize()
        ready = True
        try:
            yield
        finally:
            ready = False

    app = FastAPI(
        title="GLAFIRA Mother Core",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    app.state.database = database
    app.state.identity = identity

    # Register CORS first. The local-boundary middleware below is then the
    # outermost user middleware and rejects untrusted preflights before CORS
    # can short-circuit the request.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-GLAFIRA-Setup-Token"],
    )

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        client_host = request.client.host if request.client else None
        host_values = request.headers.getlist("host")
        origin_values = request.headers.getlist("origin")

        if (
            len(host_values) != 1
            or not _is_loopback_client(client_host)
            or not _is_loopback_host_header(host_values[0] if host_values else None)
        ):
            return JSONResponse(status_code=403, content={"detail": "Local access only"})

        if len(origin_values) > 1:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
        if origin_values and origin_values[0] not in active_settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})

        return await call_next(request)

    @app.get("/health/live")
    async def liveness():
        return {"status": "alive", "profile": "local"}

    # A synchronous endpoint is dispatched by Starlette to its worker threadpool;
    # SQLite busy waits therefore cannot stall the event loop or liveness requests.
    @app.get("/health/ready")
    def readiness():
        if not ready or not database.check_ready():
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready", "storage": "sqlite"}


    def require_owner_session(authorization: str | None = Header(default=None)) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Authentication required")
        token = authorization[7:].strip()
        if not token or not identity.session_is_valid(token):
            raise HTTPException(status_code=401, detail="Session is invalid or expired")
        return token

    @app.post("/auth/setup", status_code=201)
    def setup_owner(
        body: PasswordBody,
        setup_token: str | None = Header(default=None, alias="X-GLAFIRA-Setup-Token"),
    ):
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", setup_secret):
            raise HTTPException(status_code=503, detail="Owner setup channel is not configured")
        if (
            not setup_token
            or not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", setup_token)
            or not hmac.compare_digest(setup_token, setup_secret)
        ):
            raise HTTPException(status_code=403, detail="Owner setup authorization failed")
        try:
            identity.setup_owner(body.password)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except IdentityError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return {"status": "initialized"}

    @app.post("/auth/login")
    def login_owner(body: PasswordBody):
        token = identity.authenticate(body.password)
        if token is None:
            # Deliberately do not reveal whether credentials are absent, wrong,
            # or temporarily locked.
            raise HTTPException(status_code=401, detail="Invalid credentials or login temporarily unavailable")
        return {"access_token": token, "token_type": "Bearer", "expires_in": 43200}

    @app.post("/auth/logout", status_code=204, response_class=Response)
    def logout_owner(token: str = Depends(require_owner_session)) -> Response:
        identity.revoke_session(token)
        return Response(status_code=204)

    @app.get("/auth/session")
    def owner_session_status(token: str = Depends(require_owner_session)):
        return {"authenticated": True, "expires_in": 43200}

    def require_device_session(authorization: str | None = Header(default=None)) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Device authentication required")
        token = authorization[7:].strip()
        if not token or not identity.device_session_is_valid(token):
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        return token

    @app.post("/devices/auth/challenge")
    def start_device_auth(body: DeviceAuthChallengeBody):
        try:
            return identity.start_device_auth(body.device_id)
        except IdentityError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @app.post("/devices/auth/exchange")
    def exchange_device_auth(body: DeviceAuthExchangeBody):
        try:
            token = identity.exchange_device_auth(
                device_id=body.device_id,
                challenge_id=body.challenge_id,
                signature=body.signature,
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except IdentityError as error:
            raise HTTPException(status_code=401, detail=str(error)) from error
        return {"access_token": token, "token_type": "Bearer", "expires_in": 3600}

    @app.get("/devices/me")
    def current_device(token: str = Depends(require_device_session)):
        details = identity.device_session_info(token)
        if details is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        return {"authenticated": True, "device": details}

    @app.post("/devices/auth/logout", status_code=204, response_class=Response)
    def logout_device(token: str = Depends(require_device_session)) -> Response:
        identity.revoke_device_session(token)
        return Response(status_code=204)

    @app.post("/devices/pairing/start")
    def start_device_pairing(_: str = Depends(require_owner_session)):
        return identity.start_pairing()

    @app.post("/devices/pairing/claim", status_code=202)
    def claim_device_pairing(body: PairingClaimBody):
        try:
            return identity.claim_pairing(
                pairing_code=body.pairing_code,
                device_name=body.device_name,
                public_key=body.public_key,
                signature=body.signature,
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except IdentityError as error:
            raise HTTPException(status_code=401, detail=str(error)) from error

    @app.get("/devices")
    def list_trusted_devices(_: str = Depends(require_owner_session)):
        return {"devices": identity.list_devices()}

    @app.get("/devices/{device_id}/events")
    def list_device_events(
        device_id: str,
        _: str = Depends(require_owner_session),
    ):
        try:
            return {"events": identity.device_events(device_id)}
        except IdentityError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @app.post("/devices/{device_id}/approve", status_code=204, response_class=Response)
    def approve_trusted_device(
        device_id: str,
        _: str = Depends(require_owner_session),
    ) -> Response:
        try:
            identity.approve_device(device_id)
        except IdentityError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return Response(status_code=204)

    @app.post("/devices/{device_id}/revoke", status_code=204, response_class=Response)
    def revoke_trusted_device(
        device_id: str,
        _: str = Depends(require_owner_session),
    ) -> Response:
        try:
            identity.revoke_device(device_id)
        except IdentityError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return Response(status_code=204)

    return app
