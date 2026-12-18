"""Owner authentication, loopback-only device management and restricted Bridge sessions.

Owner device administration remains local-only. Signed device claims and the
proof-bound device-session lifecycle are exposed through restricted TLS routes.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import math
from functools import partial
import hmac
import ipaddress
import re
import sqlite3
import threading
import time

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from starlette.background import BackgroundTask
from starlette.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .bridge_certificates import BridgeCertificateMismatchError
from .bridge_tls_saga import (
    BridgeTlsOperationConflictError,
    BridgeTlsOperationFailedError,
    BridgeTlsReconciliationRequiredError,
)
from .identity import (
    IdentityActionProofInvalidError,
    IdentityBusyError,
    IdentityError,
    IdentityLoginSupersededError,
    IdentityPairingLimitError,
    IdentityRecoveryExpiredError,
    IdentityRecoveryReceiptUnavailableError,
    IdentityOwnerRecoveryConflictError,
    IdentityOwnerRecoveryTooEarlyError,
    IdentityOwnerRecoveryProofRequiredError,
    IdentityOwnerRecoveryProofInvalidError,
    IdentitySessionInvalidError,
    IdentitySessionLimitError,
    IdentityDeviceSessionInvalidError,
    IdentityDeviceSessionLimitError,
    IdentityDeviceKeyRotationError,
    IdentityStore,
)


class BridgeShutdownChallengeStore:
    """Bounded, one-use, same-peer nonce store for Desktop shutdown control."""

    def __init__(self, *, max_entries: int = 32, ttl_seconds: float = 15.0) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._entries: dict[str, tuple[tuple[str, int], float]] = {}
        self._lock = threading.Lock()

    def _purge_expired(self, now: float) -> None:
        expired = [
            nonce for nonce, (_, expires_at) in self._entries.items()
            if expires_at <= now
        ]
        for nonce in expired:
            self._entries.pop(nonce, None)

    def issue(self, nonce: str, peer: tuple[str, int]) -> bool:
        now = time.monotonic()
        with self._lock:
            self._purge_expired(now)
            if nonce in self._entries:
                return False
            if len(self._entries) >= self._max_entries:
                return False
            self._entries[nonce] = (peer, now + self._ttl_seconds)
            return True

    def consume(self, nonce: str, peer: tuple[str, int]) -> bool:
        now = time.monotonic()
        with self._lock:
            self._purge_expired(now)
            entry = self._entries.get(nonce)
            if entry is None or entry[0] != peer or entry[1] <= now:
                return False
            self._entries.pop(nonce, None)
            return True




_AUTH_REQUEST_SLOTS = threading.BoundedSemaphore(32)
# Retain a reservation admission slot until its executor callable actually ends.
# The 32-slot ceiling matches the global auth-request cap rather than adding a
# smaller pre-credential gate that could reject an otherwise valid sign-in.
_AUTH_LOGIN_RESERVATION_SLOTS = threading.BoundedSemaphore(32)
# Keep revocation paths independent from general unauthenticated auth traffic.
# These lanes are separately bounded and still pass through body/time limits.
_AUTH_LOGOUT_REQUEST_SLOTS = threading.BoundedSemaphore(4)
_AUTH_RECOVERY_REQUEST_SLOTS = threading.BoundedSemaphore(2)
# Status requests have their own middleware admission lane as well as executor,
# so in-flight password submissions cannot block receipt reconciliation.
_AUTH_RECOVERY_STATUS_REQUEST_SLOTS = threading.BoundedSemaphore(2)
_AUTH_RECOVERY_STATUS_SLOTS = threading.BoundedSemaphore(2)
_AUTH_SESSION_REQUEST_SLOTS = threading.BoundedSemaphore(8)
_AUTH_BRIDGE_REQUEST_SLOTS = threading.BoundedSemaphore(4)
_AUTH_BRIDGE_BODY_REQUEST_SLOTS = threading.BoundedSemaphore(4)
_AUTH_DEVICE_READ_REQUEST_SLOTS = threading.BoundedSemaphore(4)
_AUTH_DEVICE_READ_PREFLIGHT_SLOTS = threading.BoundedSemaphore(2)
_AUTH_DEVICE_READ_TRUSTED_PREFLIGHT_SLOTS = threading.BoundedSemaphore(2)
_AUTH_DEVICE_OWNER_REQUEST_SLOTS = threading.BoundedSemaphore(4)
_AUTH_DEVICE_GRANT_STEP_UP_REQUEST_SLOTS = threading.BoundedSemaphore(2)
# Bounded async session preflight runs before owner-only request slots are held.
_AUTH_DEVICE_PREFLIGHT_SLOTS = threading.BoundedSemaphore(4)
# Model-generation uploads are authenticated and bounded before body buffering.
_AUTH_MODEL_PREFLIGHT_SLOTS = threading.BoundedSemaphore(2)
_AUTH_MODEL_REQUEST_SLOTS = threading.BoundedSemaphore(2)
_AUTH_DEVICE_REVOKE_PREFLIGHT_SLOTS = threading.BoundedSemaphore(1)
_AUTH_DEVICE_REVOKE_TRUSTED_PREFLIGHT_SLOTS = threading.BoundedSemaphore(2)
# Unauthenticated signed claims are isolated from owner-controlled revocation.
_AUTH_DEVICE_CLAIM_REQUEST_SLOTS = threading.BoundedSemaphore(2)
# Remote pairing uploads must not occupy the local Desktop claim admission lane.
_AUTH_BRIDGE_DEVICE_CLAIM_REQUEST_SLOTS = threading.BoundedSemaphore(2)
_AUTH_DEVICE_REVOKE_REQUEST_SLOTS = threading.BoundedSemaphore(4)
# Keep blocking SQLite/Argon2 handlers out of AnyIO's shared worker pool so
# authentication saturation cannot starve readiness or unrelated API routes.
_AUTH_GENERAL_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="glafira-auth")
_AUTH_LOGIN_RESERVATION_EXECUTOR = ThreadPoolExecutor(
    max_workers=1, thread_name_prefix="glafira-login-reservation"
)
_AUTH_SESSION_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-session")
# Client-ID reads must never queue behind SQLite write reservations for login.
_AUTH_CLIENT_ID_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="glafira-client-id")
_AUTH_RECOVERY_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-recovery")
_AUTH_RECOVERY_STATUS_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-recovery-status"
)
_AUTH_LOGOUT_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="glafira-logout")
_AUTH_DEVICE_CLAIM_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-claim"
)
_AUTH_BRIDGE_DEVICE_CLAIM_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-bridge-device-claim"
)
_AUTH_DEVICE_REVOKE_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-revoke"
)
_AUTH_DEVICE_OWNER_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-owner"
)
_AUTH_DEVICE_GRANT_STEP_UP_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-grant-step-up"
)
_AUTH_DEVICE_READ_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-read"
)
_AUTH_DEVICE_READ_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-read-preflight"
)
_AUTH_DEVICE_READ_TRUSTED_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-read-trusted-preflight"
)
_AUTH_DEVICE_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-preflight"
)
_AUTH_MODEL_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-model-preflight"
)
_AUTH_DEVICE_REVOKE_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=1, thread_name_prefix="glafira-device-revoke-preflight"
)
_AUTH_DEVICE_REVOKE_TRUSTED_PREFLIGHT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-revoke-trusted-preflight"
)
_AUTH_DEVICE_SESSION_SLOTS = threading.BoundedSemaphore(4)
_AUTH_DEVICE_SESSION_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-device-session"
)
# Remote Bridge reads cannot consume the admission capacity reserved for
# local device renewal and logout.
_AUTH_BRIDGE_SESSION_SLOTS = threading.BoundedSemaphore(2)
_AUTH_BRIDGE_SESSION_EXECUTOR = ThreadPoolExecutor(
    max_workers=2, thread_name_prefix="glafira-bridge-session"
)
_VALIDATED_OWNER_TOKEN_CACHE: dict[str, float] = {}
_VALIDATED_OWNER_TOKEN_CACHE_LOCK = threading.Lock()
_VALIDATED_OWNER_TOKEN_TTL_SECONDS = 30.0
_VALIDATED_OWNER_TOKEN_CACHE_LIMIT = 256
_DEVICE_CLAIM_RATE_LIMIT = 5
_DEVICE_CLAIM_RATE_WINDOW_SECONDS = 60.0
_DEVICE_CLAIM_RATE_LIMITER: dict[str, tuple[float, int]] = {}
_DEVICE_CLAIM_RATE_LIMITER_LOCK = threading.Lock()
_DEVICE_CLAIM_RATE_LIMITER_LIMIT = 128
_BODY_READ_TIMEOUT_SECONDS = 10.0
_BODY_CHUNK_TIMEOUT_SECONDS = 5.0


def _owner_token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _remember_validated_owner_token(token: str) -> None:
    now = time.monotonic()
    fingerprint = _owner_token_fingerprint(token)
    with _VALIDATED_OWNER_TOKEN_CACHE_LOCK:
        expired = [
            key for key, expires_at in _VALIDATED_OWNER_TOKEN_CACHE.items()
            if expires_at <= now
        ]
        for key in expired:
            _VALIDATED_OWNER_TOKEN_CACHE.pop(key, None)
        if fingerprint not in _VALIDATED_OWNER_TOKEN_CACHE and (
            len(_VALIDATED_OWNER_TOKEN_CACHE) >= _VALIDATED_OWNER_TOKEN_CACHE_LIMIT
        ):
            oldest = min(_VALIDATED_OWNER_TOKEN_CACHE, key=_VALIDATED_OWNER_TOKEN_CACHE.get)
            _VALIDATED_OWNER_TOKEN_CACHE.pop(oldest, None)
        _VALIDATED_OWNER_TOKEN_CACHE[fingerprint] = now + _VALIDATED_OWNER_TOKEN_TTL_SECONDS


def _forget_validated_owner_token(token: str) -> None:
    fingerprint = _owner_token_fingerprint(token)
    with _VALIDATED_OWNER_TOKEN_CACHE_LOCK:
        _VALIDATED_OWNER_TOKEN_CACHE.pop(fingerprint, None)


def _forget_validated_owner_token_fingerprints(fingerprints: tuple[str, ...]) -> None:
    with _VALIDATED_OWNER_TOKEN_CACHE_LOCK:
        for fingerprint in fingerprints:
            _VALIDATED_OWNER_TOKEN_CACHE.pop(fingerprint, None)

def _clear_validated_owner_tokens() -> None:
    with _VALIDATED_OWNER_TOKEN_CACHE_LOCK:
        _VALIDATED_OWNER_TOKEN_CACHE.clear()


def _owner_session_is_valid_for_preflight(database, token: str) -> bool:
    """Validate owner authority before buffering a model-generation request body."""
    store = IdentityStore(database)
    with database.connection() as connection:
        connection.execute("BEGIN")
        return store.owner_session_is_valid_in_connection(connection, token)


def _has_recently_validated_owner_token(token: str) -> bool:
    fingerprint = _owner_token_fingerprint(token)
    now = time.monotonic()
    with _VALIDATED_OWNER_TOKEN_CACHE_LOCK:
        expires_at = _VALIDATED_OWNER_TOKEN_CACHE.get(fingerprint)
        if expires_at is None:
            return False
        if expires_at <= now:
            _VALIDATED_OWNER_TOKEN_CACHE.pop(fingerprint, None)
            return False
        return True


def _consume_device_claim_attempt(pairing_code: str) -> tuple[bool, int]:
    """Apply a bounded per-challenge fixed-window budget before signature work."""
    now = time.monotonic()
    key = hashlib.sha256(pairing_code.encode("utf-8")).hexdigest()
    with _DEVICE_CLAIM_RATE_LIMITER_LOCK:
        window_start, attempts = _DEVICE_CLAIM_RATE_LIMITER.get(key, (now, 0))
        if now - window_start >= _DEVICE_CLAIM_RATE_WINDOW_SECONDS:
            window_start, attempts = now, 0
        if attempts >= _DEVICE_CLAIM_RATE_LIMIT:
            retry_after = min(
                max(1, math.ceil(_DEVICE_CLAIM_RATE_WINDOW_SECONDS)),
                max(
                    1,
                    math.ceil(window_start + _DEVICE_CLAIM_RATE_WINDOW_SECONDS - now),
                ),
            )
            return False, retry_after
        if key not in _DEVICE_CLAIM_RATE_LIMITER and (
            len(_DEVICE_CLAIM_RATE_LIMITER) >= _DEVICE_CLAIM_RATE_LIMITER_LIMIT
        ):
            oldest_key = min(
                _DEVICE_CLAIM_RATE_LIMITER,
                key=lambda item: _DEVICE_CLAIM_RATE_LIMITER[item][0],
            )
            _DEVICE_CLAIM_RATE_LIMITER.pop(oldest_key, None)
        _DEVICE_CLAIM_RATE_LIMITER[key] = (window_start, attempts + 1)
        return True, 0


class RequestBodyLimitMiddleware:
    """Bound auth request size, read time and concurrency before JSON parsing."""

    def __init__(self, app, max_body_bytes: int = 16 * 1024) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        method = scope.get("method")
        if method == "POST" and path == "/internal/bridge/shutdown":
            content_length_values = [
                value.decode("latin-1")
                for name, value in scope.get("headers", [])
                if name.lower() == b"content-length"
            ]
            transfer_encoding_values = [
                value for name, value in scope.get("headers", [])
                if name.lower() == b"transfer-encoding"
            ]
            if (
                len(content_length_values) != 1
                or content_length_values[0] != "0"
                or transfer_encoding_values
            ):
                await Response(status_code=400, content="Shutdown control request must be empty")(
                    scope, receive, send
                )
                return

            # Do not trust Content-Length alone: a caller can send bytes while
            # claiming a zero-length body. Consume and inspect the first ASGI
            # request event before authentication, then replay it unchanged.
            first_message = await receive()
            if first_message.get("type") == "http.request" and (
                first_message.get("body", b"") or first_message.get("more_body", False)
            ):
                await Response(status_code=400, content="Shutdown control request must be empty")(
                    scope, receive, send
                )
                return
            replay_first_message = True

            async def receive_without_body():
                nonlocal replay_first_message
                if replay_first_message:
                    replay_first_message = False
                    return first_message
                return await receive()

            if not _AUTH_BRIDGE_REQUEST_SLOTS.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent Core identity checks",
                    headers={"Retry-After": "1"},
                )(scope, receive, send)
                return
            try:
                await self.app(scope, receive_without_body, send)
            finally:
                _AUTH_BRIDGE_REQUEST_SLOTS.release()
            return

        if method == "GET" and path in {
            "/internal/bridge/challenge",
            "/internal/bridge/shutdown/challenge",
        }:
            if not _AUTH_BRIDGE_REQUEST_SLOTS.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent Core identity checks",
                    headers={"Retry-After": "1"},
                )(scope, receive, send)
                return
            try:
                await self.app(scope, receive, send)
            finally:
                _AUTH_BRIDGE_REQUEST_SLOTS.release()
            return

        if method == "GET" and path in {
            "/auth/session", "/auth/setup/status", "/auth/client-id"
        }:
            if not _AUTH_SESSION_REQUEST_SLOTS.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent authentication requests",
                )(scope, receive, send)
                return
            try:
                # Session checks have no request body to buffer. Bound their
                # synchronous SQLite work before dispatching to the worker pool.
                await self.app(scope, receive, send)
            finally:
                _AUTH_SESSION_REQUEST_SLOTS.release()
            return

        if method == "GET" and (
            path == "/devices"
            or (path.startswith("/devices/") and path.endswith("/events"))
        ):
            # Authenticate before consuming the scarce read lane. Otherwise a
            # loopback caller without an owner session can occupy every read
            # slot and deny the owner the inventory needed to identify a device.
            authorization_values = [
                value.decode("latin-1")
                for name, value in scope.get("headers", [])
                if name.lower() == b"authorization"
            ]
            if len(authorization_values) != 1:
                await Response(status_code=401, content="Authentication required")(
                    scope, receive, send
                )
                return
            try:
                token = _bearer(authorization_values[0])
            except HTTPException as error:
                await Response(status_code=error.status_code, content=error.detail)(
                    scope, receive, send
                )
                return
            application = scope.get("app")
            if application is None or not hasattr(application.state, "database"):
                await Response(status_code=503, content="Core database is unavailable")(
                    scope, receive, send
                )
                return
            recently_validated = _has_recently_validated_owner_token(token)
            read_preflight_slots = (
                _AUTH_DEVICE_READ_TRUSTED_PREFLIGHT_SLOTS
                if recently_validated else _AUTH_DEVICE_READ_PREFLIGHT_SLOTS
            )
            read_preflight_executor = (
                _AUTH_DEVICE_READ_TRUSTED_PREFLIGHT_EXECUTOR
                if recently_validated else _AUTH_DEVICE_READ_PREFLIGHT_EXECUTOR
            )
            if not read_preflight_slots.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent device authentication checks",
                    headers={"Retry-After": "1"},
                )(scope, receive, send)
                return
            try:
                try:
                    is_valid = await _run_auth(
                        read_preflight_executor,
                        IdentityStore(application.state.database).session_is_valid,
                        token,
                    )
                except sqlite3.OperationalError as error:
                    http_error = _sqlite_busy(error)
                    await Response(
                        status_code=http_error.status_code,
                        content=http_error.detail,
                        headers=http_error.headers,
                    )(scope, receive, send)
                    return
            finally:
                read_preflight_slots.release()
            if not is_valid:
                _forget_validated_owner_token(token)
                await Response(status_code=401, content="Session is invalid or expired")(
                    scope, receive, send
                )
                return

            async def send_and_refresh_owner_cache(message) -> None:
                if message.get("type") == "http.response.start":
                    status = int(message.get("status", 0))
                    if 200 <= status < 300:
                        _remember_validated_owner_token(token)
                    elif status == 401:
                        _forget_validated_owner_token(token)
                await send(message)

            if not _AUTH_DEVICE_READ_REQUEST_SLOTS.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent device-management reads",
                    headers={"Retry-After": "1"},
                )(scope, receive, send)
                return
            try:
                await self.app(scope, receive, send_and_refresh_owner_cache)
            finally:
                _AUTH_DEVICE_READ_REQUEST_SLOTS.release()
            return

        bridge_session_read = method == "GET" and (
            path == "/bridge/v1/session"
            or re.fullmatch(
                r"/bridge/v1/operations/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",
                path,
            ) is not None
        )
        model_generation = method == "POST" and path == "/owner/v1/model/generate"
        if model_generation:
            downstream_send = send

            async def send_model_no_store(message) -> None:
                if message.get("type") == "http.response.start":
                    headers = list(message.get("headers", []))
                    if not any(name.lower() == b"cache-control" for name, _ in headers):
                        headers.append((b"cache-control", b"no-store"))
                    message = {**message, "headers": headers}
                await downstream_send(message)

            send = send_model_no_store

        if (
            (method not in {"POST", "PUT", "PATCH"} and not bridge_session_read and not model_generation)
            or not (
                model_generation
                or path.startswith("/auth/")
                or path.startswith("/v2/auth/")
                or path.startswith("/devices/")
                or path.startswith("/bridge/v1/")
            )
        ):
            await self.app(scope, receive, send)
            return

        body_limit = self.max_body_bytes
        if model_generation:
            # Reject unauthenticated callers before reading or buffering a potentially
            # large prompt. The route repeats the authoritative owner-session check.
            authorization_values = [
                value.decode("latin-1")
                for name, value in scope.get("headers", [])
                if name.lower() == b"authorization"
            ]
            if len(authorization_values) != 1:
                await Response(status_code=401, content="Authentication required")(
                    scope, receive, send
                )
                return
            try:
                token = _bearer(authorization_values[0])
            except HTTPException as error:
                await Response(status_code=error.status_code, content=error.detail)(
                    scope, receive, send
                )
                return
            application = scope.get("app")
            if application is None or not hasattr(application.state, "database"):
                await Response(status_code=503, content="Core database is unavailable")(
                    scope, receive, send
                )
                return
            try:
                is_valid = await _run_auth_with_slot(
                    _AUTH_MODEL_PREFLIGHT_SLOTS,
                    _AUTH_MODEL_PREFLIGHT_EXECUTOR,
                    _owner_session_is_valid_for_preflight,
                    application.state.database,
                    token,
                    saturation_detail="Too many concurrent model authentication checks",
                )
            except sqlite3.OperationalError as error:
                http_error = _sqlite_busy(error)
                await Response(
                    status_code=http_error.status_code,
                    content=http_error.detail,
                    headers=http_error.headers,
                )(scope, receive, send)
                return
            except HTTPException as error:
                await Response(
                    status_code=error.status_code,
                    content=error.detail,
                    headers=error.headers,
                )(scope, receive, send)
                return
            if not is_valid:
                _forget_validated_owner_token(token)
                await Response(status_code=401, content="Session is invalid or expired")(
                    scope, receive, send
                )
                return
            _remember_validated_owner_token(token)
            request_slots = _AUTH_MODEL_REQUEST_SLOTS
            body_limit = 1024 * 1024
        elif bridge_session_read:
            request_slots = _AUTH_BRIDGE_BODY_REQUEST_SLOTS
        elif path == "/auth/logout":
            request_slots = _AUTH_LOGOUT_REQUEST_SLOTS
        elif path == "/auth/recovery-key/rotate":
            request_slots = _AUTH_DEVICE_REVOKE_REQUEST_SLOTS
        elif path in {
            "/auth/sessions/recover/status",
        }:
            request_slots = _AUTH_RECOVERY_STATUS_REQUEST_SLOTS
        elif path in {
            "/auth/sessions/recover",
            "/auth/recovery/start",
            "/auth/recovery/challenge",
            "/auth/recovery/complete",
        }:
            request_slots = _AUTH_RECOVERY_REQUEST_SLOTS
        elif path == "/devices/claim":
            request_slots = _AUTH_DEVICE_CLAIM_REQUEST_SLOTS
        elif path == "/bridge/v1/pairing/claim":
            request_slots = _AUTH_BRIDGE_DEVICE_CLAIM_REQUEST_SLOTS
        elif path.startswith("/bridge/v1/"):
            request_slots = _AUTH_BRIDGE_BODY_REQUEST_SLOTS
        elif (
            path in {"/devices/pairing", "/devices/pairing/cancel", "/auth/recovery-key/rotate"}
            or path.startswith("/bridge/tls/")
            or (path.startswith("/devices/") and path.endswith(
                ("/approve", "/revoke", "/revoke-proof", "/grant-step-up")
            ))
        ):
            # Authenticate before reserving owner-only slots or buffering a
            # request body. The lookup is offloaded and separately bounded, so
            # unauthenticated callers cannot block the ASGI loop or fill the
            # owner mutation lanes. Routes repeat the check; the store performs
            # the authoritative check inside BEGIN IMMEDIATE.
            authorization_values = [
                value.decode("latin-1")
                for name, value in scope.get("headers", [])
                if name.lower() == b"authorization"
            ]
            if len(authorization_values) != 1:
                await Response(status_code=401, content="Authentication required")(
                    scope, receive, send
                )
                return
            try:
                token = _bearer(authorization_values[0])
            except HTTPException as error:
                await Response(status_code=error.status_code, content=error.detail)(
                    scope, receive, send
                )
                return
            application = scope.get("app")
            if application is None or not hasattr(application.state, "database"):
                await Response(status_code=503, content="Core database is unavailable")(
                    scope, receive, send
                )
                return
            is_revoke = path.startswith("/devices/") and path.endswith(("/revoke", "/revoke-proof"))
            recently_validated = is_revoke and _has_recently_validated_owner_token(token)
            if is_revoke and recently_validated:
                # A recently validated owner gets a reserved lane that invalid
                # bearer floods cannot occupy. The store still revalidates the
                # session inside the write transaction.
                preflight_slots = _AUTH_DEVICE_REVOKE_TRUSTED_PREFLIGHT_SLOTS
                preflight_executor = _AUTH_DEVICE_REVOKE_TRUSTED_PREFLIGHT_EXECUTOR
            elif is_revoke:
                preflight_slots = _AUTH_DEVICE_REVOKE_PREFLIGHT_SLOTS
                preflight_executor = _AUTH_DEVICE_REVOKE_PREFLIGHT_EXECUTOR
            else:
                preflight_slots = _AUTH_DEVICE_PREFLIGHT_SLOTS
                preflight_executor = _AUTH_DEVICE_PREFLIGHT_EXECUTOR
            if not preflight_slots.acquire(blocking=False):
                await Response(
                    status_code=429,
                    content="Too many concurrent device authentication checks",
                    headers={"Retry-After": "1"},
                )(scope, receive, send)
                return
            try:
                try:
                    is_valid = await _run_auth(
                        preflight_executor,
                        IdentityStore(application.state.database).session_is_valid,
                        token,
                    )
                except sqlite3.OperationalError as error:
                    http_error = _sqlite_busy(error)
                    await Response(
                        status_code=http_error.status_code,
                        content=http_error.detail,
                        headers=http_error.headers,
                    )(scope, receive, send)
                    return
            finally:
                preflight_slots.release()
            if not is_valid:
                _forget_validated_owner_token(token)
                await Response(status_code=401, content="Session is invalid or expired")(
                    scope, receive, send
                )
                return
            _remember_validated_owner_token(token)

            downstream_send = send

            async def send_and_reconcile_owner_cache(message) -> None:
                if message.get("type") == "http.response.start":
                    status = int(message.get("status", 0))
                    if 200 <= status < 300:
                        _remember_validated_owner_token(token)
                    elif status == 401:
                        _forget_validated_owner_token(token)
                await downstream_send(message)

            send = send_and_reconcile_owner_cache
            if path.startswith("/devices/") and path.endswith(("/revoke", "/revoke-proof")):
                request_slots = _AUTH_DEVICE_REVOKE_REQUEST_SLOTS
            elif path.startswith("/devices/") and path.endswith("/grant-step-up"):
                request_slots = _AUTH_DEVICE_GRANT_STEP_UP_REQUEST_SLOTS
            else:
                request_slots = _AUTH_DEVICE_OWNER_REQUEST_SLOTS
        else:
            request_slots = _AUTH_REQUEST_SLOTS

        if not request_slots.acquire(blocking=False):
            await Response(status_code=429, content="Too many concurrent authentication requests")(
                scope, receive, send
            )
            return

        try:
            lengths = [
                value for name, value in scope.get("headers", [])
                if name.lower() == b"content-length"
            ]
            if len(lengths) > 1:
                await Response(status_code=400, content="Invalid Content-Length")(scope, receive, send)
                return
            if lengths:
                try:
                    declared = int(lengths[0])
                except (TypeError, ValueError):
                    await Response(status_code=400, content="Invalid Content-Length")(scope, receive, send)
                    return
                if declared < 0:
                    await Response(status_code=400, content="Invalid Content-Length")(scope, receive, send)
                    return
                if declared > body_limit:
                    await Response(status_code=413, content="Request body too large")(scope, receive, send)
                    return

            chunks: list[bytes] = []
            total = 0
            deadline = time.monotonic() + _BODY_READ_TIMEOUT_SECONDS
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    await Response(status_code=408, content="Request body read timed out")(
                        scope, receive, send
                    )
                    return
                try:
                    message = await asyncio.wait_for(
                        receive(),
                        timeout=min(remaining, _BODY_CHUNK_TIMEOUT_SECONDS),
                    )
                except asyncio.TimeoutError:
                    await Response(status_code=408, content="Request body read timed out")(
                        scope, receive, send
                    )
                    return
                if message["type"] == "http.disconnect":
                    # The body middleware must complete its ASGI response
                    # contract even when the client disappears mid-upload.
                    try:
                        await Response(status_code=400, content="Client disconnected")(
                            scope, receive, send
                        )
                    except OSError:
                        # Some ASGI servers reject writes to a closed peer.
                        pass
                    return
                if message["type"] != "http.request":
                    continue
                chunk = message.get("body", b"")
                total += len(chunk)
                if total > body_limit:
                    await Response(status_code=413, content="Request body too large")(scope, receive, send)
                    return
                chunks.append(chunk)
                if not message.get("more_body", False):
                    break

            body = b"".join(chunks)
            if bridge_session_read and body:
                await Response(
                    status_code=400,
                    content="Bridge request body is not allowed",
                    headers={"Cache-Control": "no-store"},
                )(scope, receive, send)
                return
            replayed = False

            async def replay_receive():
                nonlocal replayed
                if not replayed:
                    replayed = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return {"type": "http.disconnect"}

            await self.app(scope, replay_receive, send)
        finally:
            request_slots.release()


class SetupTokenState:
    """One-process bootstrap credential with explicit best-effort zeroization."""

    def __init__(self, token: bytes | bytearray | None = None) -> None:
        # Bootstrap credentials are accepted only through the explicit
        # one-shot stdin handoff from the Desktop supervisor.
        self._token = bytearray(token if token is not None else b"")
        self._lock = threading.Lock()

    def available(self) -> bool:
        with self._lock:
            return len(self._token) >= 32

    def matches(self, provided: bytes) -> bool:
        with self._lock:
            return len(self._token) >= 32 and hmac.compare_digest(provided, self._token)

    def consume(self) -> None:
        with self._lock:
            for index in range(len(self._token)):
                self._token[index] = 0
            self._token.clear()

    def consume_if_owner_exists(self, database) -> None:
        if IdentityStore(database).owner_exists():
            self.consume()


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)


class SessionRecoveryBody(BaseModel):
    # Core Lite is bundled and launched by its matching Desktop release. The
    # supported recovery client always sends both the operation ID and a
    # per-submission attempt ID; legacy password-only requests are rejected.
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)
    recovery_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")


class SessionRecoveryStatusBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recovery_id: str = Field(pattern=r"^[0-9a-f]{32}$")


class OwnerRecoveryStartBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recovery_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    recovery_key: str = Field(min_length=40, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


class OwnerRecoveryChallengeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recovery_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    recovery_key: str = Field(min_length=40, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    device_id: str = Field(min_length=16, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")


class OwnerRecoveryCompleteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recovery_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    recovery_key: str = Field(min_length=40, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    new_password: str = Field(min_length=12, max_length=1024)
    device_id: str | None = Field(default=None, min_length=16, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    challenge_id: str | None = Field(default=None, min_length=24, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    signature: str | None = Field(default=None, min_length=80, max_length=128)


class OwnerLoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=1024)
    client_id: str | None = Field(
        default=None,
        min_length=32,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    request_id: str | None = Field(
        default=None,
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
    )


class OwnerLoginHandoffBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(min_length=32, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    request_id: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")


class DeviceClaimBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pairing_code: str = Field(min_length=32, max_length=128)
    device_name: str = Field(min_length=1, max_length=80)
    public_key: str = Field(min_length=40, max_length=128)
    signature: str = Field(min_length=80, max_length=256)


class BridgeTlsStageBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bind_host: str = Field(min_length=7, max_length=15)
    bind_port: int = Field(ge=1, le=65535)
    certificate_pem: str = Field(min_length=1, max_length=8192)
    private_key_pem: str = Field(min_length=1, max_length=4096)


class BridgeTlsGenerationBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    generation: str = Field(min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$")
    bind_host: str = Field(min_length=7, max_length=15)
    bind_port: int = Field(ge=1, le=65535)


class BridgeTlsRetireBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    generation: str = Field(min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$")


class DeviceSessionProofBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=24, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    signature: str = Field(min_length=80, max_length=128)


class DeviceKeyRotationStartBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    new_public_key: str = Field(min_length=44, max_length=44, pattern=r"^[A-Za-z0-9+/]{43}=$")


class DeviceKeyRotationProofBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    old_signature: str = Field(min_length=80, max_length=128)
    new_signature: str = Field(min_length=80, max_length=128)


class DeviceGrantStepUpBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(
        pattern=r"^(device\.operations_write|device\.shared_read)$"
    )
    password: str = Field(min_length=12, max_length=1024)


class DeviceOperationAccessBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool
    proof: str | None = Field(default=None, min_length=40, max_length=128, pattern=r"^[A-Za-z0-9_-]{40,128}$")


class DeviceRevocationProofBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proof: str = Field(min_length=40, max_length=128, pattern=r"^[A-Za-z0-9_-]{40,128}$")


def _store(request: Request) -> IdentityStore:
    return IdentityStore(request.app.state.database)


def _prepare_authenticated_device_notifications(request: Request, token: str):
    store = _store(request)
    with request.app.state.database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = store.get_device_session_in_connection(connection, token)
        if session is None or not store.device_session_has_scope_in_connection(
            connection, token, "device:session:self"
        ):
            return None
        device_id = str(session["device_id"])
        items = request.app.state.notification_outbox.prepare_poll_in_connection(
            connection, device_id=device_id,
        )
        return {"device_id": device_id, "notifications": items}


def _mark_authenticated_device_notifications_delivered(
    request: Request, token: str, device_id: str, obligation_ids: list[str],
) -> None:
    """Runs after the HTTP response send; failed sends leave obligations retryable."""
    store = _store(request)
    with request.app.state.database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = store.get_device_session_in_connection(connection, token)
        if session is None or str(session["device_id"]) != device_id:
            return
        if not store.device_session_has_scope_in_connection(
            connection, token, "device:session:self"
        ):
            return
        request.app.state.notification_outbox.mark_delivered_in_connection(
            connection, device_id=device_id, obligation_ids=obligation_ids,
        )


def _ack_authenticated_device_notification(request: Request, token: str, obligation_id: str):
    store = _store(request)
    with request.app.state.database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = store.get_device_session_in_connection(connection, token)
        if session is None or not store.device_session_has_scope_in_connection(
            connection, token, "device:session:self"
        ):
            return None
        if not isinstance(obligation_id, str) or not obligation_id or len(obligation_id) > 128:
            return False
        return request.app.state.notification_outbox.acknowledge_in_connection(
            connection, device_id=session["device_id"], obligation_id=obligation_id,
        )


def _device_session_lane(request: Request):
    """Keep remote Bridge work separate from local device-session capacity."""
    if request.url.path.startswith("/bridge/v1/"):
        return (
            _AUTH_BRIDGE_SESSION_SLOTS,
            _AUTH_BRIDGE_SESSION_EXECUTOR,
            "Too many concurrent Bridge requests",
        )
    return (
        _AUTH_DEVICE_SESSION_SLOTS,
        _AUTH_DEVICE_SESSION_EXECUTOR,
        "Too many concurrent device session requests",
    )


def _sqlite_busy(error: sqlite3.OperationalError) -> HTTPException:
    message = str(error).lower()
    if "locked" not in message and "busy" not in message:
        raise error
    return HTTPException(
        status_code=503,
        detail="Core database is temporarily busy",
        headers={"Retry-After": "1"},
    )


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def _require_owner(request: Request, authorization: str | None) -> str:
    token = _bearer(authorization)
    try:
        is_valid = _store(request).session_is_valid(token)
    except sqlite3.OperationalError as error:
        raise _sqlite_busy(error) from error
    if not is_valid:
        _forget_validated_owner_token(token)
        raise HTTPException(status_code=401, detail="Session is invalid or expired")
    return token


async def _require_owner_async(
    request: Request,
    authorization: str | None,
    *,
    executor: ThreadPoolExecutor = _AUTH_SESSION_EXECUTOR,
) -> str:
    token = _bearer(authorization)
    try:
        is_valid = await _run_auth(
            executor, _store(request).session_is_valid, token
        )
    except sqlite3.OperationalError as error:
        raise _sqlite_busy(error) from error
    if not is_valid:
        _forget_validated_owner_token(token)
        raise HTTPException(status_code=401, detail="Session is invalid or expired")
    return token


def _recovery_storage_unavailable(error: sqlite3.OperationalError) -> HTTPException:
    """Report retryable recovery storage failures without guessing commit state."""
    return HTTPException(
        status_code=503,
        detail=(
            "Recovery storage is temporarily unavailable; the operation may have committed. "
            "Reuse the same recovery_id and check its status before starting another operation."
        ),
        headers={"Retry-After": "1"},
    )


async def _run_auth(executor: ThreadPoolExecutor, operation, *args):
    """Run blocking identity work outside the shared ASGI worker pool."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, partial(operation, *args))


