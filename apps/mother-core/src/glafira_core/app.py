"""FastAPI application factory for the local Mother Core."""

from __future__ import annotations

import hmac
import ipaddress
import os
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import Settings, load_settings
from .database import Database
from .identity import DuplicateDeviceKeyError, IdentityError, IdentityStore


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)


class PairingClaimBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pairing_code: str = Field(min_length=20, max_length=256)
    device_name: str = Field(min_length=1, max_length=80)
    public_key: str = Field(min_length=40, max_length=128)
    signature: str = Field(min_length=80, max_length=128)


_MAX_REQUEST_BODY_BYTES = 16 * 1024
_PAIRING_CLAIM_LIMIT = 10
_PAIRING_CLAIM_WINDOW_SECONDS = 60


class RequestProtectionMiddleware:
    """Bound request memory and unauthenticated pairing-claim attempts."""

    def __init__(self, app, *, max_body_bytes=16 * 1024, pairing_claim_limit=10,
                 pairing_claim_window_seconds=60, login_attempt_limit=10,
                 login_attempt_window_seconds=60) -> None:
        import threading
        import time

        self.app = app
        self.max_body_bytes = max_body_bytes
        self.pairing_claim_limit = pairing_claim_limit
        self.pairing_claim_window_seconds = pairing_claim_window_seconds
        self.login_attempt_limit = login_attempt_limit
        self.login_attempt_window_seconds = login_attempt_window_seconds
        self._lock = threading.Lock()
        self._clock = time.monotonic
        self._window_started = self._clock()
        self._pairing_claim_attempts = 0
        self._login_window_started = self._window_started
        self._login_attempts = 0

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        lengths = [value for name, value in scope.get("headers", [])
                   if name.lower() == b"content-length"]
        if len(lengths) > 1:
            await JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})(scope, receive, send)
            return
        if lengths:
            try:
                declared_length = int(lengths[0])
            except (TypeError, ValueError):
                await JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})(scope, receive, send)
                return
            if declared_length < 0:
                await JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})(scope, receive, send)
                return
            if declared_length > self.max_body_bytes:
                await JSONResponse(status_code=413, content={"detail": "Request body too large"})(scope, receive, send)
                return

        if scope.get("method") == "POST" and scope.get("path") == "/auth/login":
            now = self._clock()
            retry_after = None
            with self._lock:
                elapsed = now - self._login_window_started
                if elapsed >= self.login_attempt_window_seconds:
                    self._login_window_started = now
                    self._login_attempts = 0
                    elapsed = 0.0
                if self._login_attempts >= self.login_attempt_limit:
                    retry_after = max(1, int(self.login_attempt_window_seconds - elapsed + 0.999))
                else:
                    self._login_attempts += 1
            if retry_after is not None:
                await JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={"detail": "Login attempt rate limit exceeded"},
                )(scope, receive, send)
                return

        if scope.get("method") == "POST" and scope.get("path") == "/devices/pairing/claim":
            now = self._clock()
            retry_after = None
            with self._lock:
                elapsed = now - self._window_started
                if elapsed >= self.pairing_claim_window_seconds:
                    self._window_started = now
                    self._pairing_claim_attempts = 0
                    elapsed = 0.0
                if self._pairing_claim_attempts >= self.pairing_claim_limit:
                    retry_after = max(1, int(self.pairing_claim_window_seconds - elapsed + 0.999))
                else:
                    self._pairing_claim_attempts += 1
            if retry_after is not None:
                await JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={"detail": "Pairing claim rate limit exceeded"},
                )(scope, receive, send)
                return

        # Read and bound the complete body before dispatch. This also protects
        # bodyless routes, which otherwise might never call receive().
        buffered = []
        received_bytes = 0
        while True:
            message = await receive()
            buffered.append(message)
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self.max_body_bytes:
                    await JSONResponse(
                        status_code=413, content={"detail": "Request body too large"}
                    )(scope, receive, send)
                    return
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                return

        async def replay_receive():
            if buffered:
                return buffered.pop(0)
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, send)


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
    # Argon2id uses 64 MiB per verification; bound simultaneous work to avoid
    # memory exhaustion from unauthenticated login bursts.
    login_verifier_slots = threading.BoundedSemaphore(value=2)

    # CORS wraps request protection so browser clients can read early 413/429
    # responses and the Retry-After header. The local-boundary middleware
    # remains outermost and rejects untrusted preflights before CORS.
    app.add_middleware(RequestProtectionMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-GLAFIRA-Setup-Token"],
        expose_headers=["Retry-After"],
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
        if not authorization:
            raise HTTPException(status_code=401, detail="Authentication required")
        scheme, separator, credentials = authorization.partition(" ")
        if not separator or scheme.casefold() != "bearer":
            raise HTTPException(status_code=401, detail="Authentication required")
        token = credentials.strip()
        if not token or not identity.session_is_valid(token):
            raise HTTPException(status_code=401, detail="Session is invalid or expired")
        return token

    @app.post("/auth/setup", status_code=201)
    def setup_owner(
        body: PasswordBody,
        setup_token: str | None = Header(default=None, alias="X-GLAFIRA-Setup-Token"),
    ):
        if not (32 <= len(setup_secret) <= 256 and all("!" <= c <= "~" for c in setup_secret)):
            raise HTTPException(status_code=503, detail="Owner setup channel is not configured")
        if (
            not setup_token
            or not (32 <= len(setup_token) <= 256 and all("!" <= c <= "~" for c in setup_token))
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
        if not login_verifier_slots.acquire(blocking=False):
            raise HTTPException(
                status_code=429,
                detail="Authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            )
        try:
            token = identity.authenticate(body.password)
        finally:
            login_verifier_slots.release()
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
        remaining = identity.session_remaining_seconds(token)
        if remaining is None:
            raise HTTPException(status_code=401, detail="Session is invalid or expired")
        return {"authenticated": True, "expires_in": remaining}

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
        except DuplicateDeviceKeyError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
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
