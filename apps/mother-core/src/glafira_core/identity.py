"""Owner authentication and trusted-device enrollment for the local Core.

The module deliberately separates device enrollment from device session issuance.
A device is not trusted until the owner explicitly approves its signed claim.
"""
from __future__ import annotations

import base64
from collections import deque
import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher, Type
from argon2.exceptions import HashingError, InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .audit import AuditJournal
from .database import Database

_PASSWORDS = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16,
    type=Type.ID,
)
_SESSION_LIFETIME = timedelta(hours=12)
_ABSOLUTE_SESSION_LIFETIME = timedelta(days=7)
_PAIRING_LIFETIME = timedelta(minutes=5)
_MAX_ACTIVE_PAIRING_CHALLENGES = 5
_DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,80}$")
_AUTH_VERIFY_SLOTS = threading.BoundedSemaphore(2)
_AUTH_VERIFY_SLOT_WAIT_SECONDS = 30.0
_MAX_ACTIVE_SESSIONS = 10
_LOGGER = logging.getLogger("glafira.auth")
# This key is process-local and never persisted beside the recovery markers.
# Retransmission deduplication is needed only while a native submission is in
# flight; a fresh submission after restart receives a new attempt ID.
_RECOVERY_ATTEMPT_FINGERPRINT_KEY = secrets.token_bytes(32)
# The recovery delay is process-local elapsed time. A new process epoch forces
# every pending attempt to begin a fresh full interval on its first use.
_RECOVERY_CLOCK_EPOCH = secrets.token_hex(16)
_OWNER_RECOVERY_KEY_META = "owner_recovery_key_verifier"
_OWNER_RECOVERY_PENDING_META = "owner_recovery_pending"
_OWNER_RECOVERY_CHALLENGE_META = "owner_recovery_challenge"
_OWNER_RECOVERY_RECEIPT_META = "owner_recovery_last_receipt"
_OWNER_RECOVERY_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_OWNER_RECOVERY_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{40,128}$")
_OWNER_RECOVERY_CHALLENGE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{24,64}$")
_OWNER_RECOVERY_DELAY_NS = 24 * 60 * 60 * 1_000_000_000
_OWNER_RECOVERY_CHALLENGE_TTL_NS = 60 * 1_000_000_000
_COOLDOWN_VERIFY_INTERVAL_SECONDS = 1.0
_MAX_COOLDOWN_ADMISSION_QUEUE = 8
_COOLDOWN_ADMISSION_CONDITION = threading.Condition()
_COOLDOWN_VERIFY_START_LOCK = threading.Lock()
_COOLDOWN_ADMISSION_QUEUE: deque[int] = deque()
_COOLDOWN_NEXT_TICKET = 0
_LAST_COOLDOWN_VERIFY_COMPLETED_AT: float | None = None
_COOLDOWN_TRANSITION_PENDING = False
_COOLDOWN_TRANSITION_COMMITTED = False
_UNPACED_VERIFY_COUNT = 0
_SESSION_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{40,128}$")
_OWNER_SCOPE_ID_RE = re.compile(r"^owner_[A-Za-z0-9_-]{32}$")
_DEVICE_SESSION_LIFETIME = timedelta(minutes=15)
_DEVICE_AUTH_CHALLENGE_LIFETIME = timedelta(seconds=60)
_DEVICE_GRANT_STEP_UP_LIFETIME = timedelta(seconds=60)
_DEVICE_GRANT_STEP_UP_ACTIONS = frozenset(("device.operations_write", "device.shared_read"))
_MAX_ACTIVE_DEVICE_CHALLENGES_PER_DEVICE = 3
_MAX_ACTIVE_DEVICE_SESSIONS_PER_DEVICE = 5
# Pairing grants only read-only self-session access. The owner separately grants
# shared project/task reads and writes through audited per-device capability records.
_DEVICE_SESSION_DEFAULT_SCOPES = ("device:session:self",)
_DEVICE_SESSION_ALLOWED_SCOPES = frozenset((
    *_DEVICE_SESSION_DEFAULT_SCOPES,
    "device:operations:write",
    "device:projects:read",
))
_DEVICE_CHALLENGE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{24,64}$")


def _owner_cooldown_active(database: Database) -> bool:
    with database.connection() as connection:
        row = connection.execute(
            "SELECT locked_until FROM owner_credentials WHERE singleton_id=1"
        ).fetchone()
    return bool(row and row["locked_until"] and row["locked_until"] > _stamp())


def _acquire_cooldown_admission(
    deadline: float, *, reserve_recovery_slot: bool = False
) -> int:
    """Join FIFO cooldown admission while reserving one place for recovery."""
    global _COOLDOWN_NEXT_TICKET
    with _COOLDOWN_ADMISSION_CONDITION:
        remaining = deadline - time.monotonic()
        queue_limit = (
            _MAX_COOLDOWN_ADMISSION_QUEUE
            if reserve_recovery_slot
            else _MAX_COOLDOWN_ADMISSION_QUEUE - 1
        )
        minimum_queue_delay = (
            len(_COOLDOWN_ADMISSION_QUEUE) * _COOLDOWN_VERIFY_INTERVAL_SECONDS
        )
        if (
            remaining <= 0
            or len(_COOLDOWN_ADMISSION_QUEUE) >= queue_limit
            or minimum_queue_delay >= remaining
        ):
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")

        ticket = _COOLDOWN_NEXT_TICKET
        _COOLDOWN_NEXT_TICKET += 1
        _COOLDOWN_ADMISSION_QUEUE.append(ticket)
        while not _COOLDOWN_ADMISSION_QUEUE or _COOLDOWN_ADMISSION_QUEUE[0] != ticket:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _COOLDOWN_ADMISSION_QUEUE.remove(ticket)
                _COOLDOWN_ADMISSION_CONDITION.notify_all()
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            _COOLDOWN_ADMISSION_CONDITION.wait(remaining)
        return ticket


def _release_cooldown_admission(ticket: int) -> None:
    with _COOLDOWN_ADMISSION_CONDITION:
        try:
            _COOLDOWN_ADMISSION_QUEUE.remove(ticket)
        except ValueError:
            return
        _COOLDOWN_ADMISSION_CONDITION.notify_all()


def _acquire_unpaced_verification(database: Database, deadline: float) -> bool:
    """Register pre-cooldown work so paced checks wait for it to finish."""
    global _UNPACED_VERIFY_COUNT
    with _COOLDOWN_ADMISSION_CONDITION:
        while _COOLDOWN_TRANSITION_PENDING:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            _COOLDOWN_ADMISSION_CONDITION.wait(remaining)
        if time.monotonic() >= deadline:
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        cooldown_active = _owner_cooldown_active(database)
        if time.monotonic() >= deadline:
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        if cooldown_active:
            return False
        _UNPACED_VERIFY_COUNT += 1
        return True


def _release_unpaced_verification() -> None:
    global _UNPACED_VERIFY_COUNT, _COOLDOWN_TRANSITION_PENDING
    with _COOLDOWN_ADMISSION_CONDITION:
        _UNPACED_VERIFY_COUNT = max(0, _UNPACED_VERIFY_COUNT - 1)
        if (
            _UNPACED_VERIFY_COUNT == 0
            and _COOLDOWN_TRANSITION_PENDING
            and _COOLDOWN_TRANSITION_COMMITTED
        ):
            _COOLDOWN_TRANSITION_PENDING = False
        _COOLDOWN_ADMISSION_CONDITION.notify_all()


def _begin_cooldown_transition() -> None:
    """Gate new unpaced starts while the cooldown write becomes visible."""
    global _COOLDOWN_TRANSITION_PENDING, _COOLDOWN_TRANSITION_COMMITTED
    with _COOLDOWN_ADMISSION_CONDITION:
        while _COOLDOWN_TRANSITION_PENDING:
            _COOLDOWN_ADMISSION_CONDITION.wait()
        _COOLDOWN_TRANSITION_PENDING = True
        _COOLDOWN_TRANSITION_COMMITTED = False


def _end_cooldown_transition() -> None:
    """Keep the gate closed until every pre-commit verifier has finished."""
    global _COOLDOWN_TRANSITION_PENDING, _COOLDOWN_TRANSITION_COMMITTED
    with _COOLDOWN_ADMISSION_CONDITION:
        _COOLDOWN_TRANSITION_COMMITTED = True
        if _UNPACED_VERIFY_COUNT == 0:
            _COOLDOWN_TRANSITION_PENDING = False
        _COOLDOWN_ADMISSION_CONDITION.notify_all()


def _acquire_verification_slot(
    database: Database, *, reserve_recovery_slot: bool = False
) -> tuple[int | None, float]:
    """Acquire bounded Argon2 capacity and return its absolute deadline."""
    deadline = time.monotonic() + _AUTH_VERIFY_SLOT_WAIT_SECONDS
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")

        if _owner_cooldown_active(database):
            if time.monotonic() >= deadline:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            ticket = _acquire_cooldown_admission(
                deadline, reserve_recovery_slot=reserve_recovery_slot
            )
            slot_acquired = False
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not _AUTH_VERIFY_SLOTS.acquire(timeout=remaining):
                    raise IdentityBusyError("Authentication capacity is temporarily exhausted")
                slot_acquired = True
                if time.monotonic() >= deadline:
                    raise IdentityBusyError("Authentication capacity is temporarily exhausted")
                cooldown_active = _owner_cooldown_active(database)
                if time.monotonic() >= deadline:
                    raise IdentityBusyError("Authentication capacity is temporarily exhausted")
                if cooldown_active:
                    return ticket, deadline
                _release_cooldown_admission(ticket)
                return None, deadline
            except BaseException:
                if slot_acquired:
                    _AUTH_VERIFY_SLOTS.release()
                _release_cooldown_admission(ticket)
                raise

        # The initial cooldown lookup may have consumed part of the wait budget.
        # Recompute before blocking on the Argon2 semaphore.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        if not _AUTH_VERIFY_SLOTS.acquire(timeout=remaining):
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        try:
            if time.monotonic() >= deadline:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            cooldown_active = _owner_cooldown_active(database)
            if time.monotonic() >= deadline:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        except BaseException:
            _AUTH_VERIFY_SLOTS.release()
            raise
        if cooldown_active:
            _AUTH_VERIFY_SLOTS.release()
            continue
        return None, deadline

def _is_argon2_resource_error(error: Exception) -> bool:
    """Recognize the resource failures exposed by pinned argon2-cffi 25.1.0."""
    return str(error).strip().casefold() in {
        "memory allocation error",
        "threading failure",
    }


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime | None = None) -> str:
    return (value or _now()).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _decode_recovery_failure_marker(value: object) -> dict[str, object]:
    try:
        decoded = json.loads(str(value))
    except (TypeError, ValueError, RecursionError):
        return {}
    return decoded if isinstance(decoded, dict) else {}


def _parse_utc_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    try:
        return parsed.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        return None


def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _session_expiry_datetime(
    expires_at: Any, absolute_expires_at: Any
) -> datetime | None:
    """Return the earlier TTL/absolute deadline; malformed persisted values fail closed."""
    ttl_deadline = _parse_utc_timestamp(expires_at)
    absolute_deadline = _parse_utc_timestamp(absolute_expires_at)
    if ttl_deadline is None or absolute_deadline is None:
        return None
    return min(ttl_deadline, absolute_deadline)


def _new_device_session_id() -> str:
    """Generate a journal-safe, non-secret device session identifier."""
    return "s_" + secrets.token_urlsafe(18)


class IdentityError(Exception):
    """Expected identity-domain failure."""


class DuplicateDeviceKeyError(IdentityError):
    """A validly signed claim conflicts with an already enrolled public key."""


class IdentityBusyError(IdentityError):
    """The bounded local authentication capacity is temporarily exhausted."""


class IdentitySessionLimitError(IdentityError):
    """The owner already has the maximum number of active sessions."""

class IdentityRecoveryExpiredError(IdentityError):
    """A completed recovery ID has expired and must never be replayed."""


class IdentityRecoveryReceiptUnavailableError(IdentityError):
    """A stored recovery receipt exists but cannot be safely interpreted."""


class IdentityOwnerRecoveryConflictError(IdentityError):
    """A different recovery ID attempted to replace the active pending attempt."""


class IdentityOwnerRecoveryTooEarlyError(IdentityError):
    """The owner recovery delay has not elapsed."""

    def __init__(self, remaining_seconds: int) -> None:
        self.remaining_seconds = max(1, int(remaining_seconds))
        super().__init__("Owner recovery delay has not elapsed")


class IdentityOwnerRecoveryProofRequiredError(IdentityError):
    """A currently trusted device must prove possession to complete recovery."""


class IdentityOwnerRecoveryProofInvalidError(IdentityError):
    """The trusted-device recovery proof is missing, invalid, expired or replayed."""


class RecoveryCount(int):
    """Integer-compatible recovery result with precise cache invalidation metadata."""

    def __new__(
        cls, value: int, newly_committed: bool, revoked_token_fingerprints: tuple[str, ...] = ()
    ):
        result = int.__new__(cls, value)
        result.newly_committed = newly_committed
        result.revoked_token_fingerprints = revoked_token_fingerprints
        return result


class IdentityLoginSupersededError(IdentityError):
    """A newer valid Desktop login attempt superseded this request."""


class IdentityPairingLimitError(IdentityError):
    """The owner already has the maximum number of active pairing challenges."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, int(retry_after_seconds))
        super().__init__("Too many active pairing challenges")


class IdentityDeviceSessionInvalidError(IdentityError):
    """A device session or proof challenge is invalid, expired or revoked."""


class IdentityDeviceSessionLimitError(IdentityError):
    """A trusted device has reached its bounded session/challenge capacity."""

    def __init__(self, retry_after_seconds: int = 1) -> None:
        self.retry_after_seconds = max(1, int(retry_after_seconds))
        super().__init__("Device session capacity is temporarily exhausted")



class IdentityDeviceKeyRotationError(IdentityError):
    """A planned Device key rotation is invalid, expired, replayed or misbound."""


class IdentitySessionInvalidError(IdentityError):
    """The owner session is no longer valid at the operation's commit boundary."""


class IdentityActionProofInvalidError(IdentityError):
    """A one-use owner step-up proof is missing, expired, replayed or misbound."""


class IdentityStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _validate_password(password: str) -> None:
        if not isinstance(password, str) or len(password) < 12 or len(password) > 1024:
            raise ValueError("Password must contain between 12 and 1024 characters")
        try:
            password.encode("utf-8", errors="strict")
        except UnicodeEncodeError as error:
            raise ValueError("Password must contain valid Unicode") from error
        if not password.strip():
            raise ValueError("Password must not be blank")

    def owner_exists(self) -> bool:
        with self.database.connection() as connection:
            return connection.execute(
                "SELECT 1 FROM owner_credentials WHERE singleton_id=1"
            ).fetchone() is not None

    def get_or_create_desktop_client_id(self) -> str:
        """Return a stable, non-secret identity for this local Desktop/Core pair."""
        with self.database.connection() as connection:
            # Existing identity reads must not acquire SQLite's writer lock.
            existing = connection.execute(
                "SELECT value FROM core_metadata WHERE key='desktop_client_id'"
            ).fetchone()
            if existing is not None:
                return str(existing["value"])

            # Recheck after acquiring the lock to serialize concurrent first calls.
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT value FROM core_metadata WHERE key='desktop_client_id'"
            ).fetchone()
            if existing is not None:
                return str(existing["value"])
            client_id = secrets.token_urlsafe(24)
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES ('desktop_client_id', ?)",
                (client_id,),
            )
            return client_id

    @staticmethod
    def _compact_expired_recovery_receipts(connection, now_stamp: str) -> None:
        """Compact a bounded page of old receipts during a new recovery write."""
        cursor_key = "owner_session_recovery_compaction_cursor"
        cursor_row = connection.execute(
            "SELECT value FROM core_metadata WHERE key=?", (cursor_key,)
        ).fetchone()
        cursor = str(cursor_row["value"]) if cursor_row is not None else ""
        rows = connection.execute(
            """SELECT key, value FROM core_metadata
               WHERE key GLOB 'owner_session_recovery:*' AND key > ?
               ORDER BY key LIMIT 32""",
            (cursor,),
        ).fetchall()
        if not rows:
            connection.execute(
                "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, '')",
                (cursor_key,),
            )
            return
        tombstone = '{"status":"expired"}'
        parsed_now = _parse_utc_timestamp(now_stamp)
        if parsed_now is None:
            return
        for row in rows:
            try:
                receipt = json.loads(str(row["value"]))
            except (TypeError, ValueError, RecursionError):
                continue
            if not isinstance(receipt, dict) or receipt.get("status") == "expired":
                continue
            expires_at = _parse_utc_timestamp(receipt.get("expires_at"))
            completed_at = _parse_utc_timestamp(receipt.get("completed_at"))
            count = receipt.get("revoked_sessions")
            # Never convert malformed data into an authoritative expiry
            # tombstone. Only a complete, valid receipt can expire.
            if (
                expires_at is not None
                and completed_at is not None
                and isinstance(count, int)
                and not isinstance(count, bool)
                and count >= 0
                and expires_at > completed_at
                and expires_at <= parsed_now
            ):
                connection.execute(
                    "UPDATE core_metadata SET value=? WHERE key=?",
                    (tombstone, row["key"]),
                )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            (cursor_key, str(rows[-1]["key"])),
        )

    def compact_expired_recovery_receipts(self) -> None:
        """Compact one bounded page of expired recovery receipts."""
        now_stamp = _stamp()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._compact_expired_recovery_receipts(connection, now_stamp)

    @staticmethod
    def _purge_expired_desktop_login_metadata(connection, now_stamp: str) -> None:
        rows = connection.execute(
            """SELECT key, value FROM core_metadata
               WHERE key LIKE 'desktop_login_pending:%'
                  OR key LIKE 'desktop_login_committed:%'"""
        ).fetchall()
        for row in rows:
            try:
                metadata = json.loads(str(row["value"]))
            except (TypeError, ValueError):
                metadata = {}
            expires_at = metadata.get("expires_at")
            if not isinstance(expires_at, str) or expires_at <= now_stamp:
                connection.execute(
                    "DELETE FROM core_metadata WHERE key=?",
                    (row["key"],),
                )

    def _reserve_desktop_login_generation(self, client_id: str) -> int:
        key = f"desktop_login_generation:{client_id}"
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._purge_expired_desktop_login_metadata(connection, _stamp(_now()))
            row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (key,),
            ).fetchone()
            generation = int(row["value"]) + 1 if row is not None else 1
            connection.execute(
                """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (key, str(generation)),
            )
            return generation

    def reserve_desktop_login_generation(self, client_id: str) -> int | None:
        if not isinstance(client_id, str) or not 32 <= len(client_id) <= 64:
            return None
        if not all(
            character.isascii()
            and (character.isalnum() or character in "-_")
            for character in client_id
        ):
            return None
        expected_client_id = self.get_or_create_desktop_client_id()
        if not secrets.compare_digest(client_id, expected_client_id):
            return None
        return self._reserve_desktop_login_generation(client_id)

    def setup_owner(self, password: str) -> str:
        """Initialize owner credentials and return a one-time recovery key."""
        self._validate_password(password)
        if self.owner_exists():
            raise IdentityError("Owner credentials are already initialized")
        if not _AUTH_VERIFY_SLOTS.acquire(blocking=False):
            raise IdentityBusyError("Owner setup is temporarily unavailable")
        recovery_key = secrets.token_urlsafe(32)
        try:
            if self.owner_exists():
                raise IdentityError("Owner credentials are already initialized")
            try:
                password_hash = _PASSWORDS.hash(password)
                recovery_key_hash = _PASSWORDS.hash(recovery_key)
            except HashingError as error:
                if _is_argon2_resource_error(error):
                    raise IdentityBusyError(
                        "Owner setup is temporarily unavailable"
                    ) from error
                raise
            now = _stamp()
            with self.database.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                if connection.execute(
                    "SELECT 1 FROM owner_credentials WHERE singleton_id=1"
                ).fetchone() is not None:
                    raise IdentityError("Owner credentials are already initialized")
                connection.execute(
                    """INSERT INTO owner_credentials
                       (singleton_id, password_hash, created_at, updated_at)
                       VALUES (1, ?, ?, ?)""",
                    (password_hash, now, now),
                )
                connection.execute(
                    """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (_OWNER_RECOVERY_KEY_META, recovery_key_hash),
                )
                from .audit import AuditJournal

                AuditJournal.append(
                    connection, event_id="owner:bootstrap:1", event_class="AUTHORITY",
                    event_type="owner.initialized",
                    metadata={"actor_type": "OWNER", "action": "owner.setup",
                              "outcome": "initialized"},
                    occurred_at=now,
                )
            return recovery_key
        finally:
            _AUTH_VERIFY_SLOTS.release()

    def _verified_owner_recovery_verifier(self, recovery_key: str) -> str | None:
        if (
            not isinstance(recovery_key, str)
            or not _OWNER_RECOVERY_KEY_RE.fullmatch(recovery_key)
        ):
            return None
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_KEY_META,),
            ).fetchone()
        if row is None:
            return None
        encoded = str(row["value"])
        cooldown_ticket, verification_deadline = _acquire_verification_slot(
            self.database, reserve_recovery_slot=True
        )
        try:
            valid = self._verify_password(
                encoded,
                recovery_key,
                cooldown_ticket,
                verification_deadline,
                self.database,
                reserve_recovery_slot=True,
            )
        finally:
            _AUTH_VERIFY_SLOTS.release()
            if cooldown_ticket is not None:
                _release_cooldown_admission(cooldown_ticket)
        return encoded if valid else None

    @staticmethod
    def _owner_recovery_id_hash(recovery_id: str) -> str:
        return hashlib.sha256(recovery_id.encode("ascii")).hexdigest()

    @staticmethod
    def _owner_recovery_remaining_seconds(pending: dict[str, Any], now_ns: int) -> int | None:
        started = pending.get("started_monotonic_ns")
        if type(started) is not int or started < 0 or started > now_ns:
            return None
        remaining_ns = _OWNER_RECOVERY_DELAY_NS - (now_ns - started)
        return max(0, (remaining_ns + 999_999_999) // 1_000_000_000)

    @staticmethod
    def _owner_recovery_proof_message(
        recovery_id: str, device_id: str, challenge_id: str, nonce: str
    ) -> str:
        return "\\n".join((
            "GLAFIRA-OWNER-RECOVERY-V1",
            recovery_id,
            device_id,
            challenge_id,
            nonce,
        ))

    def rotate_owner_recovery_key(
        self, owner_session_token: str, password: str
    ) -> str | None:
        """Replace the owner-held recovery key after fresh owner authentication."""
        self._validate_password(password)
        if (
            not isinstance(owner_session_token, str)
            or not _SESSION_TOKEN_RE.fullmatch(owner_session_token)
        ):
            raise IdentitySessionInvalidError("Owner session is invalid or expired")
        with self.database.connection() as connection:
            credentials = connection.execute(
                "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        if credentials is None:
            return None
        encoded_password = str(credentials["password_hash"])
        cooldown_ticket, verification_deadline = _acquire_verification_slot(self.database)
        try:
            valid = self._verify_password(
                encoded_password, password, cooldown_ticket,
                verification_deadline, self.database,
            )
        finally:
            _AUTH_VERIFY_SLOTS.release()
            if cooldown_ticket is not None:
                _release_cooldown_admission(cooldown_ticket)
        if not valid:
            return None
        recovery_key = secrets.token_urlsafe(32)
        if not _AUTH_VERIFY_SLOTS.acquire(blocking=False):
            raise IdentityBusyError("Recovery-key rotation is temporarily unavailable")
        try:
            try:
                recovery_key_hash = _PASSWORDS.hash(recovery_key)
            except HashingError as error:
                if _is_argon2_resource_error(error):
                    raise IdentityBusyError(
                        "Recovery-key rotation is temporarily unavailable"
                    ) from error
                raise
        finally:
            _AUTH_VERIFY_SLOTS.release()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            current = connection.execute(
                "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
            if current is None or current["password_hash"] != encoded_password:
                return None
            self._require_active_owner_session(
                connection, owner_session_token, now_stamp
            )
            connection.execute(
                """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (_OWNER_RECOVERY_KEY_META, recovery_key_hash),
            )
            connection.execute(
                "DELETE FROM core_metadata WHERE key IN (?, ?)",
                (_OWNER_RECOVERY_PENDING_META, _OWNER_RECOVERY_CHALLENGE_META),
            )
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=0, locked_until=NULL, updated_at=? WHERE singleton_id=1",
                (now_stamp,),
            )
        return recovery_key

    def start_owner_recovery(
        self, recovery_key: str, recovery_id: str
    ) -> dict[str, Any] | None:
        """Start or safely resume one recovery attempt using the owner-held key."""
        if (
            not isinstance(recovery_id, str)
            or not _OWNER_RECOVERY_ID_RE.fullmatch(recovery_id)
        ):
            return None
        verified_verifier = self._verified_owner_recovery_verifier(recovery_key)
        if verified_verifier is None:
            return None
        recovery_id_hash = self._owner_recovery_id_hash(recovery_id)
        now_ns = time.monotonic_ns()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_key = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_KEY_META,),
            ).fetchone()
            if (
                current_key is None
                or not secrets.compare_digest(str(current_key["value"]), verified_verifier)
            ):
                return None
            pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_PENDING_META,),
            ).fetchone()
            new_start = pending_row is None
            reset = False
            if pending_row is None:
                pending = {
                    "recovery_id_hash": recovery_id_hash,
                    "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                    "started_monotonic_ns": now_ns,
                }
                reset = True
            else:
                try:
                    pending = json.loads(str(pending_row["value"]))
                except (TypeError, ValueError, RecursionError) as error:
                    raise IdentityRecoveryReceiptUnavailableError(
                        "Stored owner recovery state is unreadable"
                    ) from error
                if (
                    not isinstance(pending, dict)
                    or not isinstance(pending.get("recovery_id_hash"), str)
                ):
                    raise IdentityRecoveryReceiptUnavailableError(
                        "Stored owner recovery state is malformed"
                    )
                if pending.get("recovery_id_hash") != recovery_id_hash:
                    raise IdentityOwnerRecoveryConflictError(
                        "A different owner recovery attempt is already pending"
                    )
                if pending.get("clock_epoch") != _RECOVERY_CLOCK_EPOCH:
                    # A process restart resets elapsed time, but never changes
                    # the identity of the already accepted recovery attempt.
                    pending = {
                        "recovery_id_hash": recovery_id_hash,
                        "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                        "started_monotonic_ns": now_ns,
                    }
                    reset = True
                else:
                    remaining = self._owner_recovery_remaining_seconds(pending, now_ns)
                    if remaining is None:
                        raise IdentityRecoveryReceiptUnavailableError(
                            "Stored owner recovery clock state is invalid"
                        )
            if reset:
                connection.execute(
                    """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (
                        _OWNER_RECOVERY_PENDING_META,
                        json.dumps(pending, separators=(",", ":"), sort_keys=True),
                    ),
                )
                connection.execute(
                    "DELETE FROM core_metadata WHERE key=?",
                    (_OWNER_RECOVERY_CHALLENGE_META,),
                )
            if new_start:
                from .audit import AuditJournal
                from .notifications import NotificationOutbox

                event_time = _now()
                event_stamp = _stamp(event_time)
                source_event_id = f"owner-recovery-start:{recovery_id_hash}"
                AuditJournal.append(
                    connection, event_id=source_event_id, event_class="AUTHORITY",
                    event_type="owner.recovery.started",
                    metadata={
                        "actor_type": "OWNER_RECOVERY",
                        "action": "owner.recovery.start",
                        "outcome": "pending",
                        "correlation_ref": recovery_id_hash,
                    },
                    occurred_at=event_stamp,
                )
                NotificationOutbox.snapshot(
                    connection, source_event_id=source_event_id,
                    safe_message="A security event needs review",
                    opaque_reference=recovery_id_hash,
                    created_at=event_time,
                )
            remaining_seconds = self._owner_recovery_remaining_seconds(pending, now_ns)
            if remaining_seconds is None:
                raise IdentityRecoveryReceiptUnavailableError(
                    "Stored owner recovery clock state is invalid"
                )
            trusted_count = int(connection.execute(
                "SELECT COUNT(*) FROM trusted_devices WHERE status='trusted'"
            ).fetchone()[0])
        return {
            "recovery_id": recovery_id,
            "status": "ready" if remaining_seconds == 0 else "waiting",
            "remaining_seconds": remaining_seconds,
            "trusted_device_proof_required": trusted_count > 0,
        }

    def create_owner_recovery_challenge(
        self, recovery_key: str, recovery_id: str, device_id: str
    ) -> dict[str, Any] | None:
        """Create a short-lived Ed25519 challenge after the 24-hour delay."""
        if (
            not isinstance(recovery_id, str)
            or not _OWNER_RECOVERY_ID_RE.fullmatch(recovery_id)
            or not isinstance(device_id, str)
            or not _DEVICE_ID_RE.fullmatch(device_id)
        ):
            return None
        verified_verifier = self._verified_owner_recovery_verifier(recovery_key)
        if verified_verifier is None:
            return None
        now_ns = time.monotonic_ns()
        recovery_id_hash = self._owner_recovery_id_hash(recovery_id)
        challenge_id = secrets.token_urlsafe(24)
        nonce = secrets.token_urlsafe(32)
        reset_remaining: int | None = None
        result: dict[str, Any] | None = None
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_key = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_KEY_META,),
            ).fetchone()
            pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_PENDING_META,),
            ).fetchone()
            if (
                current_key is None
                or not secrets.compare_digest(str(current_key["value"]), verified_verifier)
                or pending_row is None
            ):
                return None
            try:
                pending = json.loads(str(pending_row["value"]))
            except (TypeError, ValueError, RecursionError) as error:
                raise IdentityRecoveryReceiptUnavailableError(
                    "Stored owner recovery state is unreadable"
                ) from error
            if (
                not isinstance(pending, dict)
                or pending.get("recovery_id_hash") != recovery_id_hash
            ):
                return None
            remaining = self._owner_recovery_remaining_seconds(pending, now_ns)
            if pending.get("clock_epoch") != _RECOVERY_CLOCK_EPOCH or remaining is None:
                pending = {
                    "recovery_id_hash": recovery_id_hash,
                    "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                    "started_monotonic_ns": now_ns,
                }
                connection.execute(
                    """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (
                        _OWNER_RECOVERY_PENDING_META,
                        json.dumps(pending, separators=(",", ":"), sort_keys=True),
                    ),
                )
                connection.execute(
                    "DELETE FROM core_metadata WHERE key=?",
                    (_OWNER_RECOVERY_CHALLENGE_META,),
                )
                reset_remaining = 24 * 60 * 60
            elif remaining > 0:
                reset_remaining = remaining
            else:
                device = connection.execute(
                    "SELECT public_key, status FROM trusted_devices WHERE device_id=?",
                    (device_id,),
                ).fetchone()
                if device is None or device["status"] != "trusted":
                    raise IdentityOwnerRecoveryProofInvalidError(
                        "Recovery device is not currently trusted"
                    )
                challenge = {
                    "challenge_id_hash": hashlib.sha256(
                        challenge_id.encode("ascii")
                    ).hexdigest(),
                    "recovery_id_hash": recovery_id_hash,
                    "device_id": device_id,
                    "nonce": nonce,
                    "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                    "expires_monotonic_ns": now_ns + _OWNER_RECOVERY_CHALLENGE_TTL_NS,
                }
                connection.execute(
                    """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (
                        _OWNER_RECOVERY_CHALLENGE_META,
                        json.dumps(challenge, separators=(",", ":"), sort_keys=True),
                    ),
                )
                result = {
                    "challenge_id": challenge_id,
                    "device_id": device_id,
                    "signing_message": self._owner_recovery_proof_message(
                        recovery_id, device_id, challenge_id, nonce
                    ),
                    "expires_in_seconds": 60,
                }
        if reset_remaining is not None:
            raise IdentityOwnerRecoveryTooEarlyError(reset_remaining)
        return result

    def complete_owner_recovery(
        self,
        recovery_key: str,
        recovery_id: str,
        new_password: str,
        device_id: str | None = None,
        challenge_id: str | None = None,
        signature: str | None = None,
    ) -> dict[str, Any] | None:
        """Atomically replace owner credentials and revoke every prior session."""
        if (
            not isinstance(recovery_id, str)
            or not _OWNER_RECOVERY_ID_RE.fullmatch(recovery_id)
        ):
            return None
        self._validate_password(new_password)
        verified_verifier = self._verified_owner_recovery_verifier(recovery_key)
        if verified_verifier is None:
            return None
        recovery_id_hash = self._owner_recovery_id_hash(recovery_id)
        now_ns = time.monotonic_ns()
        with self.database.connection() as connection:
            pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_PENDING_META,),
            ).fetchone()
            receipt_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_RECEIPT_META,),
            ).fetchone()
        if pending_row is None:
            if receipt_row is None:
                return None
            try:
                receipt = json.loads(str(receipt_row["value"]))
            except (TypeError, ValueError, RecursionError) as error:
                raise IdentityRecoveryReceiptUnavailableError(
                    "Stored owner recovery receipt is unreadable"
                ) from error
            if (
                isinstance(receipt, dict)
                and receipt.get("recovery_id_hash") == recovery_id_hash
                and receipt.get("status") == "committed"
            ):
                return dict(receipt)
            return None
        try:
            pending_snapshot = json.loads(str(pending_row["value"]))
        except (TypeError, ValueError, RecursionError) as error:
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored owner recovery state is unreadable"
            ) from error
        if (
            not isinstance(pending_snapshot, dict)
            or pending_snapshot.get("recovery_id_hash") != recovery_id_hash
        ):
            return None
        remaining = self._owner_recovery_remaining_seconds(pending_snapshot, now_ns)
        if (
            pending_snapshot.get("clock_epoch") != _RECOVERY_CLOCK_EPOCH
            or remaining is None
        ):
            with self.database.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_row = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (_OWNER_RECOVERY_PENDING_META,),
                ).fetchone()
                if current_row is not None:
                    try:
                        current_pending = json.loads(str(current_row["value"]))
                    except (TypeError, ValueError, RecursionError):
                        current_pending = {}
                    if (
                        isinstance(current_pending, dict)
                        and current_pending.get("recovery_id_hash") == recovery_id_hash
                    ):
                        reset = {
                            "recovery_id_hash": recovery_id_hash,
                            "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                            "started_monotonic_ns": now_ns,
                        }
                        connection.execute(
                            """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                            (
                                _OWNER_RECOVERY_PENDING_META,
                                json.dumps(reset, separators=(",", ":"), sort_keys=True),
                            ),
                        )
                        connection.execute(
                            "DELETE FROM core_metadata WHERE key=?",
                            (_OWNER_RECOVERY_CHALLENGE_META,),
                        )
            raise IdentityOwnerRecoveryTooEarlyError(24 * 60 * 60)
        if remaining > 0:
            raise IdentityOwnerRecoveryTooEarlyError(remaining)
        if not _AUTH_VERIFY_SLOTS.acquire(blocking=False):
            raise IdentityBusyError("Owner recovery is temporarily unavailable")
        try:
            try:
                new_password_hash = _PASSWORDS.hash(new_password)
            except HashingError as error:
                if _is_argon2_resource_error(error):
                    raise IdentityBusyError(
                        "Owner recovery is temporarily unavailable"
                    ) from error
                raise
        finally:
            _AUTH_VERIFY_SLOTS.release()

        proof_error: IdentityError | None = None
        too_early: IdentityOwnerRecoveryTooEarlyError | None = None
        result: dict[str, Any] | None = None
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_key = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_KEY_META,),
            ).fetchone()
            current_pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (_OWNER_RECOVERY_PENDING_META,),
            ).fetchone()
            if (
                current_key is None
                or not secrets.compare_digest(str(current_key["value"]), verified_verifier)
                or current_pending_row is None
            ):
                return None
            try:
                pending = json.loads(str(current_pending_row["value"]))
            except (TypeError, ValueError, RecursionError) as error:
                raise IdentityRecoveryReceiptUnavailableError(
                    "Stored owner recovery state is unreadable"
                ) from error
            if (
                not isinstance(pending, dict)
                or pending.get("recovery_id_hash") != recovery_id_hash
            ):
                return None
            commit_now_ns = time.monotonic_ns()
            remaining = self._owner_recovery_remaining_seconds(pending, commit_now_ns)
            if pending.get("clock_epoch") != _RECOVERY_CLOCK_EPOCH or remaining is None:
                reset = {
                    "recovery_id_hash": recovery_id_hash,
                    "clock_epoch": _RECOVERY_CLOCK_EPOCH,
                    "started_monotonic_ns": commit_now_ns,
                }
                connection.execute(
                    """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (
                        _OWNER_RECOVERY_PENDING_META,
                        json.dumps(reset, separators=(",", ":"), sort_keys=True),
                    ),
                )
                connection.execute(
                    "DELETE FROM core_metadata WHERE key=?",
                    (_OWNER_RECOVERY_CHALLENGE_META,),
                )
                too_early = IdentityOwnerRecoveryTooEarlyError(24 * 60 * 60)
            elif remaining > 0:
                too_early = IdentityOwnerRecoveryTooEarlyError(remaining)
            else:
                trusted_devices = connection.execute(
                    "SELECT device_id FROM trusted_devices WHERE status='trusted' ORDER BY device_id"
                ).fetchall()
                if trusted_devices:
                    if (
                        not isinstance(device_id, str)
                        or not _DEVICE_ID_RE.fullmatch(device_id)
                        or not isinstance(challenge_id, str)
                        or not _OWNER_RECOVERY_CHALLENGE_ID_RE.fullmatch(challenge_id)
                        or not isinstance(signature, str)
                    ):
                        proof_error = IdentityOwnerRecoveryProofRequiredError(
                            "A trusted-device proof is required"
                        )
                    else:
                        challenge_row = connection.execute(
                            "SELECT value FROM core_metadata WHERE key=?",
                            (_OWNER_RECOVERY_CHALLENGE_META,),
                        ).fetchone()
                        device = connection.execute(
                            "SELECT public_key, status FROM trusted_devices WHERE device_id=?",
                            (device_id,),
                        ).fetchone()
                        try:
                            challenge = (
                                json.loads(str(challenge_row["value"]))
                                if challenge_row is not None else {}
                            )
                        except (TypeError, ValueError, RecursionError):
                            challenge = {}
                        challenge_hash = hashlib.sha256(
                            challenge_id.encode("ascii")
                        ).hexdigest()
                        if (
                            not isinstance(challenge, dict)
                            or challenge.get("challenge_id_hash") != challenge_hash
                            or challenge.get("recovery_id_hash") != recovery_id_hash
                            or challenge.get("device_id") != device_id
                            or challenge.get("clock_epoch") != _RECOVERY_CLOCK_EPOCH
                            or type(challenge.get("expires_monotonic_ns")) is not int
                            or challenge["expires_monotonic_ns"] <= commit_now_ns
                            or device is None
                            or device["status"] != "trusted"
                        ):
                            proof_error = IdentityOwnerRecoveryProofInvalidError(
                                "Trusted-device proof is invalid or expired"
                            )
                        else:
                            try:
                                self._verify_device_session_signature(
                                    str(device["public_key"]),
                                    signature,
                                    self._owner_recovery_proof_message(
                                        recovery_id, device_id, challenge_id,
                                        str(challenge.get("nonce", "")),
                                    ),
                                )
                            except IdentityDeviceSessionInvalidError as error:
                                proof_error = IdentityOwnerRecoveryProofInvalidError(
                                    "Trusted-device proof is invalid"
                                )
                                proof_error.__cause__ = error
                elif any(value is not None for value in (device_id, challenge_id, signature)):
                    proof_error = IdentityOwnerRecoveryProofInvalidError(
                        "No trusted-device proof is required for this recovery"
                    )

                if proof_error is None:
                    now_stamp = _stamp(_now())
                    current_owner = connection.execute(
                        "SELECT singleton_id FROM owner_credentials WHERE singleton_id=1"
                    ).fetchone()
                    if current_owner is None:
                        return None
                    session_rows = connection.execute(
                        "SELECT token_hash FROM auth_sessions WHERE revoked_at IS NULL"
                    ).fetchall()
                    revoked_token_fingerprints = tuple(
                        str(row["token_hash"]) for row in session_rows
                    )
                    revoked_sessions = connection.execute(
                        "UPDATE auth_sessions SET revoked_at=? WHERE revoked_at IS NULL",
                        (now_stamp,),
                    ).rowcount
                    device_session_rows = connection.execute(
                        """SELECT session_id, device_id FROM device_sessions
                           WHERE revoked_at IS NULL"""
                    ).fetchall()
                    for session in device_session_rows:
                        connection.execute(
                            """INSERT INTO device_session_events(
                                   event_type, actor, device_id, session_id, occurred_at
                               ) VALUES ('revoked', 'owner', ?, ?, ?)""",
                            (session["device_id"], session["session_id"], now_stamp),
                        )
                    revoked_device_sessions = connection.execute(
                        "UPDATE device_sessions SET revoked_at=? WHERE revoked_at IS NULL",
                        (now_stamp,),
                    ).rowcount
                    connection.execute(
                        """UPDATE owner_credentials
                           SET password_hash=?, failed_attempts=0, locked_until=NULL, updated_at=?
                           WHERE singleton_id=1""",
                        (new_password_hash, now_stamp),
                    )
                    connection.execute("DELETE FROM owner_action_proofs")
                    connection.execute(
                        "DELETE FROM core_metadata WHERE key IN (?, ?)",
                        (_OWNER_RECOVERY_PENDING_META, _OWNER_RECOVERY_CHALLENGE_META),
                    )
                    result = {
                        "recovery_id_hash": recovery_id_hash,
                        "status": "committed",
                        "revoked_sessions": int(revoked_sessions),
                        "revoked_device_sessions": int(revoked_device_sessions),
                        "completed_at": now_stamp,
                        "_revoked_token_fingerprints": revoked_token_fingerprints,
                    }
                    stored_receipt = {
                        key: value for key, value in result.items()
                        if key != "_revoked_token_fingerprints"
                    }
                    connection.execute(
                        """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                           ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                        (
                            _OWNER_RECOVERY_RECEIPT_META,
                            json.dumps(stored_receipt, separators=(",", ":"), sort_keys=True),
                        ),
                    )
                    from .audit import AuditJournal
                    from .notifications import NotificationOutbox

                    source_event_id = f"owner-recovery-complete:{recovery_id_hash}"
                    event_time = datetime.fromisoformat(now_stamp.replace("Z", "+00:00"))
                    AuditJournal.append(
                        connection, event_id=source_event_id, event_class="AUTHORITY",
                        event_type="owner.recovery.completed",
                        metadata={
                            "actor_type": "OWNER_RECOVERY",
                            "action": "owner.recovery.complete",
                            "outcome": "committed",
                            "correlation_ref": recovery_id_hash,
                        },
                        occurred_at=now_stamp,
                    )
                    NotificationOutbox.snapshot(
                        connection, source_event_id=source_event_id,
                        safe_message="A security event needs review",
                        opaque_reference=recovery_id_hash,
                        created_at=event_time,
                    )
        if too_early is not None:
            raise too_early
        if proof_error is not None:
            raise proof_error
        if result is not None:
            _LOGGER.warning(
                "owner_recovery_completed",
                extra={
                    "event": "owner_recovery_completed",
                    "revoked_sessions": result["revoked_sessions"],
                    "revoked_device_sessions": result["revoked_device_sessions"],
                    "trusted_device_proof_used": device_id is not None,
                },
            )
        return result


    def authenticate(
        self,
        password: str,
        client_id: str | None = None,
        request_id: str | None = None,
        login_generation: int | None = None,
    ) -> str | None:
        # The API reserves a generation before queuing expensive verification;
        # direct callers retain the same ordering through the fallback below.
        return self._authenticate(password, client_id, request_id, login_generation)

    def _authenticate(
        self,
        password: str,
        client_id: str | None = None,
        request_id: str | None = None,
        login_generation: int | None = None,
    ) -> str | None:
        if not isinstance(password, str) or len(password) > 1024:
            return None
        if client_id is not None and (
            not isinstance(client_id, str)
            or not 32 <= len(client_id) <= 64
            or not all(
                character.isascii()
                and (character.isalnum() or character in "-_")
                for character in client_id
            )
        ):
            return None
        if client_id is not None:
            expected_client_id = self.get_or_create_desktop_client_id()
            if not secrets.compare_digest(client_id, expected_client_id):
                return None
            if not isinstance(request_id, str) or not re.fullmatch(r"[0-9a-f]{64}", request_id):
                return None
            if login_generation is None:
                login_generation = self._reserve_desktop_login_generation(client_id)
            if not isinstance(login_generation, int) or login_generation < 1:
                return None
        else:
            if request_id is not None:
                return None
            login_generation = None
        try:
            password.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            return None

        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT password_hash, failed_attempts, locked_until "
                "FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()

        if row is None:
            _LOGGER.warning(
                "owner_authentication_uninitialized",
                extra={"event": "owner_authentication_uninitialized"},
            )
            return None
        # A correct password remains usable during cooldown. To keep repeated
        # guesses from occupying both Argon2 slots, cooldown verifications are
        # globally rate-limited before the expensive hash check.
        cooldown_ticket, verification_deadline = _acquire_verification_slot(self.database)
        try:
            valid = self._verify_password(
                row["password_hash"], password, cooldown_ticket, verification_deadline,
                self.database,
            )
            token = secrets.token_urlsafe(32) if valid else None
            failure_count: int | None = None
            lock_until: str | None = None
            transition_started = False
            try:
                with self.database.connection() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    current = connection.execute(
                        "SELECT password_hash, failed_attempts, locked_until "
                        "FROM owner_credentials WHERE singleton_id=1"
                    ).fetchone()
                    if current is None or current["password_hash"] != row["password_hash"]:
                        return None
                    # Sample time only after the SQLite writer lock is acquired.
                    now = _now()
                    now_stamp = _stamp(now)
                    current_cooldown_active = bool(
                        current["locked_until"] and current["locked_until"] > now_stamp
                    )
                    if current_cooldown_active and not valid:
                        AuditJournal.append(
                            connection,
                            event_id=f"owner:authentication-failed:{secrets.token_hex(16)}",
                            event_class="SECURITY",
                            event_type="owner.authentication.failed",
                            metadata={
                                "actor_type": "OWNER_CREDENTIAL",
                                "action": "owner.login",
                                "outcome": "rejected",
                                "reason_code": "cooldown_active",
                            },
                            occurred_at=now_stamp,
                        )
                        _LOGGER.warning(
                            "owner_authentication_locked",
                            extra={
                                "event": "owner_authentication_locked",
                                "failed_attempts": int(current["failed_attempts"]),
                            },
                        )
                        return None
    
                    if valid:
                        # Login is a bounded, regular maintenance opportunity:
                        # compact one page of expired receipts without making
                        # the read-only status endpoint mutate storage.
                        self._compact_expired_recovery_receipts(connection, now_stamp)
                        if client_id is not None and login_generation is not None:
                            latest_key = f"desktop_login_latest_valid:{client_id}"
                            latest_row = connection.execute(
                                "SELECT value FROM core_metadata WHERE key=?",
                                (latest_key,),
                            ).fetchone()
                            latest_generation = int(latest_row["value"]) if latest_row else 0
                            if latest_generation > login_generation:
                                raise IdentityLoginSupersededError(
                                    "A newer Desktop login attempt superseded this request"
                                )
                            connection.execute(
                                """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                                (latest_key, str(login_generation)),
                            )
                            pending_rows = connection.execute(
                                """SELECT key, value FROM core_metadata
                                   WHERE key LIKE 'desktop_login_pending:%'"""
                            ).fetchall()
                            for pending_row in pending_rows:
                                try:
                                    previous_pending = json.loads(str(pending_row["value"]))
                                except (TypeError, ValueError):
                                    continue
                                previous_generation = previous_pending.get("generation")
                                previous_token_hash = previous_pending.get("token_hash")
                                if (
                                    previous_pending.get("client_id") == client_id
                                    and isinstance(previous_generation, int)
                                    and previous_generation < login_generation
                                ):
                                    if isinstance(previous_token_hash, str):
                                        connection.execute(
                                            """UPDATE auth_sessions SET revoked_at=?
                                               WHERE token_hash=? AND client_id=?
                                                 AND revoked_at IS NULL""",
                                            (now_stamp, previous_token_hash, client_id),
                                        )
                                    connection.execute(
                                        "DELETE FROM core_metadata WHERE key=?",
                                        (pending_row["key"],),
                                    )
                        connection.execute(
                            """UPDATE owner_credentials SET failed_attempts=0, locked_until=NULL,
                               updated_at=? WHERE singleton_id=1""",
                            (now_stamp,),
                        )
                        connection.execute(
                            """DELETE FROM auth_sessions
                               WHERE revoked_at IS NOT NULL OR expires_at <= ?
                                  OR absolute_expires_at <= ?""",
                            (now_stamp, now_stamp),
                        )
                        active_count = int(connection.execute(
                            """SELECT COUNT(*) FROM auth_sessions
                               WHERE revoked_at IS NULL AND expires_at > ?
                                 AND absolute_expires_at > ?""",
                            (now_stamp, now_stamp),
                        ).fetchone()[0])
                        if active_count >= _MAX_ACTIVE_SESSIONS:
                            raise IdentitySessionLimitError(
                                "Maximum active owner sessions reached"
                            )
                        token_hash = _token_hash(token)
                        expires_at = (
                            now + timedelta(seconds=60)
                            if client_id is not None
                            else now + _SESSION_LIFETIME
                        )
                        owner_session_id = secrets.token_urlsafe(18)
                        connection.execute(
                            """INSERT INTO auth_sessions(
                                   session_id, token_hash, created_at, expires_at,
                                   absolute_expires_at, client_id
                               ) VALUES (?, ?, ?, ?, ?, ?)""",
                            (
                                owner_session_id,
                                token_hash,
                                now_stamp,
                                _stamp(expires_at),
                                _stamp(now + _ABSOLUTE_SESSION_LIFETIME),
                                client_id,
                            ),
                        )
                        if client_id is None:
                            AuditJournal.append(
                                connection, event_id=f"owner:session-issued:{owner_session_id}",
                                event_class="SECURITY", event_type="owner.session.issued",
                                metadata={"actor_type": "OWNER", "session_ref": owner_session_id,
                                          "action": "owner.login", "outcome": "authenticated"},
                                occurred_at=now_stamp,
                            )
                        if client_id is not None and request_id is not None and login_generation is not None:
                            pending_key = f"desktop_login_pending:{request_id}"
                            pending_value = json.dumps(
                                {
                                    "client_id": client_id,
                                    "token_hash": token_hash,
                                    "generation": login_generation,
                                    "expires_at": _stamp(expires_at),
                                },
                                separators=(",", ":"),
                                sort_keys=True,
                            )
                            connection.execute(
                                """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                                (pending_key, pending_value),
                            )
                    else:
                        previous_failures = int(current["failed_attempts"])
                        if current["locked_until"] and current["locked_until"] <= now_stamp:
                            previous_failures = 0
                        failures = min(previous_failures + 1, 5)
                        lock_until = (
                            _stamp(now + timedelta(minutes=5)) if failures >= 5 else None
                        )
                        if failures >= 5 and lock_until is not None:
                            _begin_cooldown_transition()
                            transition_started = True
                        connection.execute(
                            """UPDATE owner_credentials SET failed_attempts=?, locked_until=?,
                               updated_at=? WHERE singleton_id=1""",
                            (failures, lock_until, now_stamp),
                        )
                        AuditJournal.append(
                            connection,
                            event_id=f"owner:authentication-failed:{secrets.token_hex(16)}",
                            event_class="SECURITY",
                            event_type="owner.authentication.failed",
                            metadata={
                                "actor_type": "OWNER_CREDENTIAL",
                                "action": "owner.login",
                                "outcome": "rejected",
                                "reason_code": "invalid_password",
                            },
                            occurred_at=now_stamp,
                        )
                        failure_count = failures
            finally:
                if transition_started:
                    _end_cooldown_transition()
            if failure_count is not None:
                _LOGGER.warning(
                    "owner_authentication_failed",
                    extra={
                        "event": "owner_authentication_failed",
                        "failed_attempts": failure_count,
                        "cooldown_started": lock_until is not None,
                    },
                )
            return token
        finally:
            _AUTH_VERIFY_SLOTS.release()
            if cooldown_ticket is not None:
                _release_cooldown_admission(cooldown_ticket)

    def commit_login(self, token: str, client_id: str, request_id: str) -> bool:
        if not isinstance(token, str) or not token:
            return False
        if not isinstance(client_id, str) or not secrets.compare_digest(
            client_id, self.get_or_create_desktop_client_id()
        ):
            return False
        if not isinstance(request_id, str) or not re.fullmatch(r"[0-9a-f]{64}", request_id):
            return False
        token_hash = _token_hash(token)
        pending_key = f"desktop_login_pending:{request_id}"
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            # Sample expiry time only after acquiring the writer lock. A handoff
            # that expires while waiting must not be committed with stale time.
            now = _now()
            now_stamp = _stamp(now)
            pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (pending_key,),
            ).fetchone()
            if pending_row is None:
                committed_key = f"desktop_login_committed:{request_id}"
                committed_row = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (committed_key,),
                ).fetchone()
                if committed_row is None:
                    return False
                try:
                    committed = json.loads(str(committed_row["value"]))
                except (TypeError, ValueError):
                    connection.execute("DELETE FROM core_metadata WHERE key=?", (committed_key,))
                    return False
                # A credential mismatch is not stale metadata. Preserve the
                # committed record so a later retry with the original token can
                # still confirm the successful handoff.
                if (
                    committed.get("client_id") != client_id
                    or committed.get("token_hash") != token_hash
                ):
                    return False
                if (
                    not isinstance(committed.get("generation"), int)
                    or not isinstance(committed.get("expires_at"), str)
                    or committed["expires_at"] <= now_stamp
                ):
                    connection.execute("DELETE FROM core_metadata WHERE key=?", (committed_key,))
                    return False
                existing = connection.execute(
                    """SELECT revoked_at, expires_at, absolute_expires_at
                       FROM auth_sessions WHERE token_hash=? AND client_id=?""",
                    (token_hash, client_id),
                ).fetchone()
                existing_deadline = (
                    _session_expiry_datetime(
                        existing["expires_at"], existing["absolute_expires_at"]
                    )
                    if existing is not None else None
                )
                return bool(
                    existing is not None
                    and existing["revoked_at"] is None
                    and existing_deadline is not None
                    and existing_deadline > now
                )
            try:
                pending = json.loads(str(pending_row["value"]))
            except (TypeError, ValueError):
                return False
            if (
                pending.get("client_id") != client_id
                or pending.get("token_hash") != token_hash
                or not isinstance(pending.get("generation"), int)
                or not isinstance(pending.get("expires_at"), str)
            ):
                return False
            if pending["expires_at"] <= now_stamp:
                connection.execute(
                    """UPDATE auth_sessions SET revoked_at=?
                       WHERE token_hash=? AND client_id=? AND revoked_at IS NULL""",
                    (now_stamp, token_hash, client_id),
                )
                connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
                return False
            latest_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (f"desktop_login_latest_valid:{client_id}",),
            ).fetchone()
            latest_generation = int(latest_row["value"]) if latest_row else 0
            if latest_generation != pending["generation"]:
                connection.execute(
                    """UPDATE auth_sessions SET revoked_at=?
                       WHERE token_hash=? AND client_id=? AND revoked_at IS NULL""",
                    (now_stamp, token_hash, client_id),
                )
                connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
                return False
            session = connection.execute(
                """SELECT session_id, expires_at, absolute_expires_at
                   FROM auth_sessions
                   WHERE token_hash=? AND client_id=? AND revoked_at IS NULL""",
                (token_hash, client_id),
            ).fetchone()
            session_deadline = (
                _session_expiry_datetime(
                    session["expires_at"], session["absolute_expires_at"]
                )
                if session is not None else None
            )
            if session_deadline is None or session_deadline <= now:
                connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
                return False
            connection.execute(
                """UPDATE auth_sessions SET expires_at=?
                   WHERE token_hash=? AND client_id=? AND revoked_at IS NULL""",
                (_stamp(now + _SESSION_LIFETIME), token_hash, client_id),
            )
            # Do not revoke any previously committed owner session here.
            # The session cap is enforced before staging; only an explicit
            # password-authenticated recovery operation may reclaim capacity.
            connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
            committed_value = json.dumps(
                {
                    "client_id": client_id,
                    "token_hash": token_hash,
                    "generation": pending["generation"],
                    "expires_at": _stamp(now + timedelta(seconds=60)),
                },
                separators=(",", ":"),
                sort_keys=True,
            )
            connection.execute(
                """INSERT INTO core_metadata(key, value) VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (f"desktop_login_committed:{request_id}", committed_value),
            )
            from .audit import AuditJournal

            AuditJournal.append(
                connection, event_id=f"owner:desktop-login:{session['session_id']}",
                event_class="SECURITY", event_type="owner.desktop_login.committed",
                metadata={"actor_type": "OWNER", "session_ref": str(session["session_id"]),
                          "action": "owner.desktop_login", "outcome": "authenticated"},
                occurred_at=now_stamp,
            )
            return True

    def cancel_login(self, token: str, client_id: str, request_id: str) -> str:
        if not isinstance(token, str) or not token:
            return "not_found"
        if not isinstance(client_id, str) or not secrets.compare_digest(
            client_id, self.get_or_create_desktop_client_id()
        ):
            return "not_found"
        if not isinstance(request_id, str) or not re.fullmatch(r"[0-9a-f]{64}", request_id):
            return "not_found"
        token_hash = _token_hash(token)
        pending_key = f"desktop_login_pending:{request_id}"
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            pending_row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (pending_key,),
            ).fetchone()
            if pending_row is None:
                committed_key = f"desktop_login_committed:{request_id}"
                committed_row = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (committed_key,),
                ).fetchone()
                if committed_row is None:
                    return "not_found"
                try:
                    committed = json.loads(str(committed_row["value"]))
                except (TypeError, ValueError):
                    connection.execute("DELETE FROM core_metadata WHERE key=?", (committed_key,))
                    return "not_found"
                # Do not let a mismatched cancellation request destroy a
                # committed handoff record that the legitimate client may retry.
                if (
                    committed.get("client_id") != client_id
                    or committed.get("token_hash") != token_hash
                ):
                    return "not_found"
                if (
                    not isinstance(committed.get("generation"), int)
                    or not isinstance(committed.get("expires_at"), str)
                    or committed["expires_at"] <= now_stamp
                ):
                    connection.execute("DELETE FROM core_metadata WHERE key=?", (committed_key,))
                    return "not_found"
                existing = connection.execute(
                    """SELECT revoked_at, expires_at, absolute_expires_at
                       FROM auth_sessions WHERE token_hash=? AND client_id=?""",
                    (token_hash, client_id),
                ).fetchone()
                existing_deadline = (
                    _session_expiry_datetime(
                        existing["expires_at"], existing["absolute_expires_at"]
                    )
                    if existing is not None else None
                )
                if (
                    existing is not None
                    and existing["revoked_at"] is None
                    and existing_deadline is not None
                    and existing_deadline > now
                ):
                    return "committed"
                return "not_found"
            try:
                pending = json.loads(str(pending_row["value"]))
            except (TypeError, ValueError):
                connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
                return "not_found"
            if pending.get("client_id") != client_id or pending.get("token_hash") != token_hash:
                return "not_found"
            connection.execute(
                """UPDATE auth_sessions SET revoked_at=?
                   WHERE token_hash=? AND client_id=? AND revoked_at IS NULL""",
                (now_stamp, token_hash, client_id),
            )
            connection.execute("DELETE FROM core_metadata WHERE key=?", (pending_key,))
            return "cancelled"

    def recover_sessions(self, password: str, recovery_id: str, attempt_id: str) -> int | None:
        """Idempotently revoke sessions for one password-proven recovery attempt."""
        if (
            not isinstance(recovery_id, str)
            or not re.fullmatch(r"[0-9a-f]{32}", recovery_id)
            or not isinstance(attempt_id, str)
            or not re.fullmatch(r"[0-9a-f]{32}", attempt_id)
            or not isinstance(password, str)
            or len(password) > 1024
        ):
            return None
        try:
            password.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            return None
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        attempt_key = hashlib.sha256(attempt_id.encode("ascii")).hexdigest()
        receipt_key = f"owner_session_recovery:{recovery_key}"
        failure_key = f"owner_session_recovery_failure:{recovery_key}"
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT password_hash, failed_attempts, locked_until "
                "FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        if row is None:
            return None
        # A keyed fingerprint distinguishes a retransmission of the same bad
        # password from a different guess without persisting plaintext or an
        # offline-verifiable, unkeyed password digest.
        password_fingerprint = hmac.new(
            _RECOVERY_ATTEMPT_FINGERPRINT_KEY,
            password.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        cooldown_ticket, verification_deadline = _acquire_verification_slot(
            self.database, reserve_recovery_slot=True
        )
        try:
            valid = self._verify_password(
                row["password_hash"], password, cooldown_ticket, verification_deadline,
                self.database, reserve_recovery_slot=True,
            )
            failure_count: int | None = None
            lock_until: str | None = None
            revoked_count = 0
            revoked_token_fingerprints: tuple[str, ...] = ()
            transition_started = False
            retry_tracking_exhausted = False
            try:
                with self.database.connection() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    current = connection.execute(
                        "SELECT password_hash, failed_attempts, locked_until "
                        "FROM owner_credentials WHERE singleton_id=1"
                    ).fetchone()
                    if current is None or current["password_hash"] != row["password_hash"]:
                        return None
                    now = _now()
                    now_stamp = _stamp(now)
                    # A receipt is checked under the same writer lock as revocation.
                    # Replays of an acknowledged operation never revoke later sessions.
                    recovery_expired = False
                    receipt_row = connection.execute(
                        "SELECT value FROM core_metadata WHERE key=?", (receipt_key,)
                    ).fetchone()
                    if valid and receipt_row is not None:
                        try:
                            receipt = json.loads(str(receipt_row["value"]))
                            if not isinstance(receipt, dict):
                                raise IdentityRecoveryReceiptUnavailableError(
                                    "Stored recovery receipt is malformed"
                                )
                            if receipt.get("status") == "expired":
                                recovery_expired = True
                            else:
                                expires_at = receipt.get("expires_at")
                                completed_at = receipt.get("completed_at")
                                count = receipt.get("revoked_sessions")
                                parsed_expiry = _parse_utc_timestamp(expires_at)
                                parsed_completion = _parse_utc_timestamp(completed_at)
                                if (
                                    parsed_expiry is None
                                    or parsed_completion is None
                                    or parsed_expiry <= parsed_completion
                                    or not isinstance(count, int)
                                    or isinstance(count, bool)
                                    or count < 0
                                ):
                                    raise IdentityRecoveryReceiptUnavailableError(
                                        "Stored recovery receipt is malformed"
                                    )
                                if parsed_expiry > now:
                                    return RecoveryCount(count, newly_committed=False)
                                connection.execute(
                                    "UPDATE core_metadata SET value=? WHERE key=?",
                                    ('{"status":"expired"}', receipt_key),
                                )
                                recovery_expired = True
                        except (TypeError, ValueError, RecursionError) as error:
                            raise IdentityRecoveryReceiptUnavailableError(
                                "Stored recovery receipt is unreadable"
                            ) from error
                        # Malformed receipts fail closed. Expired receipts are
                        # committed as tombstones before the HTTP layer returns 410.
                        if not recovery_expired:
                            raise IdentityRecoveryReceiptUnavailableError(
                                "Stored recovery receipt is malformed"
                            )
                    if valid and receipt_row is None:
                        # Keep this operation's live failed-attempt records until
                        # their original expiry. A delayed retransmission of a
                        # rejected password may arrive after this successful
                        # recovery commits; deleting the marker here would count
                        # that same attempt again against the reset failure counter.
                        # Expired markers are pruned by the normal bounded cleanup.
                        # A bounded page of old receipts is compacted only for a
                        # new, password-verified recovery operation.
                        self._compact_expired_recovery_receipts(connection, now_stamp)
                    if not recovery_expired:
                        cooldown_active = bool(
                            current["locked_until"] and current["locked_until"] > now_stamp
                        )
                        if not valid:
                            # Markers are short-lived and bounded. Prune expired
                            # or malformed entries before reading this operation's
                            # record. Live entries are never evicted at capacity.
                            marker_rows = connection.execute(
                                "SELECT key, value FROM core_metadata WHERE key GLOB ?",
                                ("owner_session_recovery_failure:*",),
                            ).fetchall()
                            active_markers: list[tuple[datetime, str]] = []
                            for stored_row in marker_rows:
                                try:
                                    stored_marker = _decode_recovery_failure_marker(stored_row["value"])
                                except (TypeError, ValueError):
                                    stored_marker = {}
                                stored_expiry = (
                                    _parse_utc_timestamp(stored_marker.get("expires_at"))
                                    if isinstance(stored_marker, dict)
                                    else None
                                )
                                if stored_expiry is None or stored_expiry <= now:
                                    connection.execute(
                                        "DELETE FROM core_metadata WHERE key=?",
                                        (stored_row["key"],),
                                    )
                                else:
                                    active_markers.append((stored_expiry, str(stored_row["key"])))

                            marker_row = connection.execute(
                                "SELECT value FROM core_metadata WHERE key=?", (failure_key,)
                            ).fetchone()
                            attempts: list[dict[str, str]] = []
                            if marker_row is not None:
                                try:
                                    marker = _decode_recovery_failure_marker(marker_row["value"])
                                except (TypeError, ValueError):
                                    marker = {}
                                expires_at = (
                                    _parse_utc_timestamp(marker.get("expires_at"))
                                    if isinstance(marker, dict)
                                    else None
                                )
                                stored_attempts = (
                                    marker.get("attempts", [])
                                    if isinstance(marker, dict)
                                    else []
                                )
                                if expires_at is not None and expires_at > now:
                                    if isinstance(stored_attempts, list):
                                        for item in stored_attempts:
                                            if not isinstance(item, dict):
                                                continue
                                            attempt_expiry = _parse_utc_timestamp(
                                                item.get("expires_at")
                                            ) or expires_at
                                            if (
                                                attempt_expiry > now
                                                and isinstance(item.get("attempt_id_hash"), str)
                                                and re.fullmatch(
                                                    r"[0-9a-f]{64}", item["attempt_id_hash"]
                                                )
                                                and isinstance(item.get("password_fingerprint"), str)
                                                and re.fullmatch(
                                                    r"[0-9a-f]{64}", item["password_fingerprint"]
                                                )
                                            ):
                                                attempts.append(item)
                                        # Keep every live attempt: evicting one would let a lost 401
                                        # be counted again.
                                else:
                                    connection.execute(
                                        "DELETE FROM core_metadata WHERE key=?", (failure_key,)
                                    )
                            marker_active = any(
                                item["attempt_id_hash"] == attempt_key
                                and item["password_fingerprint"] == password_fingerprint
                                for item in attempts
                            )
                            if marker_active:
                                # Only the same client attempt ID and identical
                                # password submission is treated as a retransmission.
                                # A fresh attempt ID or changed password is counted.
                                failure_count = int(current["failed_attempts"])
                                lock_until = (
                                    current["locked_until"]
                                    if current["locked_until"] and current["locked_until"] > now_stamp
                                    else None
                                )
                            else:
                                # Never evict a live retry record: a lost 401 could then
                                # be counted again after a normal login resets the counter.
                                # If tracking is saturated, enforce the cooldown before
                                # returning 503; otherwise fresh guesses could bypass
                                # password pacing while no retry marker can be stored.
                                tracking_full = len(attempts) >= 127 or (
                                    marker_row is None and len(active_markers) >= 127
                                )
                                if tracking_full:
                                    retry_tracking_exhausted = True
                                    if cooldown_active:
                                        failure_count = int(current["failed_attempts"])
                                        lock_until = current["locked_until"]
                                    else:
                                        failure_count = 5
                                        lock_until = _stamp(now + timedelta(minutes=5))
                                        _begin_cooldown_transition()
                                        transition_started = True
                                        connection.execute(
                                            """UPDATE owner_credentials SET failed_attempts=?, locked_until=?,
                                               updated_at=? WHERE singleton_id=1""",
                                            (failure_count, lock_until, now_stamp),
                                        )
                                else:
                                    if cooldown_active:
                                        # A rejected submission during cooldown does not
                                        # consume another guess, but its attempt identity
                                        # must be recorded before returning 401 so a delayed
                                        # retransmission stays idempotent after login resets
                                        # the cooldown counter.
                                        failure_count = int(current["failed_attempts"])
                                        lock_until = current["locked_until"]
                                    else:
                                        previous_failures = int(current["failed_attempts"])
                                        if current["locked_until"] and current["locked_until"] <= now_stamp:
                                            previous_failures = 0
                                        failure_count = min(previous_failures + 1, 5)
                                        lock_until = (
                                            _stamp(now + timedelta(minutes=5)) if failure_count >= 5 else None
                                        )
                                        if failure_count >= 5 and lock_until is not None:
                                            _begin_cooldown_transition()
                                            transition_started = True
                                        connection.execute(
                                            """UPDATE owner_credentials SET failed_attempts=?, locked_until=?,
                                               updated_at=? WHERE singleton_id=1""",
                                            (failure_count, lock_until, now_stamp),
                                        )
                                    attempts.append(
                                        {
                                            "attempt_id_hash": attempt_key,
                                            "password_fingerprint": password_fingerprint,
                                            "expires_at": _stamp(now + timedelta(minutes=5)),
                                        }
                                    )
                                    failure_marker = json.dumps(
                                        {
                                            "attempts": attempts,
                                            "expires_at": _stamp(now + timedelta(minutes=5)),
                                        },
                                        separators=(",", ":"),
                                        sort_keys=True,
                                    )
                                    connection.execute(
                                        "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
                                        (failure_key, failure_marker),
                                    )
                        else:
                            connection.execute(
                                """UPDATE owner_credentials SET failed_attempts=0, locked_until=NULL,
                                   updated_at=? WHERE singleton_id=1""",
                                (now_stamp,),
                            )
                            revoked_rows = connection.execute(
                                """SELECT token_hash FROM auth_sessions
                                   WHERE revoked_at IS NULL AND expires_at > ?
                                     AND absolute_expires_at > ?""",
                                (now_stamp, now_stamp),
                            ).fetchall()
                            revoked_token_fingerprints = tuple(
                                str(row["token_hash"]) for row in revoked_rows
                            )
                            cursor = connection.execute(
                                """UPDATE auth_sessions SET revoked_at=?
                                   WHERE revoked_at IS NULL AND expires_at > ?
                                     AND absolute_expires_at > ?""",
                                (now_stamp, now_stamp, now_stamp),
                            )
                            revoked_count = max(0, cursor.rowcount)
                            receipt = json.dumps(
                                {
                                    "revoked_sessions": revoked_count,
                                    "completed_at": now_stamp,
                                    "expires_at": _stamp(now + timedelta(days=90)),
                                },
                                separators=(",", ":"),
                                sort_keys=True,
                            )
                            connection.execute(
                                "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                                (receipt_key, receipt),
                            )
                            # Expired receipts remain as minimal idempotency tombstones:
                            # status lookup hides them after 90 days, but an old ID can
                            # never be reused to revoke sessions created later.
            finally:
                if transition_started:
                    _end_cooldown_transition()
            if retry_tracking_exhausted:
                raise IdentityBusyError(
                    "Recovery retry tracking capacity is temporarily exhausted"
                )
            if recovery_expired:
                raise IdentityRecoveryExpiredError(
                    "Recovery receipt expired; a new recovery ID is required"
                )
            if failure_count is not None:
                _LOGGER.warning(
                    "owner_session_recovery_rejected",
                    extra={
                        "event": "owner_session_recovery_rejected",
                        "failed_attempts": failure_count,
                        "cooldown_started": lock_until is not None,
                    },
                )
                return None
            _LOGGER.warning(
                "owner_sessions_recovered",
                extra={
                    "event": "owner_sessions_recovered",
                    "revoked_sessions": revoked_count,
                },
            )
            return RecoveryCount(
                revoked_count,
                newly_committed=True,
                revoked_token_fingerprints=revoked_token_fingerprints,
            )
        finally:
            _AUTH_VERIFY_SLOTS.release()
            if cooldown_ticket is not None:
                _release_cooldown_admission(cooldown_ticket)

    def get_recovery_receipt(self, recovery_id: str) -> dict[str, Any] | None:
        """Read a high-entropy recovery receipt without repeating its side effect."""
        if (
            not isinstance(recovery_id, str)
            or not re.fullmatch(r"[0-9a-f]{32}", recovery_id)
        ):
            return None
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        key = f"owner_session_recovery:{recovery_key}"
        now_stamp = _stamp()
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?", (key,)
            ).fetchone()
        if row is None:
            return None
        try:
            receipt = json.loads(str(row["value"]))
        except (TypeError, ValueError, RecursionError) as error:
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored recovery receipt is unreadable"
            ) from error
        if not isinstance(receipt, dict):
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored recovery receipt is malformed"
            )
        if receipt.get("status") == "expired":
            return {"recovery_id": recovery_id, "status": "expired"}
        count = receipt.get("revoked_sessions")
        completed_at = receipt.get("completed_at")
        expires_at = receipt.get("expires_at")
        parsed_expiry = _parse_utc_timestamp(expires_at)
        parsed_completion = _parse_utc_timestamp(completed_at)
        if parsed_expiry is None or parsed_completion is None:
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored recovery receipt has invalid timestamps"
            )
        if parsed_expiry <= parsed_completion:
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored recovery receipt expires before it completed"
            )
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or count < 0
        ):
            raise IdentityRecoveryReceiptUnavailableError(
                "Stored recovery receipt is incomplete"
            )
        if parsed_expiry <= _now():
            # Receipt lookup is deliberately read-only. Tombstone compaction is
            # performed by the serialized recovery write path, never by status GET.
            return {"recovery_id": recovery_id, "status": "expired"}
        return {
            "recovery_id": recovery_id,
            "status": "committed",
            "revoked_sessions": count,
            "completed_at": _stamp(parsed_completion),
        }

    @staticmethod
    def _verify_password(
        encoded: str,
        password: str,
        cooldown_ticket: int | None = None,
        deadline: float | None = None,
        database: Database | None = None,
        *,
        reserve_recovery_slot: bool = False,
    ) -> bool:
        def verify() -> bool:
            try:
                return _PASSWORDS.verify(encoded, password)
            except (VerifyMismatchError, InvalidHashError):
                return False
            except VerificationError as error:
                if _is_argon2_resource_error(error):
                    raise IdentityBusyError(
                        "Authentication capacity is temporarily exhausted"
                    ) from error
                return False

        if deadline is None:
            raise IdentityBusyError("Authentication capacity is temporarily exhausted")
        locally_owned_ticket = False
        if cooldown_ticket is None:
            if database is None:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            unpaced = _acquire_unpaced_verification(database, deadline)
            if unpaced:
                try:
                    return verify()
                finally:
                    _release_unpaced_verification()
            # Cooldown may have started after the initial semaphore check.
            # This fallback acquires its own ticket and must release it here;
            # callers only own tickets returned by _acquire_verification_slot.
            cooldown_ticket = _acquire_cooldown_admission(
                deadline, reserve_recovery_slot=reserve_recovery_slot
            )
            locally_owned_ticket = True

        global _LAST_COOLDOWN_VERIFY_COMPLETED_AT
        lock_acquired = False
        try:
            # Do not start paced work until every verifier admitted before the
            # cooldown commit has finished.
            with _COOLDOWN_ADMISSION_CONDITION:
                while _COOLDOWN_TRANSITION_PENDING:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise IdentityBusyError(
                            "Authentication capacity is temporarily exhausted"
                        )
                    _COOLDOWN_ADMISSION_CONDITION.wait(remaining)
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not _COOLDOWN_VERIFY_START_LOCK.acquire(timeout=remaining):
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            lock_acquired = True
            with _COOLDOWN_ADMISSION_CONDITION:
                last_completion = _LAST_COOLDOWN_VERIFY_COMPLETED_AT
            wait_seconds = (
                0.0 if last_completion is None
                else max(
                    0.0,
                    _COOLDOWN_VERIFY_INTERVAL_SECONDS
                    - (time.monotonic() - last_completion),
                )
            )
            remaining = deadline - time.monotonic()
            if remaining <= 0 or wait_seconds >= remaining:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            if wait_seconds:
                time.sleep(wait_seconds)
            if time.monotonic() >= deadline:
                raise IdentityBusyError("Authentication capacity is temporarily exhausted")
            try:
                return verify()
            finally:
                with _COOLDOWN_ADMISSION_CONDITION:
                    _LAST_COOLDOWN_VERIFY_COMPLETED_AT = time.monotonic()
        finally:
            if lock_acquired:
                _COOLDOWN_VERIFY_START_LOCK.release()
            if locally_owned_ticket:
                _release_cooldown_admission(cooldown_ticket)

    def session_is_valid(self, token: str) -> bool:
        if not isinstance(token, str) or not _SESSION_TOKEN_RE.fullmatch(token):
            return False
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT expires_at, absolute_expires_at, revoked_at
                   FROM auth_sessions WHERE token_hash=?""",
                (_token_hash(token),),
            ).fetchone()
        if row is None or row["revoked_at"] is not None:
            return False
        deadline = _session_expiry_datetime(
            row["expires_at"], row["absolute_expires_at"]
        )
        return deadline is not None and deadline > _now()

    def session_remaining_seconds(self, token: str) -> int | None:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,128}", token):
            return None
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT expires_at, absolute_expires_at, revoked_at
                   FROM auth_sessions WHERE token_hash=?""",
                (_token_hash(token),),
            ).fetchone()
        if row is None or row["revoked_at"] is not None:
            return None
        deadline = _session_expiry_datetime(
            row["expires_at"], row["absolute_expires_at"]
        )
        if deadline is None:
            return None
        remaining = (deadline - _now()).total_seconds()
        if remaining <= 0:
            return None
        return max(1, int(remaining + 0.999))

    def revoke_session(self, token: str) -> bool:
        if not isinstance(token, str) or not _SESSION_TOKEN_RE.fullmatch(token):
            return False
        with self.database.connection() as connection:
            # Sample expiry only after obtaining the writer lock so a session
            # cannot expire while this revocation waits behind another writer.
            connection.execute("BEGIN IMMEDIATE")
            now = _stamp()
            row = connection.execute(
                """SELECT session_id FROM auth_sessions
                   WHERE token_hash=? AND revoked_at IS NULL
                     AND expires_at > ? AND absolute_expires_at > ?""",
                (_token_hash(token), now, now),
            ).fetchone()
            if row is None:
                return False
            cursor = connection.execute(
                """UPDATE auth_sessions SET revoked_at=?
                   WHERE token_hash=? AND revoked_at IS NULL
                     AND expires_at > ? AND absolute_expires_at > ?""",
                (now, _token_hash(token), now, now),
            )
            if cursor.rowcount != 1:
                return False
            from .audit import AuditJournal

            AuditJournal.append(
                connection, event_id=f"owner:session-revoked:{row['session_id']}",
                event_class="SECURITY", event_type="owner.session.revoked",
                metadata={"actor_type": "OWNER", "session_ref": str(row["session_id"]),
                          "action": "owner.logout", "outcome": "revoked"},
                occurred_at=now,
            )
            return True

    def owner_session_is_valid_in_connection(
        self, connection: sqlite3.Connection, owner_session_token: str
    ) -> bool:
        """Validate the owner session in the caller's SQLite read snapshot."""
        try:
            self._require_active_owner_session(
                connection, owner_session_token, _stamp()
            )
        except IdentitySessionInvalidError:
            return False
        return True

    @staticmethod
    def _require_active_owner_session(
        connection, owner_session_token: str, operation_time: str
    ) -> None:
        if not isinstance(owner_session_token, str) or not _SESSION_TOKEN_RE.fullmatch(
            owner_session_token
        ):
            raise IdentitySessionInvalidError("Owner session is invalid or expired")
        session = connection.execute(
            """SELECT expires_at, absolute_expires_at, revoked_at
               FROM auth_sessions WHERE token_hash=?""",
            (_token_hash(owner_session_token),),
        ).fetchone()
        ttl_deadline = (
            _parse_utc_timestamp(session["expires_at"])
            if session is not None else None
        )
        absolute_deadline = (
            _parse_utc_timestamp(session["absolute_expires_at"])
            if session is not None else None
        )
        operation_datetime = _parse_utc_timestamp(operation_time)
        if (
            session is None
            or session["revoked_at"] is not None
            or ttl_deadline is None
            or absolute_deadline is None
            or operation_datetime is None
            or min(ttl_deadline, absolute_deadline) <= operation_datetime
        ):
            raise IdentitySessionInvalidError("Owner session is invalid or expired")

    def start_pairing(self, owner_session_token: str) -> dict[str, str]:
        code = secrets.token_urlsafe(32)
        challenge = secrets.token_urlsafe(32)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            # The writer lock is the authorization linearization point: logout
            # and session expiry cannot race past this pairing write.
            now = _now()
            now_stamp = _stamp(now)
            self._require_active_owner_session(connection, owner_session_token, now_stamp)
            # Keep a consumed code's result available for bounded retries after a
            # response-loss window. Unconsumed expired codes are removed immediately;
            # consumed records are retained for 24 hours for idempotent claim replay.
            connection.execute(
                """DELETE FROM pairing_codes
                   WHERE (consumed_at IS NULL AND expires_at <= ?)
                      OR (consumed_at IS NOT NULL AND consumed_at <= ?)""",
                (now_stamp, _stamp(now - timedelta(hours=24))),
            )
            active = connection.execute(
                """SELECT COUNT(*) AS active_count, MIN(expires_at) AS earliest_expiry
                   FROM pairing_codes
                   WHERE consumed_at IS NULL AND expires_at > ?""",
                (now_stamp,),
            ).fetchone()
            if active["active_count"] >= _MAX_ACTIVE_PAIRING_CHALLENGES:
                earliest = datetime.fromisoformat(
                    active["earliest_expiry"].replace("Z", "+00:00")
                )
                retry_after = int((earliest - now).total_seconds()) + 1
                raise IdentityPairingLimitError(retry_after)
            connection.execute(
                """INSERT INTO pairing_codes(code_hash, challenge, created_at, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (_token_hash(code), challenge, now_stamp, _stamp(now + _PAIRING_LIFETIME)),
            )
        return {"pairing_code": code, "challenge": challenge,
                "expires_at": _stamp(now + _PAIRING_LIFETIME)}

    def cancel_active_pairings(self, owner_session_token: str) -> int:
        """Retire every unconsumed challenge after a lost pairing response."""
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            operation_time = _stamp()
            self._require_active_owner_session(
                connection, owner_session_token, operation_time
            )
            cursor = connection.execute(
                "DELETE FROM pairing_codes WHERE consumed_at IS NULL"
            )
            return cursor.rowcount

    def claim_pairing(
        self, *, pairing_code: str, device_name: str, public_key: str, signature: str
    ) -> dict[str, str]:
        if not isinstance(device_name, str) or not device_name.strip() or len(device_name) > 80:
            raise ValueError("Device name must contain 1 to 80 characters")
        try:
            device_name.encode("utf-8", errors="strict")
        except UnicodeEncodeError as error:
            raise ValueError("Device name must contain valid Unicode") from error
        if any(ord(character) < 32 or ord(character) == 127 for character in device_name):
            raise ValueError("Device name must not contain control characters")
        if not isinstance(pairing_code, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{32,128}", pairing_code
        ):
            raise IdentityError("Pairing code is invalid or expired")
        try:
            key_bytes = base64.b64decode(public_key, validate=True)
            signature_bytes = base64.b64decode(signature, validate=True)
            key = Ed25519PublicKey.from_public_bytes(key_bytes)
        except (ValueError, TypeError) as error:
            raise ValueError("Device key or signature encoding is invalid") from error

        code_hash = _token_hash(pairing_code)
        # Read the immutable challenge and verify proof before taking SQLite's
        # writer lock. Invalid or random local claims must not block owner writes.
        with self.database.connection() as connection:
            snapshot = connection.execute(
                """SELECT challenge, expires_at, consumed_at, claimed_device_id
                   FROM pairing_codes WHERE code_hash=?""",
                (code_hash,),
            ).fetchone()
        if snapshot is None:
            raise IdentityError("Pairing code is invalid or expired")

        observed_at = _stamp()
        if snapshot["consumed_at"] is None and snapshot["expires_at"] <= observed_at:
            raise IdentityError("Pairing code is invalid or expired")
        if (
            snapshot["consumed_at"] is not None
            and snapshot["consumed_at"] <= _stamp(_now() - timedelta(hours=24))
        ):
            raise IdentityError("Pairing code is invalid or expired")
        try:
            key.verify(signature_bytes, snapshot["challenge"].encode("utf-8"))
        except InvalidSignature as error:
            raise IdentityError("Device proof of possession failed") from error

        fingerprint = hashlib.sha256(key_bytes).hexdigest()
        if snapshot["consumed_at"] is not None:
            # A committed claim is immutable. Resolve an idempotent retry using
            # a read-only lookup so a lost-response replay cannot take SQLite's
            # writer lock ahead of owner revocation or pairing cancellation.
            with self.database.connection() as connection:
                existing = connection.execute(
                    """SELECT device_id, status, key_fingerprint
                       FROM trusted_devices WHERE device_id=?""",
                    (snapshot["claimed_device_id"],),
                ).fetchone() if snapshot["claimed_device_id"] else None
            if existing is None or existing["key_fingerprint"] != fingerprint:
                raise IdentityError("Pairing code is invalid or already claimed")
            return {
                "device_id": existing["device_id"],
                "status": existing["status"],
                "key_fingerprint": existing["key_fingerprint"],
            }

        with self.database.connection() as connection:
            # Re-read all mutable pairing state after acquiring the writer lock.
            # Cancellation, expiry, and competing claims remain authoritative.
            connection.execute("BEGIN IMMEDIATE")
            pairing = connection.execute(
                """SELECT challenge, expires_at, consumed_at, claimed_device_id
                   FROM pairing_codes WHERE code_hash=?""",
                (code_hash,),
            ).fetchone()
            operation_time = _stamp()
            if (
                pairing is None
                or pairing["challenge"] != snapshot["challenge"]
            ):
                raise IdentityError("Pairing code is invalid or expired")

            if pairing["consumed_at"] is None and pairing["expires_at"] <= operation_time:
                raise IdentityError("Pairing code is invalid or expired")
            if (
                pairing["consumed_at"] is not None
                and pairing["consumed_at"] <= _stamp(
                    _now() - timedelta(hours=24)
                )
            ):
                raise IdentityError("Pairing code is invalid or expired")

            if pairing["consumed_at"] is not None:
                # A retry after a lost response is successful only for the exact
                # device key that consumed this code. Never reveal another claim.
                claimed_device_id = pairing["claimed_device_id"]
                existing = connection.execute(
                    """SELECT device_id, status, key_fingerprint
                       FROM trusted_devices WHERE device_id=?""",
                    (claimed_device_id,),
                ).fetchone() if claimed_device_id else None
                if existing is None or existing["key_fingerprint"] != fingerprint:
                    raise IdentityError("Pairing code is invalid or already claimed")
                return {
                    "device_id": existing["device_id"],
                    "status": existing["status"],
                    "key_fingerprint": existing["key_fingerprint"],
                }

            if connection.execute(
                "SELECT 1 FROM trusted_devices WHERE key_fingerprint=?", (fingerprint,)
            ).fetchone() is not None:
                raise DuplicateDeviceKeyError("This device key is already registered")

            device_id = secrets.token_urlsafe(18)
            # Re-sample immediately before the conditional consume so a claim
            # that crosses its expiry during key/device checks is rejected.
            operation_time = _stamp()
            if pairing["expires_at"] <= operation_time:
                raise IdentityError("Pairing code is invalid or expired")
            consumed = connection.execute(
                """UPDATE pairing_codes
                   SET consumed_at=?, claimed_device_id=?
                   WHERE code_hash=? AND consumed_at IS NULL AND expires_at > ?""",
                (operation_time, device_id, code_hash, operation_time),
            )
            if consumed.rowcount != 1:
                raise IdentityError("Pairing code is invalid or expired")
            connection.execute(
                """INSERT INTO trusted_devices
                   (device_id, device_name, public_key, key_fingerprint, status, created_at)
                   VALUES (?, ?, ?, ?, 'pending', ?)""",
                (device_id, device_name.strip(), base64.b64encode(key_bytes).decode("ascii"),
                 fingerprint, operation_time),
            )
            source_event = connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_claimed', 'device', ?, ?)""",
                (device_id, operation_time),
            )
            AuditJournal.append(
                connection, event_id=f"identity:device-claimed:{source_event.lastrowid}",
                event_class="SECURITY", event_type="device.claimed",
                metadata={"actor_type": "DEVICE", "device_ref": device_id,
                          "action": "device.claim", "outcome": "pending"},
                occurred_at=operation_time,
            )
        return {"device_id": device_id, "status": "pending", "key_fingerprint": fingerprint}

    @staticmethod
    def _device_session_message(
        purpose: str, challenge_id: str, device_id: str, nonce: str,
        session_id: str | None,
    ) -> str:
        return "\n".join((
            "GLAFIRA-DEVICE-SESSION-V1",
            purpose,
            challenge_id,
            device_id,
            nonce,
            session_id or "-",
        ))

    @staticmethod
    def _verify_device_session_signature(
        public_key: str, signature: str, message: str
    ) -> None:
        try:
            key_bytes = base64.b64decode(public_key, validate=True)
            signature_bytes = base64.b64decode(signature, validate=True)
            if len(key_bytes) != 32 or len(signature_bytes) != 64:
                raise ValueError
            Ed25519PublicKey.from_public_bytes(key_bytes).verify(
                signature_bytes, message.encode("utf-8")
            )
        except (ValueError, TypeError, InvalidSignature) as error:
            raise IdentityDeviceSessionInvalidError(
                "Device session proof is invalid"
            ) from error

    def start_device_session_challenge(self, device_id: str) -> dict[str, Any]:
        """Create a bounded, one-use challenge for initial session issuance."""
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityDeviceSessionInvalidError("Device is not trusted")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _now()
            now_stamp = _stamp(now)
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?",
                (device_id,),
            ).fetchone()
            if device is None or device["status"] != "trusted":
                raise IdentityDeviceSessionInvalidError("Device is not trusted")
            connection.execute(
                "DELETE FROM device_auth_challenges WHERE expires_at <= ?",
                (now_stamp,),
            )
            # The public challenge endpoint must be safe to retry. Reuse the
            # current unconsumed issue challenge so callers who know a device
            # ID cannot fill all per-device slots and starve the real device.
            existing = connection.execute(
                """SELECT challenge_id, nonce, expires_at FROM device_auth_challenges
                   WHERE device_id=? AND purpose='issue'
                     AND consumed_at IS NULL AND expires_at > ?
                   ORDER BY created_at DESC, rowid DESC LIMIT 1""",
                (device_id, now_stamp),
            ).fetchone()
            if existing is not None:
                challenge_id = str(existing["challenge_id"])
                nonce = str(existing["nonce"])
                expires_at = _parse_utc_timestamp(existing["expires_at"])
                if expires_at is None:
                    raise IdentityDeviceSessionInvalidError(
                        "Device session challenge is invalid or expired"
                    )
                return {
                    "challenge_id": challenge_id,
                    "device_id": device_id,
                    "purpose": "issue",
                    "signing_message": self._device_session_message(
                        "issue", challenge_id, device_id, nonce, None
                    ),
                    "expires_in": max(1, int((expires_at - now).total_seconds())),
                }
            active = int(connection.execute(
                """SELECT COUNT(*) FROM device_auth_challenges
                   WHERE device_id=? AND consumed_at IS NULL AND expires_at > ?""",
                (device_id, now_stamp),
            ).fetchone()[0])
            if active >= _MAX_ACTIVE_DEVICE_CHALLENGES_PER_DEVICE:
                raise IdentityDeviceSessionLimitError()
            challenge_id = secrets.token_urlsafe(24)
            nonce = secrets.token_urlsafe(32)
            connection.execute(
                """INSERT INTO device_auth_challenges(
                       challenge_id, device_id, purpose, nonce, session_id,
                       created_at, expires_at
                   ) VALUES (?, ?, 'issue', ?, NULL, ?, ?)""",
                (
                    challenge_id, device_id, nonce, now_stamp,
                    _stamp(now + _DEVICE_AUTH_CHALLENGE_LIFETIME),
                ),
            )
        return {
            "challenge_id": challenge_id,
            "device_id": device_id,
            "purpose": "issue",
            "signing_message": self._device_session_message(
                "issue", challenge_id, device_id, nonce, None
            ),
            "expires_in": int(_DEVICE_AUTH_CHALLENGE_LIFETIME.total_seconds()),
        }

    def start_device_session_renewal_challenge(self, token: str) -> dict[str, Any]:
        """Create a renewal challenge bound to the currently active session."""
        if not isinstance(token, str) or not _SESSION_TOKEN_RE.fullmatch(token):
            raise IdentityDeviceSessionInvalidError("Device session is invalid or expired")
        challenge_id = secrets.token_urlsafe(24)
        nonce = secrets.token_urlsafe(32)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _now()
            now_stamp = _stamp(now)
            session = connection.execute(
                """SELECT s.session_id, s.device_id, s.expires_at,
                          s.absolute_expires_at, d.status
                   FROM device_sessions s
                   JOIN trusted_devices d ON d.device_id=s.device_id
                   WHERE s.token_hash=? AND s.revoked_at IS NULL""",
                (_token_hash(token),),
            ).fetchone()
            session_deadline = (
                _session_expiry_datetime(
                    session["expires_at"], session["absolute_expires_at"]
                )
                if session is not None else None
            )
            if (
                session is None
                or session["status"] != "trusted"
                or session_deadline is None
                or session_deadline <= now
            ):
                raise IdentityDeviceSessionInvalidError(
                    "Device session is invalid or expired"
                )
            device_id = str(session["device_id"])
            connection.execute(
                "DELETE FROM device_auth_challenges WHERE expires_at <= ?",
                (now_stamp,),
            )
            active = int(connection.execute(
                """SELECT COUNT(*) FROM device_auth_challenges
                   WHERE device_id=? AND consumed_at IS NULL AND expires_at > ?""",
                (device_id, now_stamp),
            ).fetchone()[0])
            if active >= _MAX_ACTIVE_DEVICE_CHALLENGES_PER_DEVICE:
                raise IdentityDeviceSessionLimitError()
            connection.execute(
                """INSERT INTO device_auth_challenges(
                       challenge_id, device_id, purpose, nonce, session_id,
                       created_at, expires_at
                   ) VALUES (?, ?, 'renew', ?, ?, ?, ?)""",
                (
                    challenge_id, device_id, nonce, session["session_id"],
                    now_stamp, _stamp(now + _DEVICE_AUTH_CHALLENGE_LIFETIME),
                ),
            )
        return {
            "challenge_id": challenge_id,
            "device_id": device_id,
            "purpose": "renew",
            "signing_message": self._device_session_message(
                "renew", challenge_id, device_id, nonce, str(session["session_id"])
            ),
            "expires_in": int(_DEVICE_AUTH_CHALLENGE_LIFETIME.total_seconds()),
        }

    def issue_device_session(self, challenge_id: str, signature: str) -> dict[str, Any]:
        """Issue a short-lived token once, after trusted-device proof of possession."""
        if not isinstance(challenge_id, str) or not _DEVICE_CHALLENGE_ID_RE.fullmatch(
            challenge_id
        ):
            raise IdentityDeviceSessionInvalidError("Device session challenge is invalid")
        token = secrets.token_urlsafe(32)
        session_id = _new_device_session_id()
        scopes = list(_DEVICE_SESSION_DEFAULT_SCOPES)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _now()
            now_stamp = _stamp(now)
            challenge = connection.execute(
                """SELECT c.device_id, c.purpose, c.nonce, c.session_id,
                          c.expires_at, c.consumed_at, d.public_key, d.status,
                          EXISTS(SELECT 1 FROM device_operation_grants g
                                 WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                              AS operations_write_enabled,
                          EXISTS(SELECT 1 FROM device_shared_read_grants g
                                 WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                              AS shared_read_enabled
                   FROM device_auth_challenges c
                   JOIN trusted_devices d ON d.device_id=c.device_id
                   WHERE c.challenge_id=?""",
                (challenge_id,),
            ).fetchone()
            if (
                challenge is None
                or challenge["purpose"] != "issue"
                or challenge["session_id"] is not None
                or challenge["consumed_at"] is not None
                or challenge["expires_at"] <= now_stamp
                or challenge["status"] != "trusted"
            ):
                raise IdentityDeviceSessionInvalidError(
                    "Device session challenge is invalid or expired"
                )
            message = self._device_session_message(
                "issue", challenge_id, str(challenge["device_id"]),
                str(challenge["nonce"]), None,
            )
            self._verify_device_session_signature(
                str(challenge["public_key"]), signature, message
            )
            if bool(challenge["operations_write_enabled"]):
                scopes.append("device:operations:write")
            if bool(challenge["shared_read_enabled"]):
                scopes.append("device:projects:read")
            active_count = int(connection.execute(
                """SELECT COUNT(*) FROM device_sessions
                   WHERE device_id=? AND revoked_at IS NULL
                     AND expires_at > ? AND absolute_expires_at > ?""",
                (challenge["device_id"], now_stamp, now_stamp),
            ).fetchone()[0])
            if active_count >= _MAX_ACTIVE_DEVICE_SESSIONS_PER_DEVICE:
                raise IdentityDeviceSessionLimitError()
            expires_at = _stamp(now + _DEVICE_SESSION_LIFETIME)
            absolute_expires_at = _stamp(now + _ABSOLUTE_SESSION_LIFETIME)
            connection.execute(
                """INSERT INTO device_sessions(
                       session_id, owner_id, device_id, token_hash, scopes_json,
                       created_at, expires_at, absolute_expires_at
                   ) VALUES (?, 1, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id, challenge["device_id"], _token_hash(token),
                    json.dumps(scopes, separators=(",", ":")), now_stamp, expires_at,
                    absolute_expires_at,
                ),
            )
            connection.execute(
                """UPDATE device_auth_challenges SET consumed_at=?
                   WHERE challenge_id=? AND consumed_at IS NULL""",
                (now_stamp, challenge_id),
            )
            connection.execute(
                "UPDATE trusted_devices SET last_seen_at=? WHERE device_id=?",
                (now_stamp, challenge["device_id"]),
            )
            source_event = connection.execute(
                """INSERT INTO device_session_events(
                       event_type, actor, device_id, session_id, occurred_at
                   ) VALUES ('issued', 'device', ?, ?, ?)""",
                (challenge["device_id"], session_id, now_stamp),
            )
            from .audit import AuditJournal

            AuditJournal.append(
                connection, event_id=f"identity:device-session-issued:{source_event.lastrowid}",
                event_class="SECURITY", event_type="device.session.issued",
                metadata={"actor_type": "DEVICE", "device_ref": str(challenge["device_id"]),
                          "session_ref": session_id, "action": "device.session.issue",
                          "outcome": "issued"},
                occurred_at=now_stamp,
            )
            owner_scope_id = self._owner_scope_id_in_connection(connection)
            if owner_scope_id is None:
                raise IdentityDeviceSessionInvalidError("Owner scope metadata is unavailable")
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": int(_DEVICE_SESSION_LIFETIME.total_seconds()),
            "device_id": str(challenge["device_id"]),
            "scopes": scopes,
            "owner_scope_id": owner_scope_id,
        }

    def renew_device_session(
        self, token: str, challenge_id: str, signature: str
    ) -> dict[str, Any]:
        """Rotate an active device token after fresh proof; old/new state commits atomically."""
        if (
            not isinstance(token, str)
            or not _SESSION_TOKEN_RE.fullmatch(token)
            or not isinstance(challenge_id, str)
            or not _DEVICE_CHALLENGE_ID_RE.fullmatch(challenge_id)
        ):
            raise IdentityDeviceSessionInvalidError("Device session is invalid or expired")
        new_token = secrets.token_urlsafe(32)
        new_session_id = _new_device_session_id()
        token_hash = _token_hash(token)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _now()
            now_stamp = _stamp(now)
            current = connection.execute(
                """SELECT s.session_id, s.device_id, s.scopes_json, s.expires_at,
                          s.absolute_expires_at, s.revoked_at, d.status, d.public_key,
                          EXISTS(SELECT 1 FROM device_operation_grants g
                                 WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                              AS operations_write_enabled,
                          EXISTS(SELECT 1 FROM device_shared_read_grants g
                                 WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                              AS shared_read_enabled
                   FROM device_sessions s
                   JOIN trusted_devices d ON d.device_id=s.device_id
                   WHERE s.token_hash=?""",
                (token_hash,),
            ).fetchone()
            challenge = connection.execute(
                """SELECT device_id, purpose, nonce, session_id, expires_at, consumed_at
                   FROM device_auth_challenges WHERE challenge_id=?""",
                (challenge_id,),
            ).fetchone()
            current_deadline = (
                _session_expiry_datetime(
                    current["expires_at"], current["absolute_expires_at"]
                )
                if current is not None else None
            )
            if (
                current is None
                or current["revoked_at"] is not None
                or current_deadline is None
                or current_deadline <= now
                or current["status"] != "trusted"
                or challenge is None
                or challenge["purpose"] != "renew"
                or challenge["device_id"] != current["device_id"]
                or challenge["session_id"] != current["session_id"]
                or challenge["consumed_at"] is not None
                or challenge["expires_at"] <= now_stamp
            ):
                raise IdentityDeviceSessionInvalidError(
                    "Device session or renewal challenge is invalid or expired"
                )
            self._verify_device_session_signature(
                str(current["public_key"]),
                signature,
                self._device_session_message(
                    "renew", challenge_id, str(current["device_id"]),
                    str(challenge["nonce"]), str(current["session_id"]),
                ),
            )
            try:
                existing_scopes = json.loads(str(current["scopes_json"]))
            except (TypeError, ValueError, json.JSONDecodeError):
                raise IdentityDeviceSessionInvalidError("Device session scopes are invalid")
            if (
                not isinstance(existing_scopes, list)
                or not all(isinstance(scope, str) for scope in existing_scopes)
                or any(scope not in _DEVICE_SESSION_ALLOWED_SCOPES for scope in existing_scopes)
            ):
                raise IdentityDeviceSessionInvalidError("Device session scopes are invalid")
            # Renewal preserves only the existing server-granted scopes; it never
            # accepts a client-supplied scope list or widens an existing grant.
            scopes = [
                scope for scope in existing_scopes
                if (
                    (scope != "device:operations:write" or bool(current["operations_write_enabled"]))
                    and (scope != "device:projects:read" or bool(current["shared_read_enabled"]))
                )
            ]
            expires_at = _stamp(now + _DEVICE_SESSION_LIFETIME)
            renewed_deadline = _session_expiry_datetime(
                expires_at, current["absolute_expires_at"]
            )
            if renewed_deadline is None or renewed_deadline <= now:
                raise IdentityDeviceSessionInvalidError(
                    "Device session is invalid or expired"
                )
            # A renewed bearer token remains in the original session family.
            # Never restart the seven-day absolute lifetime on token rotation.
            connection.execute(
                """INSERT INTO device_sessions(
                       session_id, owner_id, device_id, token_hash, scopes_json,
                       created_at, expires_at, absolute_expires_at
                   ) VALUES (?, 1, ?, ?, ?, ?, ?, ?)""",
                (
                    new_session_id, current["device_id"], _token_hash(new_token),
                    json.dumps(scopes, separators=(",", ":")), now_stamp, expires_at,
                    current["absolute_expires_at"],
                ),
            )
            revoked = connection.execute(
                """UPDATE device_sessions SET revoked_at=?, replaced_by_session_id=?
                   WHERE session_id=? AND revoked_at IS NULL
                     AND expires_at > ? AND absolute_expires_at > ?""",
                (
                    now_stamp, new_session_id, current["session_id"],
                    now_stamp, now_stamp,
                ),
            )
            if revoked.rowcount != 1:
                raise IdentityDeviceSessionInvalidError(
                    "Device session is invalid or expired"
                )
            connection.execute(
                """UPDATE device_auth_challenges SET consumed_at=?
                   WHERE challenge_id=? AND consumed_at IS NULL""",
                (now_stamp, challenge_id),
            )
            connection.execute(
                "UPDATE trusted_devices SET last_seen_at=? WHERE device_id=?",
                (now_stamp, current["device_id"]),
            )
            source_event = connection.execute(
                """INSERT INTO device_session_events(
                       event_type, actor, device_id, session_id, occurred_at
                   ) VALUES ('renewed', 'device', ?, ?, ?)""",
                (current["device_id"], new_session_id, now_stamp),
            )
            from .audit import AuditJournal

            AuditJournal.append(
                connection, event_id=f"identity:device-session-renewed:{source_event.lastrowid}",
                event_class="SECURITY", event_type="device.session.renewed",
                metadata={"actor_type": "DEVICE", "device_ref": str(current["device_id"]),
                          "session_ref": new_session_id, "action": "device.session.renew",
                          "outcome": "renewed"},
                occurred_at=now_stamp,
            )
            owner_scope_id = self._owner_scope_id_in_connection(connection)
            if owner_scope_id is None:
                raise IdentityDeviceSessionInvalidError("Owner scope metadata is unavailable")
        return {
            "access_token": new_token,
            "token_type": "Bearer",
            "expires_in": max(
                1, int((renewed_deadline - now).total_seconds() + 0.999)
            ),
            "device_id": str(current["device_id"]),
            "scopes": scopes,
            "owner_scope_id": owner_scope_id,
        }

    @staticmethod
    def _owner_scope_id_in_connection(connection: sqlite3.Connection) -> str | None:
        row = connection.execute(
            "SELECT value FROM core_metadata WHERE key='owner_scope_id'"
        ).fetchone()
        if row is None:
            return None
        value = row["value"]
        if not isinstance(value, str) or not _OWNER_SCOPE_ID_RE.fullmatch(value):
            return None
        return value

    def get_device_session_in_connection(
        self, connection: sqlite3.Connection, token: str
    ) -> dict[str, Any] | None:
        """Read active session metadata using the caller's SQLite snapshot."""
        if not isinstance(token, str) or not _SESSION_TOKEN_RE.fullmatch(token):
            return None
        row = connection.execute(
            """SELECT s.session_id, s.device_id, s.scopes_json, s.expires_at,
                      s.absolute_expires_at
               FROM device_sessions s
               JOIN trusted_devices d ON d.device_id=s.device_id
               WHERE s.token_hash=? AND s.revoked_at IS NULL
                 AND d.status='trusted'""",
            (_token_hash(token),),
        ).fetchone()
        if row is None:
            return None
        owner_scope_id = self._owner_scope_id_in_connection(connection)
        if owner_scope_id is None:
            return None
        now = _now()
        deadline = _session_expiry_datetime(
            row["expires_at"], row["absolute_expires_at"]
        )
        if deadline is None or deadline <= now:
            return None
        try:
            scopes = json.loads(str(row["scopes_json"]))
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
        if (
            not isinstance(scopes, list)
            or not all(isinstance(scope, str) for scope in scopes)
            or any(scope not in _DEVICE_SESSION_ALLOWED_SCOPES for scope in scopes)
        ):
            return None
        remaining = (deadline - now).total_seconds()
        if remaining <= 0:
            return None
        return {
            "session_id": str(row["session_id"]),
            "device_id": str(row["device_id"]),
            "scopes": scopes,
            "expires_in": max(1, int(remaining + 0.999)),
            "owner_scope_id": owner_scope_id,
        }

    def get_device_session(self, token: str) -> dict[str, Any] | None:
        """Return the current session's non-secret metadata, if still authorized."""
        with self.database.connection() as connection:
            return self.get_device_session_in_connection(connection, token)

    def device_session_has_scope_in_connection(
        self, connection: sqlite3.Connection, token: str, required_scope: str
    ) -> bool:
        """Check a session and its live owner grant in the caller's DB snapshot."""
        if (
            not isinstance(required_scope, str)
            or required_scope not in _DEVICE_SESSION_ALLOWED_SCOPES
        ):
            return False
        session = self.get_device_session_in_connection(connection, token)
        if not session or required_scope not in session["scopes"]:
            return False
        if required_scope in {"device:operations:write", "device:projects:read"}:
            table = (
                "device_operation_grants"
                if required_scope == "device:operations:write"
                else "device_shared_read_grants"
            )
            grant = connection.execute(
                f"SELECT 1 FROM {table} WHERE device_id=? AND revoked_at IS NULL",
                (session["device_id"],),
            ).fetchone()
            return grant is not None
        return True

    def device_session_has_scope(self, token: str, required_scope: str) -> bool:
        """Check the token's server-issued scope and live owner grant."""
        with self.database.connection() as connection:
            connection.execute("BEGIN")
            return self.device_session_has_scope_in_connection(
                connection, token, required_scope
            )

    def revoke_device_session(self, token: str) -> bool:
        if not isinstance(token, str) or not _SESSION_TOKEN_RE.fullmatch(token):
            return False
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            row = connection.execute(
                """SELECT session_id, device_id FROM device_sessions
                   WHERE token_hash=? AND revoked_at IS NULL
                     AND expires_at > ? AND absolute_expires_at > ?""",
                (_token_hash(token), now_stamp, now_stamp),
            ).fetchone()
            if row is None:
                return False
            connection.execute(
                "UPDATE device_sessions SET revoked_at=? WHERE session_id=? AND revoked_at IS NULL",
                (now_stamp, row["session_id"]),
            )
            source_event = connection.execute(
                """INSERT INTO device_session_events(
                       event_type, actor, device_id, session_id, occurred_at
                   ) VALUES ('revoked', 'device', ?, ?, ?)""",
                (row["device_id"], row["session_id"], now_stamp),
            )
            from .audit import AuditJournal

            AuditJournal.append(
                connection, event_id=f"identity:device-session-revoked:{source_event.lastrowid}",
                event_class="SECURITY", event_type="device.session.revoked",
                metadata={"actor_type": "DEVICE", "device_ref": str(row["device_id"]),
                          "session_ref": str(row["session_id"]), "action": "device.session.revoke",
                          "outcome": "revoked"},
                occurred_at=now_stamp,
            )
            return True

    def list_devices(
        self,
        owner_session_token: str,
        limit: int = 50,
        cursor: tuple[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Return a bounded keyset page after revalidating the owner session."""
        if (
            not isinstance(limit, int) or isinstance(limit, bool)
            or not 1 <= limit <= 101
            or (
                cursor is not None
                and (
                    not isinstance(cursor, tuple)
                    or len(cursor) != 2
                    or not all(isinstance(value, str) for value in cursor)
                    or not _DEVICE_ID_RE.fullmatch(cursor[1])
                )
            )
        ):
            raise ValueError("Device page is outside the allowed bounds")
        with self.database.connection() as connection:
            connection.execute("BEGIN")
            self._require_active_owner_session(connection, owner_session_token, _stamp())
            if cursor is None:
                rows = connection.execute(
                    """SELECT d.device_id, d.device_name, d.key_fingerprint, d.status, d.created_at,
                              d.approved_at, d.revoked_at, d.last_seen_at,
                              EXISTS(SELECT 1 FROM device_operation_grants g
                                     WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                                  AS operations_write_enabled,
                              EXISTS(SELECT 1 FROM device_shared_read_grants g
                                     WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                                  AS shared_read_enabled
                       FROM trusted_devices d
                       ORDER BY d.created_at, d.device_id
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """SELECT d.device_id, d.device_name, d.key_fingerprint, d.status, d.created_at,
                              d.approved_at, d.revoked_at, d.last_seen_at,
                              EXISTS(SELECT 1 FROM device_operation_grants g
                                     WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                                  AS operations_write_enabled,
                              EXISTS(SELECT 1 FROM device_shared_read_grants g
                                     WHERE g.device_id=d.device_id AND g.revoked_at IS NULL)
                                  AS shared_read_enabled
                       FROM trusted_devices d
                       WHERE d.created_at > ? OR (d.created_at = ? AND d.device_id > ?)
                       ORDER BY d.created_at, d.device_id
                       LIMIT ?""",
                    (cursor[0], cursor[0], cursor[1], limit),
                ).fetchall()
        return [dict(row) for row in rows]

    def approve_device(self, device_id: str, owner_session_token: str) -> None:
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            occurred_at = _stamp()
            self._require_active_owner_session(connection, owner_session_token, occurred_at)
            row = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            if row is None or row["status"] == "revoked":
                raise IdentityError("Device not found or not pending")
            if row["status"] == "trusted":
                return
            connection.execute(
                """UPDATE trusted_devices SET status='trusted', approved_at=?
                   WHERE device_id=? AND status='pending'""",
                (occurred_at, device_id),
            )
            source_event = connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_approved', 'owner', ?, ?)""",
                (device_id, occurred_at),
            )
            AuditJournal.append(
                connection, event_id=f"identity:device-approved:{source_event.lastrowid}",
                event_class="AUTHORITY", event_type="device.approved",
                metadata={"actor_type": "OWNER", "device_ref": device_id,
                          "action": "device.approve", "outcome": "trusted"},
                occurred_at=occurred_at,
            )


    @staticmethod
    def _device_key_rotation_message(
        rotation_id: str, device_id: str, old_fingerprint: str,
        new_fingerprint: str, owner_session_hash: str,
        policy_revision: int, nonce: str, expires_at: str,
    ) -> str:
        return "\\n".join((
            "GLAFIRA-DEVICE-KEY-ROTATION-V1",
            rotation_id, device_id, old_fingerprint, new_fingerprint,
            owner_session_hash, str(policy_revision), nonce, expires_at,
        ))

    def start_device_key_rotation(
        self, device_id: str, new_public_key: str, owner_session_token: str
    ) -> dict[str, Any]:
        """Begin a 24-hour planned rotation for an already trusted Device."""
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityDeviceKeyRotationError("Device is not eligible for key rotation")
        if not isinstance(new_public_key, str) or len(new_public_key) > 128:
            raise IdentityDeviceKeyRotationError("New Device key is invalid")
        try:
            key_bytes = base64.b64decode(new_public_key, validate=True)
            if len(key_bytes) != 32:
                raise ValueError
            Ed25519PublicKey.from_public_bytes(key_bytes)
        except (ValueError, TypeError) as error:
            raise IdentityDeviceKeyRotationError("New Device key is invalid") from error
        canonical_key = base64.b64encode(key_bytes).decode("ascii")
        new_fingerprint = hashlib.sha256(key_bytes).hexdigest()
        rotation_id = secrets.token_urlsafe(24)
        nonce = secrets.token_urlsafe(32)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now = _now()
            now_stamp = _stamp(now)
            self._require_active_owner_session(connection, owner_session_token, now_stamp)
            owner_session_hash = _token_hash(owner_session_token)
            device = connection.execute(
                """SELECT public_key, key_fingerprint, status
                   FROM trusted_devices WHERE device_id=?""",
                (device_id,),
            ).fetchone()
            if device is None or device["status"] != "trusted":
                raise IdentityDeviceKeyRotationError("Only an already trusted Device can rotate its key")
            old_fingerprint = str(device["key_fingerprint"])
            if new_fingerprint == old_fingerprint:
                raise IdentityDeviceKeyRotationError("New Device key must differ from the current key")
            connection.execute(
                """UPDATE device_key_rotations SET status='expired'
                   WHERE status IN ('pending', 'proofed') AND expires_at <= ?""",
                (now_stamp,),
            )
            if connection.execute(
                """SELECT 1 FROM device_key_rotations
                   WHERE device_id=? AND status IN ('pending', 'proofed')""",
                (device_id,),
            ).fetchone() is not None:
                raise IdentityDeviceKeyRotationError("A Device key rotation is already active")
            if connection.execute(
                "SELECT 1 FROM trusted_devices WHERE key_fingerprint=?",
                (new_fingerprint,),
            ).fetchone() is not None:
                raise IdentityDeviceKeyRotationError("New Device key is already registered")
            if connection.execute(
                """SELECT 1 FROM device_key_rotations
                   WHERE new_key_fingerprint=? AND status IN ('pending', 'proofed')""",
                (new_fingerprint,),
            ).fetchone() is not None:
                raise IdentityDeviceKeyRotationError("New Device key is reserved by another rotation")
            policy = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()
            if policy is None:
                raise IdentityDeviceKeyRotationError("Core Lite policy revision is unavailable")
            policy_revision = int(policy["revision"])
            expires_at = _stamp(now + timedelta(hours=24))
            message = self._device_key_rotation_message(
                rotation_id, device_id, old_fingerprint, new_fingerprint,
                owner_session_hash, policy_revision, nonce, expires_at,
            )
            connection.execute(
                """INSERT INTO device_key_rotations(
                    rotation_id, device_id, old_key_fingerprint, new_public_key,
                    new_key_fingerprint, owner_session_token_hash, policy_revision,
                    nonce, signing_message, created_at, expires_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    rotation_id, device_id, old_fingerprint, canonical_key,
                    new_fingerprint, owner_session_hash, policy_revision,
                    nonce, message, now_stamp, expires_at,
                ),
            )
        return {
            "rotation_id": rotation_id,
            "device_id": device_id,
            "old_key_fingerprint": old_fingerprint,
            "new_key_fingerprint": new_fingerprint,
            "signing_message": message,
            "expires_in_seconds": 24 * 60 * 60,
            "status": "pending",
        }

    def prove_device_key_rotation(
        self, device_id: str, rotation_id: str, old_signature: str, new_signature: str,
        owner_session_token: str,
    ) -> dict[str, Any]:
        """Consume the server-issued challenge only after both keys prove possession."""
        if not isinstance(rotation_id, str) or not _DEVICE_CHALLENGE_ID_RE.fullmatch(rotation_id):
            raise IdentityDeviceKeyRotationError("Device key rotation is invalid or expired")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            self._require_active_owner_session(connection, owner_session_token, now_stamp)
            owner_session_hash = _token_hash(owner_session_token)
            rotation = connection.execute(
                """SELECT * FROM device_key_rotations WHERE rotation_id=?""",
                (rotation_id,),
            ).fetchone()
            if (
                rotation is None or rotation["device_id"] != device_id
                or rotation["status"] != "pending"
                or rotation["expires_at"] <= now_stamp
                or rotation["owner_session_token_hash"] != owner_session_hash
            ):
                raise IdentityDeviceKeyRotationError("Device key rotation is invalid, expired or already used")
            policy = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()
            device = connection.execute(
                """SELECT public_key, key_fingerprint, status
                   FROM trusted_devices WHERE device_id=?""",
                (rotation["device_id"],),
            ).fetchone()
            if (
                policy is None or int(policy["revision"]) != int(rotation["policy_revision"])
                or device is None or device["status"] != "trusted"
                or device["key_fingerprint"] != rotation["old_key_fingerprint"]
            ):
                raise IdentityDeviceKeyRotationError("Device or policy changed during key rotation")
            self._verify_device_session_signature(
                str(device["public_key"]), old_signature, str(rotation["signing_message"])
            )
            self._verify_device_session_signature(
                str(rotation["new_public_key"]), new_signature, str(rotation["signing_message"])
            )
            updated = connection.execute(
                """UPDATE device_key_rotations SET status='proofed', proofed_at=?
                   WHERE rotation_id=? AND status='pending' AND expires_at > ?""",
                (now_stamp, rotation_id, now_stamp),
            )
            if updated.rowcount != 1:
                raise IdentityDeviceKeyRotationError("Device key rotation challenge was already consumed")
        return {"rotation_id": rotation_id, "device_id": str(rotation["device_id"]), "status": "proofed"}

    def commit_device_key_rotation(
        self, device_id: str, rotation_id: str, owner_session_token: str
    ) -> dict[str, Any]:
        """Atomically persist the new key, revoke old-key sessions and require critical-grant reapproval."""
        if not isinstance(rotation_id, str) or not _DEVICE_CHALLENGE_ID_RE.fullmatch(rotation_id):
            raise IdentityDeviceKeyRotationError("Device key rotation is invalid or expired")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            self._require_active_owner_session(connection, owner_session_token, now_stamp)
            owner_session_hash = _token_hash(owner_session_token)
            rotation = connection.execute(
                "SELECT * FROM device_key_rotations WHERE rotation_id=?",
                (rotation_id,),
            ).fetchone()
            if (
                rotation is None or rotation["device_id"] != device_id
                or rotation["status"] != "proofed"
                or rotation["expires_at"] <= now_stamp
                or rotation["owner_session_token_hash"] != owner_session_hash
            ):
                raise IdentityDeviceKeyRotationError("Device key rotation is invalid, expired or not proofed")
            policy = connection.execute(
                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
            ).fetchone()
            device = connection.execute(
                """SELECT status, key_fingerprint FROM trusted_devices WHERE device_id=?""",
                (rotation["device_id"],),
            ).fetchone()
            if (
                policy is None or int(policy["revision"]) != int(rotation["policy_revision"])
                or device is None or device["status"] != "trusted"
                or device["key_fingerprint"] != rotation["old_key_fingerprint"]
            ):
                raise IdentityDeviceKeyRotationError("Device or policy changed before key rotation commit")
            duplicate = connection.execute(
                """SELECT 1 FROM trusted_devices
                   WHERE key_fingerprint=? AND device_id!=?""",
                (rotation["new_key_fingerprint"], rotation["device_id"]),
            ).fetchone()
            if duplicate is not None:
                raise IdentityDeviceKeyRotationError("New Device key is already registered")
            persisted = connection.execute(
                """UPDATE trusted_devices
                   SET public_key=?, key_fingerprint=?, last_seen_at=?
                   WHERE device_id=? AND status='trusted' AND key_fingerprint=?""",
                (
                    rotation["new_public_key"], rotation["new_key_fingerprint"],
                    now_stamp, rotation["device_id"], rotation["old_key_fingerprint"],
                ),
            )
            if persisted.rowcount != 1:
                raise IdentityDeviceKeyRotationError("New Device key could not be persisted")
            old_sessions = connection.execute(
                """SELECT session_id FROM device_sessions
                   WHERE device_id=? AND revoked_at IS NULL""",
                (rotation["device_id"],),
            ).fetchall()
            connection.execute(
                """UPDATE device_sessions SET revoked_at=?
                   WHERE device_id=? AND revoked_at IS NULL""",
                (now_stamp, rotation["device_id"]),
            )
            for session in old_sessions:
                connection.execute(
                    """INSERT INTO device_session_events(
                        event_type, actor, device_id, session_id, occurred_at
                    ) VALUES ('revoked', 'owner', ?, ?, ?)""",
                    (rotation["device_id"], session["session_id"], now_stamp),
                )
            connection.execute(
                """UPDATE device_auth_challenges SET consumed_at=?
                   WHERE device_id=? AND consumed_at IS NULL""",
                (now_stamp, rotation["device_id"]),
            )
            critical_grant = connection.execute(
                """SELECT revoked_at FROM device_operation_grants WHERE device_id=?""",
                (rotation["device_id"],),
            ).fetchone()
            critical_reapproval = critical_grant is not None and critical_grant["revoked_at"] is None
            if critical_reapproval:
                connection.execute(
                    """UPDATE device_operation_grants SET revoked_at=?
                       WHERE device_id=? AND revoked_at IS NULL""",
                    (now_stamp, rotation["device_id"]),
                )
                connection.execute(
                    """INSERT INTO device_operation_grant_events(device_id, action, actor, occurred_at)
                       VALUES (?, 'revoked', 'owner', ?)""",
                    (rotation["device_id"], now_stamp),
                )
            # Shared-read grants are non-critical and remain attached to the same stable Device ID.
            committed = connection.execute(
                """UPDATE device_key_rotations SET status='committed', committed_at=?
                   WHERE rotation_id=? AND status='proofed' AND expires_at > ?""",
                (now_stamp, rotation_id, now_stamp),
            )
            if committed.rowcount != 1:
                raise IdentityDeviceKeyRotationError("Device key rotation commit was not accepted")
            from .audit import AuditJournal
            AuditJournal.append(
                connection,
                event_id=f"identity:device-key-rotation:{rotation_id}:committed",
                event_class="AUTHORITY",
                event_type="device.key_rotated",
                metadata={
                    "actor_type": "OWNER", "device_ref": str(rotation["device_id"]),
                    "action": "device.key.rotate", "outcome": "committed",
                },
                occurred_at=now_stamp,
            )
        return {
            "rotation_id": rotation_id,
            "device_id": str(rotation["device_id"]),
            "status": "committed",
            "key_fingerprint": str(rotation["new_key_fingerprint"]),
            "sessions_revoked": len(old_sessions),
            "critical_grant_reapproval_required": critical_reapproval,
            "shared_read_grant_preserved": True,
        }


    def cancel_device_key_rotation(
        self, device_id: str, rotation_id: str, owner_session_token: str
    ) -> dict[str, Any]:
        """Cancel a pending/proofed rotation without changing the trusted Device key."""
        if not isinstance(rotation_id, str) or not _DEVICE_CHALLENGE_ID_RE.fullmatch(rotation_id):
            raise IdentityDeviceKeyRotationError("Device key rotation is invalid or expired")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            now_stamp = _stamp(_now())
            self._require_active_owner_session(connection, owner_session_token, now_stamp)
            rotation = connection.execute(
                "SELECT * FROM device_key_rotations WHERE rotation_id=? AND device_id=?",
                (rotation_id, device_id),
            ).fetchone()
            if (
                rotation is None
                or rotation["status"] not in {"pending", "proofed"}
                or rotation["expires_at"] <= now_stamp
                or rotation["owner_session_token_hash"] != _token_hash(owner_session_token)
            ):
                raise IdentityDeviceKeyRotationError("Device key rotation cannot be cancelled")
            cancelled = connection.execute(
                """UPDATE device_key_rotations SET status='cancelled', cancelled_at=?
                   WHERE rotation_id=? AND device_id=?
                     AND status IN ('pending', 'proofed') AND expires_at > ?""",
                (now_stamp, rotation_id, device_id, now_stamp),
            )
            if cancelled.rowcount != 1:
                raise IdentityDeviceKeyRotationError("Device key rotation cannot be cancelled")
            from .audit import AuditJournal
            AuditJournal.append(
                connection,
                event_id=f"identity:device-key-rotation:{rotation_id}:cancelled",
                event_class="AUTHORITY",
                event_type="device.key_rotation.cancelled",
                metadata={
                    "actor_type": "OWNER", "device_ref": device_id,
                    "action": "device.key.rotate.cancel", "outcome": "cancelled",
                },
                occurred_at=now_stamp,
            )
        return {"rotation_id": rotation_id, "device_id": device_id, "status": "cancelled"}

    def _consume_device_grant_step_up_proof(
        self,
        connection: sqlite3.Connection,
        *,
        proof: str,
        owner_session_token: str,
        action: str,
        device_id: str,
        occurred_at: str,
    ) -> None:
        """Consume one exact R2 Device-grant proof in the caller's write transaction."""
        if (
            not isinstance(proof, str)
            or not _SESSION_TOKEN_RE.fullmatch(proof)
            or action not in _DEVICE_GRANT_STEP_UP_ACTIONS
        ):
            raise IdentityActionProofInvalidError("Fresh Owner Step-up proof is required")
        policy = connection.execute(
            "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
        ).fetchone()
        if policy is None:
            raise IdentityActionProofInvalidError("Fresh Owner Step-up proof is required")
        consumed = connection.execute(
            """UPDATE device_grant_step_up_proofs SET consumed_at=?
               WHERE proof_hash=? AND owner_session_token_hash=? AND action=?
                 AND device_id=? AND policy_revision=? AND consumed_at IS NULL
                 AND expires_at > ? AND monotonic_created_at <= ?
                 AND monotonic_expires_at > ?""",
            (
                occurred_at, _token_hash(proof), _token_hash(owner_session_token),
                action, device_id, int(policy["revision"]), occurred_at,
                time.monotonic(), time.monotonic(),
            ),
        ).rowcount
        if consumed != 1:
            raise IdentityActionProofInvalidError("Fresh Owner Step-up proof is required")

    def set_device_operations_write(
        self, device_id: str, enabled: bool, owner_session_token: str, proof: str | None = None
    ) -> dict[str, bool]:
        """Grant or revoke the shared task/project write capability for one trusted device."""
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            occurred_at = _stamp()
            self._require_active_owner_session(connection, owner_session_token, occurred_at)
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            if device is None or device["status"] != "trusted":
                raise IdentityError("Device must be trusted before granting operation access")
            self._consume_device_grant_step_up_proof(
                connection, proof=proof, owner_session_token=owner_session_token,
                action="device.operations_write", device_id=device_id, occurred_at=occurred_at,
            )
            current = connection.execute(
                "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                (device_id,),
            ).fetchone()
            is_enabled = current is not None and current["revoked_at"] is None
            if is_enabled == enabled:
                return {"enabled": is_enabled, "sessions_invalidated": False}
            if enabled:
                connection.execute(
                    """INSERT INTO device_operation_grants(device_id, granted_at, revoked_at)
                       VALUES (?, ?, NULL)
                       ON CONFLICT(device_id) DO UPDATE SET granted_at=excluded.granted_at,
                           revoked_at=NULL""",
                    (device_id, occurred_at),
                )
                action = "granted"
            else:
                connection.execute(
                    "UPDATE device_operation_grants SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL",
                    (occurred_at, device_id),
                )
                action = "revoked"
            # A capability change invalidates every active session. The device
            # must prove possession again before receiving its updated scope set.
            invalidated = connection.execute(
                """UPDATE device_sessions SET revoked_at=?
                   WHERE device_id=? AND revoked_at IS NULL AND expires_at > ?""",
                (occurred_at, device_id, occurred_at),
            ).rowcount
            source_event = connection.execute(
                """INSERT INTO device_operation_grant_events(device_id, action, actor, occurred_at)
                   VALUES (?, ?, 'owner', ?)""",
                (device_id, action, occurred_at),
            )
            AuditJournal.append(
                connection, event_id=f"identity:operations-write-{action}:{source_event.lastrowid}",
                event_class="AUTHORITY", event_type=f"device.operations_write.{action}",
                metadata={"actor_type": "OWNER", "device_ref": device_id,
                          "action": f"device.operations_write.{action}",
                          "outcome": "enabled" if enabled else "disabled"},
                occurred_at=occurred_at,
            )
            return {"enabled": enabled, "sessions_invalidated": invalidated > 0}


    def set_device_shared_read(
        self, device_id: str, enabled: bool, owner_session_token: str, proof: str
    ) -> dict[str, bool]:
        """Grant or revoke shared project/task reads for one trusted device."""
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            occurred_at = _stamp()
            self._require_active_owner_session(connection, owner_session_token, occurred_at)
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            if device is None or device["status"] != "trusted":
                raise IdentityError("Device must be trusted before granting shared read access")
            self._consume_device_grant_step_up_proof(
                connection, proof=proof, owner_session_token=owner_session_token,
                action="device.shared_read", device_id=device_id, occurred_at=occurred_at,
            )
            current = connection.execute(
                "SELECT revoked_at FROM device_shared_read_grants WHERE device_id=?",
                (device_id,),
            ).fetchone()
            is_enabled = current is not None and current["revoked_at"] is None
            if is_enabled == enabled:
                return {"enabled": is_enabled, "sessions_invalidated": False}
            if enabled:
                connection.execute(
                    """INSERT INTO device_shared_read_grants(device_id, granted_at, revoked_at)
                       VALUES (?, ?, NULL)
                       ON CONFLICT(device_id) DO UPDATE SET granted_at=excluded.granted_at,
                           revoked_at=NULL""",
                    (device_id, occurred_at),
                )
                action = "granted"
            else:
                connection.execute(
                    "UPDATE device_shared_read_grants SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL",
                    (occurred_at, device_id),
                )
                action = "revoked"
            invalidated = connection.execute(
                """UPDATE device_sessions SET revoked_at=?
                   WHERE device_id=? AND revoked_at IS NULL AND expires_at > ?""",
                (occurred_at, device_id, occurred_at),
            ).rowcount
            source_event = connection.execute(
                """INSERT INTO device_shared_read_grant_events(device_id, action, actor, occurred_at)
                   VALUES (?, ?, 'owner', ?)""",
                (device_id, action, occurred_at),
            )
            AuditJournal.append(
                connection, event_id=f"identity:shared-read-{action}:{source_event.lastrowid}",
                event_class="AUTHORITY", event_type=f"device.shared_read.{action}",
                metadata={"actor_type": "OWNER", "device_ref": device_id,
                          "action": f"device.shared_read.{action}",
                          "outcome": "enabled" if enabled else "disabled"},
                occurred_at=occurred_at,
            )
            return {"enabled": enabled, "sessions_invalidated": invalidated > 0}

    def issue_owner_action_proof(
        self,
        device_id: str,
        owner_session_token: str,
        password: str,
        action: str = "device.revoke",
    ) -> str | None:
        """Verify the owner password without creating or rotating an owner session."""
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        if action != "device.revoke" and action not in _DEVICE_GRANT_STEP_UP_ACTIONS:
            raise IdentityActionProofInvalidError("Owner Step-up action is not supported")
        if not isinstance(owner_session_token, str) or not _SESSION_TOKEN_RE.fullmatch(owner_session_token):
            raise IdentitySessionInvalidError("Owner session is invalid or expired")
        if not isinstance(password, str) or len(password) < 12 or len(password) > 1024:
            return None
        try:
            password.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            return None

        with self.database.connection() as connection:
            credentials = connection.execute(
                "SELECT password_hash, failed_attempts, locked_until "
                "FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        if credentials is None:
            return None

        cooldown_ticket, verification_deadline = _acquire_verification_slot(self.database)
        try:
            valid = self._verify_password(
                credentials["password_hash"],
                password,
                cooldown_ticket,
                verification_deadline,
                self.database,
            )
            failure_count: int | None = None
            lock_until: str | None = None
            transition_started = False
            proof: str | None = None
            try:
                with self.database.connection() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    current = connection.execute(
                        "SELECT password_hash, failed_attempts, locked_until "
                        "FROM owner_credentials WHERE singleton_id=1"
                    ).fetchone()
                    if current is None or current["password_hash"] != credentials["password_hash"]:
                        return None

                    # Expiry, password-change and session checks happen only after
                    # acquiring the writer lock, not at the start of Argon2 work.
                    now = _now()
                    now_stamp = _stamp(now)
                    cooldown_active = bool(
                        current["locked_until"] and current["locked_until"] > now_stamp
                    )
                    if cooldown_active and not valid:
                        _LOGGER.warning(
                            "owner_step_up_locked",
                            extra={
                                "event": "owner_step_up_locked",
                                "failed_attempts": int(current["failed_attempts"]),
                            },
                        )
                        return None

                    self._require_active_owner_session(
                        connection, owner_session_token, now_stamp
                    )
                    device = connection.execute(
                        "SELECT status FROM trusted_devices WHERE device_id=?",
                        (device_id,),
                    ).fetchone()
                    if valid:
                        if device is None or device["status"] != "trusted":
                            raise IdentityError("Device not found or not trusted")
                        connection.execute(
                            """UPDATE owner_credentials SET failed_attempts=0,
                               locked_until=NULL, updated_at=? WHERE singleton_id=1""",
                            (now_stamp,),
                        )
                        session_hash = _token_hash(owner_session_token)
                        proof = secrets.token_urlsafe(32)
                        if action == "device.revoke":
                            # Keep the established device.revoke table and 60-second
                            # proof contract unchanged.
                            connection.execute(
                                """DELETE FROM owner_action_proofs
                                   WHERE proof_hash IN (
                                       SELECT proof_hash FROM owner_action_proofs
                                       WHERE expires_at <= ? OR consumed_at IS NOT NULL
                                       ORDER BY expires_at LIMIT 64
                                   )""",
                                (now_stamp,),
                            )
                            connection.execute(
                                """UPDATE owner_action_proofs SET consumed_at=?
                                   WHERE owner_session_token_hash=? AND action='device.revoke'
                                     AND resource_id=? AND consumed_at IS NULL""",
                                (now_stamp, session_hash, device_id),
                            )
                            connection.execute(
                                """INSERT INTO owner_action_proofs(
                                       proof_hash, owner_session_token_hash, action, resource_id,
                                       created_at, expires_at, consumed_at
                                   ) VALUES (?, ?, 'device.revoke', ?, ?, ?, NULL)""",
                                (
                                    _token_hash(proof), session_hash, device_id, now_stamp,
                                    _stamp(now + timedelta(seconds=60)),
                                ),
                            )
                        else:
                            policy = connection.execute(
                                "SELECT revision FROM policy_revision_state WHERE singleton_id=1"
                            ).fetchone()
                            if policy is None:
                                raise IdentityActionProofInvalidError(
                                    "Owner Step-up policy revision is unavailable"
                                )
                            connection.execute(
                                """DELETE FROM device_grant_step_up_proofs
                                   WHERE proof_hash IN (
                                       SELECT proof_hash FROM device_grant_step_up_proofs
                                       WHERE expires_at <= ? OR consumed_at IS NOT NULL
                                       ORDER BY expires_at LIMIT 64
                                   )""",
                                (now_stamp,),
                            )
                            connection.execute(
                                """UPDATE device_grant_step_up_proofs SET consumed_at=?
                                   WHERE owner_session_token_hash=? AND action=?
                                     AND device_id=? AND consumed_at IS NULL""",
                                (now_stamp, session_hash, action, device_id),
                            )
                            connection.execute(
                                """INSERT INTO device_grant_step_up_proofs(
                                       proof_hash, owner_session_token_hash, action, device_id,
                                       policy_revision, created_at, expires_at,
                                       monotonic_created_at, monotonic_expires_at, consumed_at
                                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)""",
                                (
                                    _token_hash(proof), session_hash, action, device_id,
                                    int(policy["revision"]), now_stamp,
                                    _stamp(now + _DEVICE_GRANT_STEP_UP_LIFETIME),
                                    time.monotonic(),
                                    time.monotonic() + _DEVICE_GRANT_STEP_UP_LIFETIME.total_seconds(),
                                ),
                            )
                    else:
                        previous_failures = int(current["failed_attempts"])
                        if current["locked_until"] and current["locked_until"] <= now_stamp:
                            previous_failures = 0
                        failures = min(previous_failures + 1, 5)
                        lock_until = (
                            _stamp(now + timedelta(minutes=5)) if failures >= 5 else None
                        )
                        if failures >= 5 and lock_until is not None:
                            _begin_cooldown_transition()
                            transition_started = True
                        connection.execute(
                            """UPDATE owner_credentials SET failed_attempts=?, locked_until=?,
                               updated_at=? WHERE singleton_id=1""",
                            (failures, lock_until, now_stamp),
                        )
                        failure_count = failures
            finally:
                if transition_started:
                    _end_cooldown_transition()

            if failure_count is not None:
                _LOGGER.warning(
                    "owner_step_up_failed",
                    extra={
                        "event": "owner_step_up_failed",
                        "failed_attempts": failure_count,
                        "cooldown_started": lock_until is not None,
                    },
                )
            return proof
        finally:
            _AUTH_VERIFY_SLOTS.release()
            if cooldown_ticket is not None:
                _release_cooldown_admission(cooldown_ticket)

    def revoke_device(
        self,
        device_id: str,
        owner_session_token: str,
        proof: str,
    ) -> None:
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        if not isinstance(proof, str) or not _SESSION_TOKEN_RE.fullmatch(proof):
            raise IdentityActionProofInvalidError("Fresh owner authentication is required")
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            # Sample both session and proof expiry after the writer lock is held.
            occurred_at = _stamp(_now())
            self._require_active_owner_session(connection, owner_session_token, occurred_at)
            proof_hash = _token_hash(proof)
            session_hash = _token_hash(owner_session_token)
            proof_row = connection.execute(
                """SELECT expires_at, consumed_at FROM owner_action_proofs
                   WHERE proof_hash=? AND owner_session_token_hash=?
                     AND action='device.revoke' AND resource_id=?""",
                (proof_hash, session_hash, device_id),
            ).fetchone()
            if (
                proof_row is None
                or proof_row["consumed_at"] is not None
                or proof_row["expires_at"] <= occurred_at
            ):
                raise IdentityActionProofInvalidError("Fresh owner authentication is required")
            consumed = connection.execute(
                """UPDATE owner_action_proofs SET consumed_at=?
                   WHERE proof_hash=? AND owner_session_token_hash=?
                     AND action='device.revoke' AND resource_id=?
                     AND consumed_at IS NULL AND expires_at > ?""",
                (occurred_at, proof_hash, session_hash, device_id, occurred_at),
            ).rowcount
            if consumed != 1:
                raise IdentityActionProofInvalidError("Fresh owner authentication is required")

            row = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            if row is None:
                raise IdentityError("Device not found")
            from .notifications import NotificationOutbox

            notification_time = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
            if row["status"] == "revoked":
                # Reconcile any pre-existing obligations even when the Device
                # was revoked before this helper was integrated.
                NotificationOutbox.mark_revoked(
                    connection, device_id=device_id, now=notification_time,
                )
                return

            connection.execute(
                """UPDATE trusted_devices SET status='revoked', revoked_at=?
                   WHERE device_id=? AND status!='revoked'""",
                (occurred_at, device_id),
            )
            revoked_sessions = connection.execute(
                """SELECT session_id FROM device_sessions
                   WHERE device_id=? AND revoked_at IS NULL""",
                (device_id,),
            ).fetchall()
            connection.execute(
                """UPDATE device_sessions SET revoked_at=?
                   WHERE device_id=? AND revoked_at IS NULL""",
                (occurred_at, device_id),
            )
            for session in revoked_sessions:
                connection.execute(
                    """INSERT INTO device_session_events(
                           event_type, actor, device_id, session_id, occurred_at
                       ) VALUES ('revoked', 'owner', ?, ?, ?)""",
                    (device_id, session["session_id"], occurred_at),
                )

            for grants_table, events_table in (
                ("device_operation_grants", "device_operation_grant_events"),
                ("device_shared_read_grants", "device_shared_read_grant_events"),
            ):
                grant = connection.execute(
                    f"SELECT revoked_at FROM {grants_table} WHERE device_id=?",
                    (device_id,),
                ).fetchone()
                if grant is not None and grant["revoked_at"] is None:
                    connection.execute(
                        f"""UPDATE {grants_table} SET revoked_at=?
                            WHERE device_id=? AND revoked_at IS NULL""",
                        (occurred_at, device_id),
                    )
                    connection.execute(
                        f"""INSERT INTO {events_table}(device_id, action, actor, occurred_at)
                            VALUES (?, 'revoked', 'owner', ?)""",
                        (device_id, occurred_at),
                    )

            source_event = connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_revoked', 'owner', ?, ?)""",
                (device_id, occurred_at),
            )
            AuditJournal.append(
                connection, event_id=f"identity:device-revoked:{source_event.lastrowid}",
                event_class="AUTHORITY", event_type="device.revoked",
                metadata={"actor_type": "OWNER", "device_ref": device_id,
                          "action": "device.revoke", "outcome": "revoked"},
                occurred_at=occurred_at,
            )
            # Keep existing obligations bound to the revoked Device terminal;
            # never transfer them to a replacement Device.
            NotificationOutbox.mark_revoked(
                connection, device_id=device_id, now=notification_time,
            )

    def device_events(
        self, device_id: str, owner_session_token: str
    ) -> list[dict[str, Any]]:
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        with self.database.connection() as connection:
            connection.execute("BEGIN")
            self._require_active_owner_session(connection, owner_session_token, _stamp())
            device = connection.execute(
                "SELECT 1 FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            if device is None:
                raise IdentityError("Device not found")
            rows = connection.execute(
                """SELECT event_id, event_type, actor, device_id, occurred_at
                   FROM identity_events WHERE device_id=? ORDER BY event_id""",
                (device_id,),
            ).fetchall()
        return [dict(row) for row in rows]