async def _run_auth_with_slot(
    slots: threading.BoundedSemaphore,
    executor: ThreadPoolExecutor,
    operation,
    *args,
    saturation_detail: str = "Too many concurrent Desktop login reservations",
):
    """Keep a bounded admission slot until executor work finishes, even on cancellation."""
    if not slots.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail=saturation_detail,
            headers={"Retry-After": "1"},
        )
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(executor, partial(operation, *args))
    except BaseException:
        slots.release()
        raise
    # Shield the executor future from request cancellation. The done callback
    # retrieves worker failures even when the HTTP waiter has already gone away,
    # then releases capacity only after the callable has really ended.
    def finish_reservation(completed: asyncio.Future) -> None:
        try:
            if not completed.cancelled():
                completed.exception()
        finally:
            slots.release()

    future.add_done_callback(finish_reservation)
    return await asyncio.shield(future)


_DEVICE_CURSOR_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,80}$")


def _encode_device_cursor(device: dict[str, object]) -> str:
    payload = json.dumps(
        [device["created_at"], device["device_id"]],
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_device_cursor(cursor: str | None) -> tuple[str, str] | None:
    if cursor is None:
        return None
    if not isinstance(cursor, str) or not cursor or len(cursor) > 512:
        raise HTTPException(status_code=400, detail="Invalid device cursor")
    if any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for character in cursor):
        raise HTTPException(status_code=400, detail="Invalid device cursor")
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        values = json.loads(decoded.decode("utf-8"))
        if (
            not isinstance(values, list)
            or len(values) != 2
            or not isinstance(values[0], str)
            or not isinstance(values[1], str)
            or len(values[0]) > 40
            or not _DEVICE_CURSOR_ID_RE.fullmatch(values[1])
        ):
            raise ValueError
        datetime.fromisoformat(values[0].replace("Z", "+00:00"))
        return values[0], values[1]
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid device cursor") from error


