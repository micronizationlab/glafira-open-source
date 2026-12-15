"""FastAPI application factory for the local Mother Core."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import stat
import uuid
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from cryptography import x509
from cryptography.hazmat.primitives import hashes

from .config import Settings, load_settings
from .backup_key_store import BackupRecoveryKeyStore
from .backup_api import router as backup_api_router
from .bridge_certificates import BridgeCertificateStore
from .database import Database
from .operations import OperationJournal
from .model_router import DisabledModelRouter, LlamaCppRouter, ModelRouter
from .model_api import create_model_router
from .tasks_api import create_task_router
from .tasks import TaskRepository
from .task_worker_runtime import TaskWorkerRuntime
from .owner_memory_api import create_owner_memory_router
from .task_api_runtime import TaskApiRuntime
from .identity import IdentityStore
from .operation_api import create_operation_router

logger = logging.getLogger(__name__)
TASK_API_SHUTDOWN_DRAIN_SECONDS = 5.0
TASK_WORKER_SHUTDOWN_DRAIN_SECONDS = 5.0
from .read_api import cleanup_bridge_snapshot_artifacts, create_shared_read_router
from .identity_api import (
    BridgeShutdownChallengeStore,
    RequestBodyLimitMiddleware,
    SetupTokenState,
    create_identity_router,
)


def _reject_backup_metadata_reparse_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    for component in reversed((absolute, *absolute.parents)):
        try:
            metadata = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(metadata.st_mode) or bool(getattr(metadata, "st_file_attributes", 0) & 0x400):
            raise ValueError("Backup instance metadata path is not trusted")


def _load_or_create_backup_instance_id(path: Path) -> str:
    """Persist a random non-secret UUID without deriving it from the owner's path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _reject_backup_metadata_reparse_components(path)
    if path.exists():
        metadata = path.lstat()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or stat.S_ISLNK(metadata.st_mode)
            or bool(getattr(metadata, "st_file_attributes", 0) & 0x400)
        ):
            raise ValueError("Backup instance metadata is not a trusted regular file")
        with path.open("rb") as stream:
            raw = stream.read(64)
        if len(raw) > 63:
            raise ValueError("Backup instance metadata is invalid")
        value = raw.decode("ascii").strip()
        parsed = uuid.UUID(value)
        if str(parsed) != value:
            raise ValueError("Backup instance metadata is not canonical")
        return value

    value = str(uuid.uuid4())
    descriptor = os.open(
        path,
        os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0),
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write((value + "\n").encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    _reject_backup_metadata_reparse_components(path)
    return value


def _start_backup_scheduler(
    app: FastAPI,
    data_dir: Path,
    database_path: Path,
    *,
    platform_name: str | None = None,
    key_store_factory=None,
    scheduler_factory=None,
) -> None:
    """Start automatic backups only when a Windows-protected key already exists."""
    import sys

    app.state.backup_scheduler = None
    app.state.backup_key_store = None
    app.state.backup_last_event = None
    platform = sys.platform if platform_name is None else platform_name
    if platform != "win32":
        app.state.backup_readiness = {
            "status": "unsupported_platform",
            "key_configured": False,
            "scheduler_running": False,
        }
        return

    scheduler = None
    key_configured = False
    try:
        store = (
            key_store_factory(data_dir)
            if key_store_factory is not None
            else BackupRecoveryKeyStore(data_dir)
        )
        app.state.backup_key_store = store
        key_status = store.status()
        if key_status.get("configured") is not True:
            app.state.backup_readiness = {
                "status": "recovery_key_not_configured",
                "key_configured": False,
                "scheduler_running": False,
            }
            return
        key_configured = True

        def load_key() -> str:
            key = store.load_current_key()
            if not isinstance(key, str) or not key:
                raise RuntimeError("Configured backup recovery key is unavailable")
            return key

        source_instance_id = _load_or_create_backup_instance_id(
            store.security_dir / "core-instance-id"
        )
        if scheduler_factory is None:
            from .backup_scheduler import BackupScheduler

            factory = BackupScheduler
        else:
            factory = scheduler_factory

        def record_backup_event(event) -> None:
            # Keep only bounded non-secret event metadata; never store paths or messages.
            app.state.backup_last_event = {
                "event_type": str(event.event_type)[:48],
                "occurred_at": str(event.occurred_at)[:40],
                "backup_id": event.backup_id,
                "destination_id": event.destination_id,
                "code": str(event.code)[:48] if event.code is not None else None,
            }

        scheduler = factory(
            database_path=database_path,
            data_dir=data_dir,
            key_provider=load_key,
            source_instance_id=source_instance_id,
            application_version=app.version,
            event_sink=record_backup_event,
        )
        app.state.backup_scheduler = scheduler
        if scheduler.start() is not True:
            try:
                stopped = scheduler.stop(timeout=60.0)
            except Exception:
                stopped = False
            if stopped is True:
                app.state.backup_scheduler = None
            app.state.backup_readiness = {
                "status": "scheduler_start_failed" if stopped is True else "shutdown_incomplete",
                "key_configured": True,
                "scheduler_running": stopped is not True,
            }
            return
        app.state.backup_readiness = {
            "status": "ready",
            "key_configured": True,
            "rotation_pending": bool(key_status.get("rotation_pending", False)),
            "scheduler_running": True,
        }
    except Exception:
        if scheduler is not None:
            try:
                stopped = scheduler.stop(timeout=60.0)
            except Exception:
                stopped = False
            if stopped is True:
                app.state.backup_scheduler = None
            else:
                app.state.backup_scheduler = scheduler
        app.state.backup_readiness = {
            "status": "unavailable",
            "key_configured": key_configured,
            "scheduler_running": scheduler is not None and app.state.backup_scheduler is not None,
        }


def _stop_backup_scheduler(app: FastAPI) -> None:
    scheduler = getattr(app.state, "backup_scheduler", None)
    if scheduler is None:
        return
    try:
        stopped = scheduler.stop(timeout=60.0)
        if stopped is True:
            logger.info("backup scheduler shutdown complete")
            app.state.backup_scheduler = None
            app.state.backup_readiness = {
                "status": "stopped",
                "key_configured": True,
                "scheduler_running": False,
            }
        else:
            logger.warning("backup scheduler shutdown incomplete")
            app.state.backup_readiness = {
                "status": "shutdown_incomplete",
                "key_configured": True,
                "scheduler_running": True,
            }
    except Exception as error:
        logger.warning("backup scheduler shutdown error: %s", type(error).__name__)
        app.state.backup_readiness = {
            "status": "shutdown_error",
            "key_configured": True,
            "scheduler_running": True,
        }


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
    model_router: ModelRouter | None = None,
    setup_token: bytes | bytearray | None = None,
    bridge_secret: bytes | bytearray | None = None,
) -> FastAPI:
    # Explicit settings must remain usable even if ambient process variables are invalid.
    active_settings = settings if settings is not None else load_settings()
    core_data_dir = active_settings.data_dir if data_dir is None else data_dir
    database = Database(core_data_dir / "mother-core.sqlite3")
    bridge_certificate_store = BridgeCertificateStore(core_data_dir)
    bridge_certificate_sha256: str | None = None
    if active_settings.bridge_host is not None:
        if active_settings.tls_cert_file is None:
            raise ValueError("Bridge pairing metadata requires a TLS certificate")
        try:
            bridge_certificate = x509.load_pem_x509_certificate(
                active_settings.tls_cert_file.read_bytes()
            )
            bridge_certificate_sha256 = bridge_certificate.fingerprint(hashes.SHA256()).hex()
        except (OSError, ValueError) as error:
            raise ValueError("Bridge pairing certificate fingerprint is unavailable") from error
    ready = False
    bridge_request_slots = threading.BoundedSemaphore(64)
    setup_token_state = SetupTokenState(setup_token)
    # The bridge secret is accepted only from the supervisor's one-shot
    # stdin handoff; ambient environment variables are never credentials.
    bridge_secret_state = bytearray(
        bridge_secret if bridge_secret is not None else b""
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        nonlocal ready
        previous_runtime = app.state.task_api_runtime
        if previous_runtime.is_closed:
            if not previous_runtime.is_drained:
                raise RuntimeError(
                    "Cannot restart Core Lite while the previous task API runtime is still draining"
                )
            raise RuntimeError(
                "Core Lite app lifespan is single-use; create a fresh app with create_app()"
            )
        database.initialize()
        cleanup_bridge_snapshot_artifacts(core_data_dir)
        _start_backup_scheduler(app, core_data_dir, database.path)
        # Advance receipt compaction independently of recovery submissions and
        # status reads. Each startup processes one bounded page only.
        IdentityStore(database).compact_expired_recovery_receipts()
        OperationJournal(database).cleanup_expired()
        # If an owner already exists, the fresh bootstrap token is no longer
        # needed. Consume it before the API begins accepting requests.
        setup_token_state.consume_if_owner_exists(database)
        app.state.task_worker_runtime.start()
        ready = True
        try:
            yield
        finally:
            ready = False
            app.state.shutdown_started = True
            # Stop the bounded worker pool before closing task API admission.
            # A timed-out handler is not force-killed; its lease is allowed to
            # expire so TaskRepository can recover it under the normal fencing rules.
            worker_drained = await asyncio.to_thread(
                app.state.task_worker_runtime.shutdown, TASK_WORKER_SHUTDOWN_DRAIN_SECONDS
            )
            app.state.task_worker_shutdown = {
                "status": "stopped" if worker_drained else "shutdown_incomplete",
                "drained": worker_drained,
            }
            if not worker_drained:
                logger.error(
                    "task worker shutdown incomplete: active handlers exceeded the %.1f second drain deadline",
                    TASK_WORKER_SHUTDOWN_DRAIN_SECONDS,
                )
            # Close task admission before stopping shared Core Lite services.
            # A timed-out API operation may still be using SQLite, so this path reports
            # incomplete drain and deliberately does not close the database.
            drained = await asyncio.to_thread(
                app.state.task_api_runtime.shutdown, TASK_API_SHUTDOWN_DRAIN_SECONDS
            )
            app.state.task_api_shutdown = {
                "status": "stopped" if drained else "shutdown_incomplete",
                "drained": drained,
            }
            if not drained:
                logger.error(
                    "owner task API shutdown incomplete: active operations or body reads "
                    "exceeded the %.1f second drain deadline",
                    TASK_API_SHUTDOWN_DRAIN_SECONDS,
                )
            await asyncio.to_thread(_stop_backup_scheduler, app)
            setup_token_state.consume()
            for index in range(len(bridge_secret_state)):
                bridge_secret_state[index] = 0
            bridge_secret_state.clear()

    app = FastAPI(
        title="GLAFIRA Mother Core",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    @app.exception_handler(RequestValidationError)
    async def sanitize_auth_validation_errors(
        request: Request, error: RequestValidationError
    ):
        path = request.url.path
        if (
            path in {"/devices", "/bridge/v1/pairing/claim", "/owner/v1/model/generate"}
            or path.startswith(("/auth/", "/v2/auth/", "/devices/", "/bridge/v1/", "/bridge/tls/"))
        ):
            # Pydantic's default validation payload includes the submitted
            # input. Never echo passwords or setup credentials in API errors.
            safe_errors = [
                {
                    # Only schema-owned location segments are safe to echo.
                    # Pydantic uses the submitted property name for extra_forbidden.
                    "loc": [
                        part if part in {"body", "password"} or isinstance(part, int)
                        else "[redacted]"
                        for part in item.get("loc", ())
                    ],
                    "msg": item.get("msg", "Invalid request"),
                    "type": item.get("type", "value_error"),
                }
                for item in error.errors()
            ]
            return JSONResponse(status_code=422, content={"detail": safe_errors})
        return await request_validation_exception_handler(request, error)

    app.state.task_api_runtime = TaskApiRuntime()
    # Production has no task handlers registered. The runtime is wired and
    # observable but cannot claim or execute arbitrary queued task types.
    app.state.task_worker_runtime = TaskWorkerRuntime(TaskRepository(database), handlers={})
    app.state.task_worker_shutdown = {"status": "not_started", "drained": None}
    app.state.shutdown_started = False
    app.state.shutdown_requested = None
    app.state.local_control_port = None
    app.state.bridge_shutdown_challenge_store = BridgeShutdownChallengeStore()
    app.state.task_api_shutdown = {"status": "not_started", "drained": None}
    app.state.backup_key_store = None
    app.state.backup_scheduler = None
    app.state.backup_readiness = {"status": "not_started", "key_configured": False, "scheduler_running": False}
    app.state.database = database
    app.state.data_dir = core_data_dir
    app.state.settings = active_settings
    app.state.bridge_certificate_store = bridge_certificate_store
    app.state.bridge_certificate_sha256 = bridge_certificate_sha256
    app.state.bridge_tls_error = active_settings.bridge_tls_error
    app.state.bridge_listener_ready = False
    app.state.bridge_secret = bridge_secret_state
    # A model is optional in Stage 1; explicit local configuration is the only
    # path that enables llama.cpp. No cloud or implicit runtime fallback exists.
    if model_router is not None:
        app.state.model_router = model_router
    elif active_settings.llama_cpp_url is not None:
        app.state.model_router = LlamaCppRouter(
            active_settings.llama_cpp_url,
            model_id=active_settings.llama_cpp_model,
            timeout_seconds=active_settings.llama_cpp_timeout_seconds,
        )
    else:
        app.state.model_router = DisabledModelRouter()
    app.state.operation_journal = OperationJournal(database)
    app.state.model_request_slots = threading.BoundedSemaphore(1)

    # Register the body guard inside CORS so trusted origins receive a proper
    # CORS response even when a request is rejected for exceeding the limit.
    app.add_middleware(RequestBodyLimitMiddleware)

    # Register CORS first. The local-boundary middleware below is then the
    # outermost user middleware and rejects untrusted preflights before CORS
    # can short-circuit the request.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.allowed_origins),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-GLAFIRA-Setup-Token",
        "Idempotency-Key"],
    )

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        client_host = request.client.host if request.client else None
        host_values = request.headers.getlist("host")
        origin_values = request.headers.getlist("origin")

        shutdown_control = request.url.path in {
            "/internal/bridge/shutdown/challenge",
            "/internal/bridge/shutdown",
        }
        if shutdown_control:
            server = request.scope.get("server")
            server_port = (
                server[1]
                if isinstance(server, (tuple, list)) and len(server) > 1
                else None
            )
            local_control_port = getattr(request.app.state, "local_control_port", None)
            if (
                origin_values
                or local_control_port is None
                or server_port != local_control_port
            ):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Desktop shutdown control is local-only"},
                )

        bridge_session_challenge = (
            request.method == "POST"
            and re.fullmatch(
                r"/bridge/v1/devices/[A-Za-z0-9_-]{16,80}/session/challenge",
                request.url.path,
            ) is not None
        )
        bridge_route = (
            (request.method == "GET" and request.url.path == "/bridge/v1/session")
            or (
                request.method == "GET"
                and re.fullmatch(
                    r"/bridge/v1/operations/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",
                    request.url.path,
                ) is not None
            )
            or (
                request.method == "GET"
                and (
                    re.fullmatch(
                        r"/bridge/v1/(?:projects|tasks)(?:/[A-Za-z0-9][A-Za-z0-9._:-]{0,127})?",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(r"/bridge/v1/changes/(?:projects|tasks)", request.url.path) is not None
                    or request.url.path == "/bridge/v1/snapshot"
                    or re.fullmatch(r"/bridge/v1/snapshots/[0-9a-f]{32}", request.url.path) is not None
                    or re.fullmatch(r"/bridge/v1/snapshots/[0-9a-f]{32}", request.url.path) is not None
                )
            )
            or (
                request.method == "POST"
                and request.url.path in {
                    "/bridge/v1/pairing/claim",
                    "/bridge/v1/session",
                    "/bridge/v1/session/renew/challenge",
                    "/bridge/v1/session/renew",
                    "/bridge/v1/session/logout",
                    "/bridge/v1/operations",
                    "/bridge/v1/snapshots",
                }
            )
            or bridge_session_challenge
        )
        remote_bridge_request = (
            client_host is not None
            and not _is_loopback_client(client_host)
            and bridge_route
        )
        bridge_no_body_request = (
            (
                request.method == "GET"
                and (
                    request.url.path == "/bridge/v1/session"
                    or re.fullmatch(
                        r"/bridge/v1/operations/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(
                        r"/bridge/v1/(?:projects|tasks)(?:/[A-Za-z0-9][A-Za-z0-9._:-]{0,127})?",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(r"/bridge/v1/changes/(?:projects|tasks)", request.url.path) is not None
                    or request.url.path == "/bridge/v1/snapshot"
                )
            )
            or (
                request.method == "POST"
                and (
                    request.url.path in {
                        "/bridge/v1/session/renew/challenge",
                        "/bridge/v1/session/logout",
                        "/bridge/v1/snapshots",
                    }
                    or bridge_session_challenge
                )
            )
        )
        if bridge_no_body_request:
            content_lengths = request.headers.getlist("content-length")
            invalid_bridge_framing = (
                request.headers.get("transfer-encoding") is not None
                or len(content_lengths) > 1
            )
            if content_lengths and not invalid_bridge_framing:
                raw_length = content_lengths[0]
                invalid_bridge_framing = (
                    not raw_length.isascii()
                    or not raw_length.isdecimal()
                    or int(raw_length) != 0
                )
            if invalid_bridge_framing:
                return JSONResponse(status_code=403, content={"detail": "Bridge transport denied"})

        if remote_bridge_request:
            expected_host = active_settings.bridge_host
            supplied_host = host_values[0] if len(host_values) == 1 else None
            try:
                parsed_host = urlsplit("//" + supplied_host) if supplied_host else None
                expected_port = active_settings.bridge_port
                host_matches = bool(
                    parsed_host
                    and expected_host is not None
                    and parsed_host.hostname == expected_host
                    and parsed_host.username is None
                    and parsed_host.password is None
                    and parsed_host.path == ""
                    and parsed_host.query == ""
                    and parsed_host.fragment == ""
                    and (
                        parsed_host.port == expected_port
                        or (parsed_host.port is None and expected_port == 443)
                    )
                )
            except ValueError:
                host_matches = False
            if (
                request.url.scheme != "https"
                or not host_matches
                or origin_values
                or (
                    request.method == "POST"
                    and request.headers.get("transfer-encoding") is not None
                )
            ):
                return JSONResponse(status_code=403, content={"detail": "Bridge transport denied"})
        elif (
            len(host_values) != 1
            or not _is_loopback_client(client_host)
            or not _is_loopback_host_header(host_values[0] if host_values else None)
        ):
            return JSONResponse(status_code=403, content={"detail": "Local access only"})

        if len(origin_values) > 1:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
        if origin_values and origin_values[0] not in active_settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})

        if remote_bridge_request:
            if not bridge_request_slots.acquire(blocking=False):
                return JSONResponse(status_code=503, content={"detail": "Bridge is busy"})
            try:
                bridge_response = await call_next(request)
                bridge_response.headers["Cache-Control"] = "no-store"
                return bridge_response
            finally:
                bridge_request_slots.release()

        return await call_next(request)

    @app.get("/health/live")
    async def liveness():
        return {"status": "alive", "profile": "local"}

    # A synchronous endpoint is dispatched by Starlette to its worker threadpool;
    # SQLite busy waits therefore cannot stall the event loop or liveness requests.
    @app.get("/health/ready")
    def readiness():
        if (
            not ready
            or app.state.shutdown_started
            or not database.check_ready()
        ):
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready", "storage": "sqlite"}

    @app.get("/health/bridge-ready")
    def bridge_readiness():
        if (
            active_settings.bridge_host is None
            or not app.state.bridge_listener_ready
            or not ready
            or app.state.shutdown_started
        ):
            return JSONResponse(status_code=503, content={"status": "bridge_not_ready"})
        return {"status": "ready", "tls": True}

    @app.middleware("http")
    async def reject_new_work_after_shutdown(request: Request, call_next):
        if app.state.shutdown_started and request.url.path not in {
            "/health/live",
            "/health/ready",
            "/health/bridge-ready",
            "/internal/bridge/shutdown/challenge",
            "/internal/bridge/shutdown",
        }:
            return JSONResponse(
                status_code=503,
                content={"detail": "Core is shutting down"},
                headers={"Retry-After": "1", "Cache-Control": "no-store"},
            )
        return await call_next(request)

    @app.middleware("http")
    async def no_store_model_generation(request: Request, call_next):
        result = await call_next(request)
        if (
            request.url.path == "/owner/v1/model/generate"
            or request.url.path == "/owner/v1/task-queue"
            or request.url.path.startswith("/owner/v1/task-queue/")
            or request.url.path == "/owner/v1/memory"
            or request.url.path.startswith("/owner/v1/memory/")
        ):
            result.headers["Cache-Control"] = "no-store"
        return result

    app.include_router(create_identity_router(setup_token_state))
    app.include_router(create_operation_router())
    app.include_router(create_shared_read_router())
    app.include_router(create_task_router())
    app.include_router(create_owner_memory_router())
    app.include_router(create_model_router())
    # Register the body guard inside CORS so trusted origins receive a proper
    # CORS response even when a request is rejected for exceeding the limit.
    app.add_middleware(RequestBodyLimitMiddleware)

    # Register CORS first. The local-boundary middleware below is then the
    # outermost user middleware and rejects untrusted preflights before CORS
    # can short-circuit the request.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.allowed_origins),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-GLAFIRA-Setup-Token",
        "Idempotency-Key"],
        expose_headers=["X-GLAFIRA-Request-ID"],
    )

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        client_host = request.client.host if request.client else None
        host_values = request.headers.getlist("host")
        origin_values = request.headers.getlist("origin")

        shutdown_control = request.url.path in {
            "/internal/bridge/shutdown/challenge",
            "/internal/bridge/shutdown",
        }
        if shutdown_control:
            server = request.scope.get("server")
            server_port = (
                server[1]
                if isinstance(server, (tuple, list)) and len(server) > 1
                else None
            )
            local_control_port = getattr(request.app.state, "local_control_port", None)
            if (
                origin_values
                or local_control_port is None
                or server_port != local_control_port
            ):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Desktop shutdown control is local-only"},
                )

        bridge_session_challenge = (
            request.method == "POST"
            and re.fullmatch(
                r"/bridge/v1/devices/[A-Za-z0-9_-]{16,80}/session/challenge",
                request.url.path,
            ) is not None
        )
        bridge_route = (
            (request.method == "GET" and request.url.path == "/bridge/v1/session")
            or (
                request.method == "GET"
                and re.fullmatch(
                    r"/bridge/v1/operations/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",
                    request.url.path,
                ) is not None
            )
            or (
                request.method == "GET"
                and (
                    re.fullmatch(
                        r"/bridge/v1/(?:projects|tasks)(?:/[A-Za-z0-9][A-Za-z0-9._:-]{0,127})?",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(r"/bridge/v1/changes/(?:projects|tasks)", request.url.path) is not None
                    or request.url.path == "/bridge/v1/snapshot"
                    or re.fullmatch(r"/bridge/v1/snapshots/[0-9a-f]{32}", request.url.path) is not None
                    or re.fullmatch(r"/bridge/v1/snapshots/[0-9a-f]{32}", request.url.path) is not None
                )
            )
            or (
                request.method == "POST"
                and request.url.path in {
                    "/bridge/v1/pairing/claim",
                    "/bridge/v1/session",
                    "/bridge/v1/session/renew/challenge",
                    "/bridge/v1/session/renew",
                    "/bridge/v1/session/logout",
                    "/bridge/v1/operations",
                    "/bridge/v1/snapshots",
                }
            )
            or bridge_session_challenge
        )
        remote_bridge_request = (
            client_host is not None
            and not _is_loopback_client(client_host)
            and bridge_route
        )
        bridge_no_body_request = (
            (
                request.method == "GET"
                and (
                    request.url.path == "/bridge/v1/session"
                    or re.fullmatch(
                        r"/bridge/v1/operations/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(
                        r"/bridge/v1/(?:projects|tasks)(?:/[A-Za-z0-9][A-Za-z0-9._:-]{0,127})?",
                        request.url.path,
                    ) is not None
                    or re.fullmatch(r"/bridge/v1/changes/(?:projects|tasks)", request.url.path) is not None
                    or request.url.path == "/bridge/v1/snapshot"
                )
            )
            or (
                request.method == "POST"
                and (
                    request.url.path in {
                        "/bridge/v1/session/renew/challenge",
                        "/bridge/v1/session/logout",
                        "/bridge/v1/snapshots",
                    }
                    or bridge_session_challenge
                )
            )
        )
        if bridge_no_body_request:
            content_lengths = request.headers.getlist("content-length")
            invalid_bridge_framing = (
                request.headers.get("transfer-encoding") is not None
                or len(content_lengths) > 1
            )
            if content_lengths and not invalid_bridge_framing:
                raw_length = content_lengths[0]
                invalid_bridge_framing = (
                    not raw_length.isascii()
                    or not raw_length.isdecimal()
                    or int(raw_length) != 0
                )
            if invalid_bridge_framing:
                return JSONResponse(status_code=403, content={"detail": "Bridge transport denied"})

        if remote_bridge_request:
            expected_host = active_settings.bridge_host
            supplied_host = host_values[0] if len(host_values) == 1 else None
            try:
                parsed_host = urlsplit("//" + supplied_host) if supplied_host else None
                expected_port = active_settings.bridge_port
                host_matches = bool(
                    parsed_host
                    and expected_host is not None
                    and parsed_host.hostname == expected_host
                    and parsed_host.username is None
                    and parsed_host.password is None
                    and parsed_host.path == ""
                    and parsed_host.query == ""
                    and parsed_host.fragment == ""
                    and (
                        parsed_host.port == expected_port
                        or (parsed_host.port is None and expected_port == 443)
                    )
                )
            except ValueError:
                host_matches = False
            if (
                request.url.scheme != "https"
                or not host_matches
                or origin_values
                or (
                    request.method == "POST"
                    and request.headers.get("transfer-encoding") is not None
                )
            ):
                return JSONResponse(status_code=403, content={"detail": "Bridge transport denied"})
        elif (
            len(host_values) != 1
            or not _is_loopback_client(client_host)
            or not _is_loopback_host_header(host_values[0] if host_values else None)
        ):
            return JSONResponse(status_code=403, content={"detail": "Local access only"})

        if len(origin_values) > 1:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
        if origin_values and origin_values[0] not in active_settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})

        if remote_bridge_request:
            if not bridge_request_slots.acquire(blocking=False):
                return JSONResponse(status_code=503, content={"detail": "Bridge is busy"})
            try:
                bridge_response = await call_next(request)
                bridge_response.headers["Cache-Control"] = "no-store"
                return bridge_response
            finally:
                bridge_request_slots.release()

        return await call_next(request)

    @app.get("/health/live")
    async def liveness():
        return {"status": "alive", "profile": "local"}

    # A synchronous endpoint is dispatched by Starlette to its worker threadpool;
    # SQLite busy waits therefore cannot stall the event loop or liveness requests.
    @app.get("/health/ready")
    def readiness():
        if (
            not ready
            or app.state.shutdown_started
            or not database.check_ready()
        ):
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready", "storage": "sqlite"}

    @app.get("/health/bridge-ready")
    def bridge_readiness():
        if (
            active_settings.bridge_host is None
            or not app.state.bridge_listener_ready
            or not ready
            or app.state.shutdown_started
        ):
            return JSONResponse(status_code=503, content={"status": "bridge_not_ready"})
        return {"status": "ready", "tls": True}

    @app.middleware("http")
    async def reject_new_work_after_shutdown(request: Request, call_next):
        if app.state.shutdown_started and request.url.path not in {
            "/health/live",
            "/health/ready",
            "/health/bridge-ready",
            "/internal/bridge/shutdown/challenge",
            "/internal/bridge/shutdown",
        }:
            return JSONResponse(
                status_code=503,
                content={"detail": "Core is shutting down"},
                headers={"Retry-After": "1", "Cache-Control": "no-store"},
            )
        return await call_next(request)

    @app.middleware("http")
    async def no_store_model_generation(request: Request, call_next):
        result = await call_next(request)
        if (
            request.url.path == "/owner/v1/model/generate"
            or request.url.path == "/owner/v1/task-queue"
            or request.url.path.startswith("/owner/v1/task-queue/")
            or request.url.path == "/owner/v1/memory"
            or request.url.path.startswith("/owner/v1/memory/")
        ):
            result.headers["Cache-Control"] = "no-store"
        return result

    app.include_router(create_identity_router(setup_token_state))
    app.include_router(create_operation_router())
    app.include_router(create_shared_read_router())
    app.include_router(create_task_router())
    app.include_router(create_owner_memory_router())
    app.include_router(create_model_router())
    app.include_router(backup_api_router)

    # Keep this outermost so even rejected requests receive a correlation ID.
    from .request_context import RequestContextMiddleware
    app.add_middleware(RequestContextMiddleware)

    return app