def create_identity_router(
    setup_token_state: SetupTokenState | None = None,
) -> APIRouter:
    router = APIRouter()
    setup_token_state = setup_token_state or SetupTokenState()

    @router.get("/internal/bridge/challenge")
    async def prove_core_process_identity(
        request: Request, response: Response, nonce: str = Query(...)
    ):
        response.headers["Cache-Control"] = "no-store"
        if len(nonce) != 64 or any(
            character not in "0123456789abcdef" for character in nonce
        ):
            raise HTTPException(status_code=400, detail="Invalid Core identity challenge")
        bridge_secret = getattr(request.app.state, "bridge_secret", None)
        if not isinstance(bridge_secret, bytearray) or len(bridge_secret) != 64:
            raise HTTPException(status_code=503, detail="Core identity proof is unavailable")
        proof = hmac.new(
            bridge_secret, bytes.fromhex(nonce), hashlib.sha256
        ).hexdigest()
        return {"proof": proof}

    @router.get("/internal/bridge/shutdown/challenge")
    async def prove_desktop_shutdown_authority(
        request: Request,
        response: Response,
        nonce: str = Query(...),
        request_proof: str | None = Header(None, alias="X-GLAFIRA-Bridge-Shutdown-Request"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if len(nonce) != 64 or any(
            character not in "0123456789abcdef" for character in nonce
        ):
            raise HTTPException(status_code=400, detail="Invalid Desktop shutdown challenge")
        bridge_secret = getattr(request.app.state, "bridge_secret", None)
        store = getattr(request.app.state, "bridge_shutdown_challenge_store", None)
        peer = request.client
        if (
            not isinstance(bridge_secret, bytearray)
            or len(bridge_secret) != 64
            or store is None
            or peer is None
        ):
            raise HTTPException(status_code=503, detail="Desktop shutdown control is unavailable")
        try:
            peer_is_loopback = ipaddress.ip_address(peer.host).is_loopback
        except ValueError:
            peer_is_loopback = False
        if (
            not peer_is_loopback
            or request_proof is None
            or len(request_proof) != 64
            or any(character not in "0123456789abcdef" for character in request_proof)
        ):
            raise HTTPException(status_code=403, detail="Desktop shutdown authentication failed")
        expected_request_proof = hmac.new(
            bridge_secret,
            b"GET\n/internal/bridge/shutdown/challenge\n" + bytes.fromhex(nonce),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(request_proof, expected_request_proof):
            raise HTTPException(status_code=403, detail="Desktop shutdown authentication failed")
        if not store.issue(nonce, (peer.host, peer.port)):
            raise HTTPException(
                status_code=429,
                detail="Desktop shutdown challenge is temporarily unavailable",
                headers={"Retry-After": "1"},
            )
        proof = hmac.new(
            bridge_secret, bytes.fromhex(nonce), hashlib.sha256
        ).hexdigest()
        return {"proof": proof}

    @router.post("/internal/bridge/shutdown", status_code=202)
    async def request_desktop_shutdown(
        request: Request,
        response: Response,
        nonce: str = Header(..., alias="X-GLAFIRA-Bridge-Shutdown-Nonce"),
        proof: str = Header(..., alias="X-GLAFIRA-Bridge-Shutdown-Proof"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if (
            len(nonce) != 64
            or any(character not in "0123456789abcdef" for character in nonce)
            or len(proof) != 64
            or any(character not in "0123456789abcdef" for character in proof)
        ):
            raise HTTPException(status_code=403, detail="Desktop shutdown authentication failed")
        bridge_secret = getattr(request.app.state, "bridge_secret", None)
        store = getattr(request.app.state, "bridge_shutdown_challenge_store", None)
        peer = request.client
        if (
            not isinstance(bridge_secret, bytearray)
            or len(bridge_secret) != 64
            or store is None
            or peer is None
        ):
            raise HTTPException(status_code=503, detail="Desktop shutdown control is unavailable")
        if not store.consume(nonce, (peer.host, peer.port)):
            raise HTTPException(status_code=403, detail="Desktop shutdown authentication failed")
        expected = hmac.new(
            bridge_secret,
            b"POST\n/internal/bridge/shutdown\n" + bytes.fromhex(nonce),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(proof, expected):
            raise HTTPException(status_code=403, detail="Desktop shutdown authentication failed")
        shutdown_requested = getattr(request.app.state, "shutdown_requested", None)
        if shutdown_requested is None or not callable(getattr(shutdown_requested, "set", None)):
            raise HTTPException(status_code=503, detail="Desktop shutdown control is unavailable")
        request.app.state.shutdown_started = True
        if shutdown_requested.is_set():
            return JSONResponse(
                status_code=202,
                content={"status": "shutting_down"},
                headers={"Cache-Control": "no-store"},
            )

        async def signal_shutdown() -> None:
            shutdown_requested.set()

        return JSONResponse(
            status_code=202,
            content={"status": "shutting_down"},
            background=BackgroundTask(signal_shutdown),
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/auth/client-id")
    async def get_desktop_client_id(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        try:
            client_id = await _run_auth(
                _AUTH_CLIENT_ID_EXECUTOR, _store(request).get_or_create_desktop_client_id
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {"client_id": client_id}

    @router.get("/auth/setup/status")
    async def get_owner_setup_status(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        try:
            initialized = await _run_auth(
                _AUTH_SESSION_EXECUTOR, _store(request).owner_exists
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if initialized:
            setup_token_state.consume()
        return {"owner_initialized": initialized}

    @router.post("/auth/setup", status_code=201)
    async def setup_owner(
        body: PasswordBody,
        request: Request,
        response: Response,
        setup_token: str | None = Header(default=None, alias="X-GLAFIRA-Setup-Token"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if not setup_token_state.available():
            raise HTTPException(status_code=503, detail="Trusted setup channel is not configured")
        try:
            provided_token = setup_token.encode("ascii") if isinstance(setup_token, str) else b""
        except UnicodeEncodeError:
            raise HTTPException(status_code=403, detail="Bootstrap token is invalid")
        if not setup_token_state.matches(provided_token):
            raise HTTPException(status_code=403, detail="Bootstrap token is invalid")
        try:
            recovery_key = await _run_auth(
                _AUTH_GENERAL_EXECUTOR, _store(request).setup_owner, body.password
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner setup is temporarily unavailable",
                headers={"Retry-After": "1"},
            ) from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        except IdentityError as error:
            setup_token_state.consume()
            raise HTTPException(status_code=409, detail="Owner credentials are already initialized") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Owner password is invalid") from error
        setup_token_state.consume()
        return {"initialized": True, "recovery_key": recovery_key}

    @router.post("/auth/recovery-key/rotate")
    async def rotate_owner_recovery_key(
        body: PasswordBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Replace the owner-held recovery key after fresh owner authentication."""
        response.headers["Cache-Control"] = "no-store"
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_GRANT_STEP_UP_EXECUTOR
        )
        try:
            recovery_key = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).rotate_owner_recovery_key,
                owner_token,
                body.password,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Recovery-key rotation is temporarily unavailable",
                headers={"Retry-After": "1"},
            ) from error
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Recovery-key rotation input is invalid") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if recovery_key is None:
            raise HTTPException(status_code=403, detail="Owner password verification failed")
        return {"recovery_key": recovery_key}

    @router.post("/auth/login")
    async def login_owner(
        body: OwnerLoginBody,
        request: Request,
        response: Response,
    ):
        response.headers["Cache-Control"] = "no-store"
        if (body.request_id is None) != (body.client_id is None):
            raise HTTPException(
                status_code=400,
                detail="Desktop login requires both a client identity and a request identifier",
            )
        try:
            login_generation = None
            if body.client_id is not None:
                # Keep reservation work bounded even if the HTTP request is
                # cancelled while its executor callable is still queued/running.
                # Capacity matches the global auth-request limit; client-ID reads
                # remain on their independent executor lane.
                login_generation = await _run_auth_with_slot(
                    _AUTH_LOGIN_RESERVATION_SLOTS,
                    _AUTH_LOGIN_RESERVATION_EXECUTOR,
                    _store(request).reserve_desktop_login_generation,
                    body.client_id,
                )
                if login_generation is None:
                    raise HTTPException(status_code=401, detail="Desktop client identity is invalid")
            token = await _run_auth(
                _AUTH_GENERAL_EXECUTOR,
                _store(request).authenticate,
                body.password,
                body.client_id,
                body.request_id,
                login_generation,
            )
        except IdentityLoginSupersededError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentitySessionLimitError as error:
            raise HTTPException(
                status_code=409,
                detail="Maximum active sessions reached; recover sessions with the owner password",
            ) from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if token is None:
            raise HTTPException(status_code=401, detail="Credentials are invalid or login is temporarily unavailable")
        if body.client_id is not None:
            # Desktop sessions remain pending until DPAPI protection succeeds
            # and the client explicitly commits the replacement token.
            _clear_validated_owner_tokens()
        _remember_validated_owner_token(token)
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": 60 if body.client_id is not None else 43200,
        }

    @router.post("/auth/login/commit")
    async def commit_owner_login(
        body: OwnerLoginHandoffBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        try:
            committed = await _run_auth(
                _AUTH_GENERAL_EXECUTOR,
                _store(request).commit_login,
                token,
                body.client_id,
                body.request_id,
            )
        except IdentityLoginSupersededError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if not committed:
            _forget_validated_owner_token(token)
            raise HTTPException(status_code=409, detail="Desktop login is stale or expired")
        _remember_validated_owner_token(token)
        return {"committed": True}

    @router.post("/auth/login/cancel")
    async def cancel_owner_login(
        body: OwnerLoginHandoffBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        try:
            state = await _run_auth(
                _AUTH_GENERAL_EXECUTOR,
                _store(request).cancel_login,
                token,
                body.client_id,
                body.request_id,
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if state == "committed":
            _remember_validated_owner_token(token)
        else:
            _forget_validated_owner_token(token)
        return {"state": state}

    @router.get("/auth/session")
    async def get_owner_session(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        try:
            # This lookup validates the token and returns its remaining lifetime
            # in one SQLite query; do not perform a separate validity lookup.
            remaining = await _run_auth(
                _AUTH_SESSION_EXECUTOR, _store(request).session_remaining_seconds, token
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if remaining is None:
            _forget_validated_owner_token(token)
            raise HTTPException(status_code=401, detail="Session is invalid or expired")
        _remember_validated_owner_token(token)
        return {"authenticated": True, "expires_in": remaining}

    @router.post("/auth/sessions/recover")
    async def recover_owner_sessions(
        body: SessionRecoveryBody,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        """Run or replay one password-authenticated, idempotent session recovery."""
        response.headers["Cache-Control"] = "no-store"
        if idempotency_key != body.recovery_id:
            raise HTTPException(status_code=400, detail="Idempotency-Key must match recovery_id")
        try:
            revoked = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).recover_sessions,
                body.password,
                body.recovery_id,
                body.attempt_id,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Committed recovery receipt is unreadable; "
                    "do not retry the recovery operation"
                ),
                headers={"Retry-After": "1"},
            ) from error
        except IdentityRecoveryExpiredError as error:
            # The store commits the expiry tombstone before raising. Do not
            # perform a second lookup that could mask the confirmed 410 outcome.
            raise HTTPException(
                status_code=410,
                detail="Recovery receipt expired; start a new recovery operation",
            ) from error
        except sqlite3.OperationalError as error:
            raise _recovery_storage_unavailable(error) from error
        if revoked is None:
            raise HTTPException(
                status_code=401,
                detail="Owner credentials are invalid or recovery receipt is unavailable",
            )
        # Invalidate only sessions revoked by this newly committed operation.
        # Replaying a receipt must not evict admission for later sessions, and
        # invalidation must happen even if receipt delivery fails below.
        _forget_validated_owner_token_fingerprints(
            getattr(revoked, "revoked_token_fingerprints", ())
        )
        try:
            receipt = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).get_recovery_receipt,
                body.recovery_id,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(
                status_code=503,
                detail="Stored recovery receipt is unreadable",
                headers={"Retry-After": "1"},
            ) from error
        except sqlite3.OperationalError as error:
            raise _recovery_storage_unavailable(error) from error
        if receipt is None:
            raise HTTPException(
                status_code=503,
                detail="Committed recovery receipt is temporarily unavailable",
                headers={"Retry-After": "1"},
            )
        if receipt.get("status") == "expired":
            raise HTTPException(
                status_code=410,
                detail="Recovery receipt expired; start a new recovery operation",
            )
        return receipt

    @router.post("/auth/sessions/recover/status")
    async def get_owner_session_recovery_receipt(
        body: SessionRecoveryStatusBody,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        """Read a committed recovery receipt without putting its capability in the URL."""
        response.headers["Cache-Control"] = "no-store"
        if idempotency_key != body.recovery_id:
            raise HTTPException(status_code=400, detail="Idempotency-Key must match recovery_id")
        try:
            receipt = await _run_auth_with_slot(
                _AUTH_RECOVERY_STATUS_SLOTS,
                _AUTH_RECOVERY_STATUS_EXECUTOR,
                _store(request).get_recovery_receipt,
                body.recovery_id,
                saturation_detail="Recovery receipt lookup capacity is temporarily exhausted",
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(
                status_code=503,
                detail="Stored recovery receipt is unreadable",
                headers={"Retry-After": "1"},
            ) from error
        except sqlite3.OperationalError as error:
            raise _recovery_storage_unavailable(error) from error
        if receipt is None:
            raise HTTPException(status_code=404, detail="Recovery receipt not found")
        if receipt.get("status") == "expired":
            raise HTTPException(
                status_code=410,
                detail="Recovery receipt expired; start a new recovery operation",
            )
        return receipt
    @router.post("/auth/recovery/start", status_code=202)
    async def start_owner_recovery(
        body: OwnerRecoveryStartBody,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if idempotency_key != body.recovery_id:
            raise HTTPException(status_code=400, detail="Idempotency-Key must match recovery_id")
        try:
            result = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).start_owner_recovery,
                body.recovery_key,
                body.recovery_id,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner recovery is temporarily unavailable",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(status_code=503, detail="Owner recovery state is unavailable") from error
        except IdentityOwnerRecoveryConflictError as error:
            raise HTTPException(
                status_code=409,
                detail="A different owner recovery attempt is already pending",
            ) from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if result is None:
            raise HTTPException(status_code=401, detail="Recovery credentials are invalid")
        return result

    @router.post("/auth/recovery/challenge", status_code=201)
    async def create_owner_recovery_challenge(
        body: OwnerRecoveryChallengeBody,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if idempotency_key != body.recovery_id:
            raise HTTPException(status_code=400, detail="Idempotency-Key must match recovery_id")
        try:
            result = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).create_owner_recovery_challenge,
                body.recovery_key,
                body.recovery_id,
                body.device_id,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner recovery is temporarily unavailable",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityOwnerRecoveryTooEarlyError as error:
            raise HTTPException(
                status_code=425,
                detail="The 24-hour recovery delay has not elapsed",
                headers={"Retry-After": str(error.remaining_seconds)},
            ) from error
        except IdentityOwnerRecoveryProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Trusted-device proof is unavailable") from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(status_code=503, detail="Owner recovery state is unavailable") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if result is None:
            raise HTTPException(status_code=401, detail="Recovery credentials are invalid")
        return result

    @router.post("/auth/recovery/complete")
    async def complete_owner_recovery(
        body: OwnerRecoveryCompleteBody,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        response.headers["Cache-Control"] = "no-store"
        if idempotency_key != body.recovery_id:
            raise HTTPException(status_code=400, detail="Idempotency-Key must match recovery_id")
        try:
            result = await _run_auth(
                _AUTH_RECOVERY_EXECUTOR,
                _store(request).complete_owner_recovery,
                body.recovery_key,
                body.recovery_id,
                body.new_password,
                body.device_id,
                body.challenge_id,
                body.signature,
            )
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner recovery is temporarily unavailable",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityOwnerRecoveryTooEarlyError as error:
            raise HTTPException(
                status_code=425,
                detail="The 24-hour recovery delay has not elapsed",
                headers={"Retry-After": str(error.remaining_seconds)},
            ) from error
        except IdentityOwnerRecoveryProofRequiredError as error:
            raise HTTPException(status_code=409, detail="A trusted-device proof is required") from error
        except IdentityOwnerRecoveryProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Trusted-device proof is invalid or expired") from error
        except IdentityRecoveryReceiptUnavailableError as error:
            raise HTTPException(status_code=503, detail="Owner recovery state is unavailable") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="New owner password is invalid") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if result is None:
            raise HTTPException(status_code=401, detail="Recovery credentials are invalid")
        _forget_validated_owner_token_fingerprints(
            result.pop("_revoked_token_fingerprints", ())
        )
        return result

    @router.post("/auth/logout", status_code=204)
    async def logout_owner(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        token = _bearer(authorization)
        try:
            revoked = await _run_auth(
                _AUTH_LOGOUT_EXECUTOR, _store(request).revoke_session, token
            )
            if not revoked:
                _forget_validated_owner_token(token)
                raise HTTPException(status_code=401, detail="Session is invalid or expired")
            _forget_validated_owner_token(token)
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        response.status_code = 204
        return response

    @router.post("/devices/pairing", status_code=201)
    async def start_device_pairing(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        require_bridge: bool = Query(default=False),
    ):
        """Create a short-lived one-time pairing challenge for the owner UI."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        settings = request.app.state.settings
        bridge_enabled = settings.bridge_host is not None
        certificate_sha256 = request.app.state.bridge_certificate_sha256
        if bridge_enabled and certificate_sha256 is None:
            raise HTTPException(status_code=503, detail="Bridge TLS identity is unavailable")
        bridge_metadata = {
            "bridge_enabled": bridge_enabled,
            "bridge_url": (
                f"https://{settings.bridge_host}:{settings.bridge_port}"
                if bridge_enabled else None
            ),
            "certificate_sha256": (
                f"sha256:{certificate_sha256}" if certificate_sha256 is not None else None
            ),
        }
        # Desktop QR pairing must not create a claim that cannot be delivered
        # over the TLS Bridge. The local Core API keeps its existing pairing
        # behavior for internal callers that do not require a Bridge endpoint.
        if require_bridge and not bridge_enabled:
            return bridge_metadata
        try:
            challenge = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR, _store(request).start_pairing, owner_token
            )
            return {**challenge, **bridge_metadata}
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityPairingLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="Too many active pairing challenges",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/devices/pairing/cancel")
    async def cancel_device_pairing(
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        """Retire unconsumed challenges when a pairing response was lost."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        try:
            cancelled = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).cancel_active_pairings,
                owner_token,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {"cancelled": cancelled}

    @router.post("/bridge/v1/pairing/claim", status_code=202)
    @router.post("/devices/claim", status_code=202)
    async def claim_device(
        body: DeviceClaimBody, request: Request, response: Response
    ):
        """Register a signed device claim as pending owner approval.

        The local endpoint remains available to Desktop; the versioned Bridge
        alias admits only this bounded claim operation over the TLS listener.
        The device remains pending until the local owner explicitly approves it.
        """
        response.headers["Cache-Control"] = "no-store"
        allowed, retry_after = _consume_device_claim_attempt(body.pairing_code)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too many claims for this pairing challenge",
                headers={"Retry-After": str(retry_after)},
            )
        claim_executor = (
            _AUTH_BRIDGE_DEVICE_CLAIM_EXECUTOR
            if request.url.path == "/bridge/v1/pairing/claim"
            else _AUTH_DEVICE_CLAIM_EXECUTOR
        )
        try:
            return await _run_auth(
                claim_executor,
                partial(
                    _store(request).claim_pairing,
                    pairing_code=body.pairing_code,
                    device_name=body.device_name,
                    public_key=body.public_key,
                    signature=body.signature,
                ),
            )
        except IdentityError as error:
            raise HTTPException(status_code=409, detail="Pairing claim is invalid or expired") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Pairing claim is invalid") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.get("/devices")
    async def list_devices(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=512),
    ):
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_READ_EXECUTOR
        )
        after = _decode_device_cursor(cursor)
        response.headers["Cache-Control"] = "no-store"
        try:
            devices = await _run_auth(
                _AUTH_DEVICE_READ_EXECUTOR,
                _store(request).list_devices,
                owner_token,
                limit + 1,
                after,
            )
            has_more = len(devices) > limit
            page = devices[:limit]
            result = {"devices": page, "limit": limit}
            if has_more and page:
                result["next_cursor"] = _encode_device_cursor(page[-1])
            return result
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/devices/{device_id}/approve")
    async def approve_device(
        device_id: str,
        request: Request,
        authorization: str | None = Header(default=None),
    ):
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        try:
            await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).approve_device,
                device_id,
                owner_token,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found or cannot be approved") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {"device_id": device_id, "status": "trusted"}


    @router.post("/devices/{device_id}/key-rotation", status_code=201)
    async def start_device_key_rotation(
        device_id: str,
        body: DeviceKeyRotationStartBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Start an Owner-session-bound 24-hour planned key rotation."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            return await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).start_device_key_rotation,
                device_id, body.new_public_key, owner_token,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired") from error
        except IdentityDeviceKeyRotationError as error:
            raise HTTPException(status_code=409, detail="Device key rotation cannot be started") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/devices/{device_id}/key-rotation/{rotation_id}/proof")
    async def prove_device_key_rotation(
        device_id: str,
        rotation_id: str,
        body: DeviceKeyRotationProofBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Require independent old-key and new-key Ed25519 signatures."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            result = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).prove_device_key_rotation,
                device_id, rotation_id, body.old_signature, body.new_signature, owner_token,
            )
            return result
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired") from error
        except IdentityDeviceSessionInvalidError as error:
            raise HTTPException(status_code=409, detail="Both Device key proofs are required") from error
        except IdentityDeviceKeyRotationError as error:
            raise HTTPException(status_code=409, detail="Device key rotation is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/devices/{device_id}/key-rotation/{rotation_id}/commit")
    async def commit_device_key_rotation(
        device_id: str,
        rotation_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Commit the new key and revoke sessions in one Core Lite transaction."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            result = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).commit_device_key_rotation,
                device_id, rotation_id, owner_token,
            )
            return result
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired") from error
        except IdentityDeviceKeyRotationError as error:
            raise HTTPException(status_code=409, detail="Device key rotation is invalid, expired or not proofed") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error


    @router.post("/devices/{device_id}/key-rotation/{rotation_id}/cancel")
    async def cancel_device_key_rotation(
        device_id: str,
        rotation_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Cancel a pending/proofed rotation while preserving the old trusted key."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            return await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).cancel_device_key_rotation,
                device_id, rotation_id, owner_token,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired") from error
        except IdentityDeviceKeyRotationError as error:
            raise HTTPException(status_code=409, detail="Device key rotation cannot be cancelled") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/devices/{device_id}/grant-step-up")
    async def issue_device_grant_step_up_proof(
        device_id: str,
        body: DeviceGrantStepUpBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Issue a short-lived proof for one allowlisted Device grant action."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_REVOKE_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            proof = await _run_auth(
                _AUTH_DEVICE_GRANT_STEP_UP_EXECUTOR,
                _store(request).issue_owner_action_proof,
                device_id, owner_token, body.password, body.action,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Owner session is invalid or expired") from error
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityActionProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Owner Step-up action is not supported") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found or not trusted") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if proof is None:
            raise HTTPException(status_code=403, detail="Owner password verification failed")
        return {"proof": proof, "expires_in_seconds": 60, "action": body.action}

    @router.post("/devices/{device_id}/operations-write")
    async def set_device_operations_write(
        device_id: str,
        body: DeviceOperationAccessBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Explicitly grant or revoke task/project writes for one trusted device."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            grant_result = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).set_device_operations_write,
                device_id,
                body.enabled,
                owner_token,
                body.proof,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityActionProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Fresh Owner Step-up proof is required") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found or not trusted") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {
            "device_id": device_id,
            "scope": "device:operations:write",
            **grant_result,
        }

    @router.post("/devices/{device_id}/projects-read")
    async def set_device_shared_read(
        device_id: str,
        body: DeviceOperationAccessBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Explicitly grant or revoke shared project/task reads for one trusted device."""
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            grant_result = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                _store(request).set_device_shared_read,
                device_id,
                body.enabled,
                owner_token,
                body.proof,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityActionProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Fresh Owner Step-up proof is required") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found or not trusted") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {
            "device_id": device_id,
            "scope": "device:projects:read",
            **grant_result,
        }

    @router.post("/devices/{device_id}/revoke-proof")
    async def issue_device_revoke_proof(
        device_id: str,
        body: PasswordBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_REVOKE_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            proof = await _run_auth(
                _AUTH_DEVICE_REVOKE_EXECUTOR,
                _store(request).issue_owner_action_proof,
                device_id,
                owner_token,
                body.password,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityBusyError as error:
            raise HTTPException(
                status_code=503,
                detail="Owner authentication capacity is temporarily exhausted",
                headers={"Retry-After": "1"},
            ) from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found or not trusted") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if proof is None:
            raise HTTPException(status_code=403, detail="Owner password verification failed")
        return {"proof": proof, "expires_in_seconds": 60}

    @router.post("/devices/{device_id}/revoke")
    async def revoke_device(
        device_id: str,
        body: DeviceRevocationProofBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_REVOKE_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            await _run_auth(
                _AUTH_DEVICE_REVOKE_EXECUTOR,
                _store(request).revoke_device,
                device_id,
                owner_token,
                body.proof,
            )
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityActionProofInvalidError as error:
            raise HTTPException(status_code=403, detail="Fresh owner authentication is required") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        return {"device_id": device_id, "status": "revoked"}

    @router.get("/devices/{device_id}/events")
    async def device_events(
        device_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        owner_token = await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_READ_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            return {
                "events": await _run_auth(
                    _AUTH_DEVICE_READ_EXECUTOR,
                    _store(request).device_events,
                    device_id,
                    owner_token,
                )
            }
        except IdentitySessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Session is invalid or expired") from error
        except IdentityError as error:
            raise HTTPException(status_code=404, detail="Device not found") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/bridge/v1/devices/{device_id}/session/challenge", status_code=201)
    @router.post("/devices/{device_id}/session/challenge", status_code=201)
    async def start_device_session_challenge(
        device_id: str, request: Request, response: Response
    ):
        """Issue a short-lived proof challenge to an owner-approved device."""
        response.headers["Cache-Control"] = "no-store"
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            return await _run_auth_with_slot(
                slots,
                executor,
                _store(request).start_device_session_challenge,
                device_id,
                saturation_detail=saturation_detail,
            )
        except IdentityDeviceSessionLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="Device session capacity is temporarily exhausted",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except IdentityDeviceSessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Device is not trusted") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/bridge/v1/session", status_code=201)
    @router.post("/devices/session", status_code=201)
    async def issue_device_session(
        body: DeviceSessionProofBody, request: Request, response: Response
    ):
        """Exchange a one-use Ed25519 proof for a short-lived device token."""
        response.headers["Cache-Control"] = "no-store"
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            return await _run_auth_with_slot(
                slots,
                executor,
                _store(request).issue_device_session,
                body.challenge_id,
                body.signature,
                saturation_detail=saturation_detail,
            )
        except IdentityDeviceSessionLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="Device session capacity is temporarily exhausted",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except IdentityDeviceSessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Device proof is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/bridge/v1/session/renew/challenge", status_code=201)
    @router.post("/devices/session/renew/challenge", status_code=201)
    async def start_device_session_renewal_challenge(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Create a renewal challenge bound to the presented active device token."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            return await _run_auth_with_slot(
                slots,
                executor,
                _store(request).start_device_session_renewal_challenge,
                token,
                saturation_detail=saturation_detail,
            )
        except IdentityDeviceSessionLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="Device session capacity is temporarily exhausted",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except IdentityDeviceSessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.post("/bridge/v1/session/renew")
    @router.post("/devices/session/renew")
    async def renew_device_session(
        body: DeviceSessionProofBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Atomically rotate a device token after fresh key proof."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            return await _run_auth_with_slot(
                slots,
                executor,
                _store(request).renew_device_session,
                token,
                body.challenge_id,
                body.signature,
                saturation_detail=saturation_detail,
            )
        except IdentityDeviceSessionLimitError as error:
            raise HTTPException(
                status_code=429,
                detail="Device session capacity is temporarily exhausted",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except IdentityDeviceSessionInvalidError as error:
            raise HTTPException(status_code=401, detail="Device session or proof is invalid or expired") from error
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error

    @router.get("/devices/session")
    async def get_device_session(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Return only the authenticated device's own session metadata."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        try:
            session = await _run_auth_with_slot(
                _AUTH_DEVICE_SESSION_SLOTS,
                _AUTH_DEVICE_SESSION_EXECUTOR,
                _store(request).get_device_session,
                token,
                saturation_detail="Too many concurrent device session requests",
            )
            has_scope = await _run_auth_with_slot(
                _AUTH_DEVICE_SESSION_SLOTS,
                _AUTH_DEVICE_SESSION_EXECUTOR,
                _store(request).device_session_has_scope,
                token,
                "device:session:self",
                saturation_detail="Too many concurrent device session requests",
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if session is None or not has_scope:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        return {"authenticated": True, **session}

    @router.get("/bridge/v1/notifications")
    @router.get("/devices/notifications")
    async def poll_device_notifications(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Poll only obligations bound to the exact authenticated trusted Device."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            prepared = await _run_auth_with_slot(
                slots, executor, _prepare_authenticated_device_notifications,
                request, token, saturation_detail=saturation_detail,
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if prepared is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        notifications = prepared["notifications"]
        device_id = prepared["device_id"]
        return JSONResponse(
            content={"notifications": notifications},
            headers={"Cache-Control": "no-store"},
            background=BackgroundTask(
                _mark_authenticated_device_notifications_delivered,
                request, token, device_id,
                [item["obligation_id"] for item in notifications],
            ),
        )

    @router.post("/bridge/v1/notifications/{obligation_id}/ack")
    @router.post("/devices/notifications/{obligation_id}/ack")
    async def acknowledge_device_notification(
        obligation_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Acknowledge receipt only for an obligation owned by this authenticated Device."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            acknowledged = await _run_auth_with_slot(
                slots, executor, _ack_authenticated_device_notification,
                request, token, obligation_id, saturation_detail=saturation_detail,
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if acknowledged is None:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        return {"acknowledged": acknowledged}

    @router.post("/bridge/v1/session/logout", status_code=204)
    @router.post("/devices/session/logout", status_code=204)
    async def logout_device_session(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Revoke only the presented device session."""
        response.headers["Cache-Control"] = "no-store"
        token = _bearer(authorization)
        slots, executor, saturation_detail = _device_session_lane(request)
        try:
            revoked = await _run_auth_with_slot(
                slots,
                executor,
                _store(request).revoke_device_session,
                token,
                saturation_detail=saturation_detail,
            )
        except sqlite3.OperationalError as error:
            raise _sqlite_busy(error) from error
        if not revoked:
            raise HTTPException(status_code=401, detail="Device session is invalid or expired")
        response.status_code = 204
        return response

    @router.get("/bridge/v1/session")
    async def bridge_session(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Expose only the authenticated device's own metadata over the TLS Bridge."""
        try:
            token = _bearer(authorization)
            session = await _run_auth_with_slot(
                _AUTH_BRIDGE_SESSION_SLOTS,
                _AUTH_BRIDGE_SESSION_EXECUTOR,
                _store(request).get_device_session,
                token,
                saturation_detail="Too many concurrent Bridge requests",
            )
            has_scope = await _run_auth_with_slot(
                _AUTH_BRIDGE_SESSION_SLOTS,
                _AUTH_BRIDGE_SESSION_EXECUTOR,
                _store(request).device_session_has_scope,
                token,
                "device:session:self",
                saturation_detail="Too many concurrent Bridge requests",
            )
            if session is None or not has_scope:
                raise HTTPException(status_code=401, detail="Device session is invalid or expired")
            response.headers["Cache-Control"] = "no-store"
            return {"authenticated": True, **session}
        except HTTPException as error:
            error.headers = {**(error.headers or {}), "Cache-Control": "no-store"}
            raise
        except sqlite3.OperationalError as error:
            busy = _sqlite_busy(error)
            busy.headers = {**(busy.headers or {}), "Cache-Control": "no-store"}
            raise busy from error

    @router.get("/bridge/tls/status")
    async def get_bridge_tls_status(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Return non-secret local Bridge TLS lifecycle metadata to the owner."""
        await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        store = request.app.state.bridge_certificate_store
        try:
            active_certificate = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR, store.active_certificate_metadata
            )
        except (OSError, ValueError) as error:
            raise HTTPException(status_code=503, detail="Bridge TLS status is unavailable") from error
        metadata = active_certificate["metadata"] if active_certificate is not None else None
        return {
            "enabled": active_certificate is not None,
            "active_generation": (
                active_certificate["generation"] if active_certificate is not None else None
            ),
            "listener_ready": bool(request.app.state.bridge_listener_ready),
            "configuration_error": request.app.state.bridge_tls_error,
            "certificate_sha256": (
                metadata.sha256_fingerprint if metadata is not None else None
            ),
            "not_valid_before": (
                metadata.not_valid_before.isoformat() if metadata is not None else None
            ),
            "not_valid_after": (
                metadata.not_valid_after.isoformat() if metadata is not None else None
            ),
        }

    @router.post("/bridge/tls/stage", status_code=201)
    async def stage_bridge_tls_generation(
        body: BridgeTlsStageBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$"),
    ):
        """Validate and securely stage owner-supplied PEM without activating it."""
        await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            bind_address = ipaddress.ip_address(body.bind_host)
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Bridge bind host must be a specific IPv4 address") from error
        if (
            not isinstance(bind_address, ipaddress.IPv4Address)
            or bind_address.is_loopback
            or bind_address.is_unspecified
            or bind_address.is_multicast
            or str(bind_address) != body.bind_host
        ):
            raise HTTPException(status_code=400, detail="Bridge bind host must be a specific IPv4 address")
        try:
            certificate_pem = body.certificate_pem.encode("ascii")
            private_key_pem = body.private_key_pem.encode("ascii")
            store = request.app.state.bridge_certificate_store
            staged = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                request.app.state.bridge_tls_saga.stage,
                idempotency_key,
                certificate_pem,
                private_key_pem,
                body.bind_host,
            )
            generation = staged.target_generation
            certificate_path, private_key_path = store._generation_paths(generation)
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS staging did not complete") from error
        except (UnicodeEncodeError, ValueError) as error:
            raise HTTPException(status_code=400, detail="Bridge TLS certificate material is invalid") from error
        except OSError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS storage is unavailable") from error
        return {
            "operation_id": staged.operation_id,
            "replayed": staged.replayed,
            "generation": generation,
            "bind_host": body.bind_host,
            "bind_port": body.bind_port,
            "certificate_path": str(certificate_path),
            "private_key_path": str(private_key_path),
            "certificate_sha256": staged.metadata.sha256_fingerprint,
            "not_valid_before": staged.metadata.not_valid_before,
            "not_valid_after": staged.metadata.not_valid_after,
            "subject": staged.metadata.subject,
        }

    @router.post("/bridge/tls/activate")
    async def activate_bridge_tls_generation(
        body: BridgeTlsGenerationBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$"),
    ):
        """Commit the active generation only after Desktop confirms listener readiness."""
        await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        store = request.app.state.bridge_certificate_store
        saga = request.app.state.bridge_tls_saga
        try:
            replay = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                saga.replay,
                idempotency_key,
                "activate",
                {
                    "generation": body.generation,
                    "bind_host": body.bind_host,
                    "bind_port": body.bind_port,
                },
            )
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=409, detail="The prior Bridge TLS operation did not complete") from error
        if replay is not None:
            return {
                "operation_id": replay.operation_id,
                "replayed": True,
                "enabled": True,
                "generation": replay.target_generation,
                "certificate_sha256": None,
                "not_valid_after": None,
            }
        certificate_path, private_key_path = store._generation_paths(body.generation)
        settings = request.app.state.settings
        expected_fingerprint = request.app.state.bridge_certificate_sha256
        if (
            settings.bridge_host != body.bind_host
            or settings.bridge_port != body.bind_port
            or settings.tls_cert_file != certificate_path
            or settings.tls_key_file != private_key_path
            or not request.app.state.bridge_listener_ready
            or not isinstance(expected_fingerprint, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_fingerprint)
        ):
            raise HTTPException(
                status_code=409,
                detail="Bridge TLS listener is not ready for the staged generation",
            )
        try:
            metadata = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                request.app.state.bridge_tls_saga.activate,
                idempotency_key,
                body.generation,
                body.bind_host,
                body.bind_port,
                expected_fingerprint,
            )
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS activation did not complete") from error
        except BridgeCertificateMismatchError as error:
            raise HTTPException(
                status_code=409,
                detail="Bridge TLS generation differs from the active listener certificate",
            ) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Bridge TLS generation cannot be activated") from error
        except OSError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS activation is unavailable") from error
        request.app.state.bridge_certificate_sha256 = metadata.metadata.sha256_fingerprint
        return {
            "operation_id": metadata.operation_id,
            "replayed": metadata.replayed,
            "enabled": True,
            "generation": body.generation,
            "certificate_sha256": metadata.metadata.sha256_fingerprint,
            "not_valid_after": metadata.metadata.not_valid_after,
        }

    @router.post("/bridge/tls/disable", status_code=200)
    async def disable_bridge_tls(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$"),
    ):
        """Commit local Bridge disablement after Desktop confirms a no-Bridge restart."""
        await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        saga = request.app.state.bridge_tls_saga
        try:
            replay = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR, saga.replay, idempotency_key, "disable", {}
            )
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=409, detail="The prior Bridge TLS operation did not complete") from error
        if replay is not None:
            return {
                "operation_id": replay.operation_id,
                "replayed": True,
                "enabled": False,
                "previous_generation": replay.prior_generation,
            }
        settings = request.app.state.settings
        if (
            settings.bridge_host is not None
            or settings.tls_cert_file is not None
            or settings.tls_key_file is not None
            or request.app.state.bridge_listener_ready
        ):
            raise HTTPException(
                status_code=409,
                detail="Bridge listener must be stopped before committing local disablement",
            )
        try:
            disabled = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR, saga.disable, idempotency_key
            )
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS disablement did not complete") from error
        except (OSError, ValueError) as error:
            raise HTTPException(status_code=503, detail="Bridge TLS disablement is unavailable") from error
        request.app.state.bridge_certificate_sha256 = None
        return {
            "operation_id": disabled.operation_id,
            "replayed": disabled.replayed,
            "enabled": False,
            "previous_generation": disabled.prior_generation,
        }

    @router.post("/bridge/tls/retire")
    async def retire_bridge_tls_generation(
        body: BridgeTlsRetireBody,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$"),
    ):
        """Retire only an inactive generation after the replacement is healthy."""
        await _require_owner_async(
            request, authorization, executor=_AUTH_DEVICE_OWNER_EXECUTOR
        )
        response.headers["Cache-Control"] = "no-store"
        try:
            retired = await _run_auth(
                _AUTH_DEVICE_OWNER_EXECUTOR,
                request.app.state.bridge_tls_saga.retire,
                idempotency_key,
                body.generation,
            )
        except BridgeTlsOperationConflictError as error:
            raise HTTPException(status_code=409, detail="Bridge TLS idempotency key conflicts with another request") from error
        except BridgeTlsReconciliationRequiredError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS operation requires reconciliation") from error
        except BridgeTlsOperationFailedError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS retirement did not complete") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Bridge TLS generation cannot be retired") from error
        except OSError as error:
            raise HTTPException(status_code=503, detail="Bridge TLS generation retirement is unavailable") from error
        return {
            "operation_id": retired.operation_id,
            "replayed": retired.replayed,
            "retired": True,
            "generation": body.generation,
        }

    return router
