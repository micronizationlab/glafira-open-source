"""Owner authentication and trusted-device enrollment for the local Core.

The module deliberately separates device enrollment from device session issuance.
A device is not trusted until the owner explicitly approves its signed claim.
"""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .database import Database

_PASSWORDS = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16,
    type=Type.ID,
)
_SESSION_LIFETIME = timedelta(hours=12)
_PAIRING_LIFETIME = timedelta(minutes=5)
_DEVICE_AUTH_CHALLENGE_LIFETIME = timedelta(minutes=2)
_DEVICE_SESSION_LIFETIME = timedelta(hours=1)
_DEVICE_CHALLENGE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,80}$")
_DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,80}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime | None = None) -> str:
    return (value or _now()).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class IdentityError(Exception):
    """Expected identity-domain failure."""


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

    def setup_owner(self, password: str) -> None:
        self._validate_password(password)
        encoded = _PASSWORDS.hash(password)
        now = _stamp()
        try:
            with self.database.connection() as connection:
                connection.execute(
                    """INSERT INTO owner_credentials
                       (singleton_id, password_hash, created_at, updated_at)
                       VALUES (1, ?, ?, ?)""",
                    (encoded, now, now),
                )
        except Exception as error:
            # Do not leak SQLite details or credential material to API callers.
            if self.owner_exists():
                raise IdentityError("Owner credentials are already initialized") from error
            raise

    def authenticate(self, password: str) -> str | None:
        if not isinstance(password, str) or len(password) > 1024:
            return None
        try:
            password.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            return None
        now = _now()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT password_hash, failed_attempts, locked_until "
                "FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
            if row is None:
                return None
            if row["locked_until"] and row["locked_until"] > _stamp(now):
                return None
            try:
                valid = _PASSWORDS.verify(row["password_hash"], password)
            except (VerifyMismatchError, VerificationError, InvalidHashError):
                valid = False
            if not valid:
                failures = int(row["failed_attempts"]) + 1
                lock_until = _stamp(now + timedelta(minutes=5)) if failures >= 5 else None
                connection.execute(
                    """UPDATE owner_credentials SET failed_attempts=?, locked_until=?,
                       updated_at=? WHERE singleton_id=1""",
                    (0 if lock_until else failures, lock_until, _stamp(now)),
                )
                return None
            connection.execute(
                """UPDATE owner_credentials SET failed_attempts=0, locked_until=NULL,
                   updated_at=? WHERE singleton_id=1""",
                (_stamp(now),),
            )
        token = secrets.token_urlsafe(32)
        with self.database.connection() as connection:
            connection.execute(
                "INSERT INTO auth_sessions(session_id, token_hash, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (secrets.token_urlsafe(18), _token_hash(token), _stamp(now),
                 _stamp(now + _SESSION_LIFETIME)),
            )
        return token

    def session_is_valid(self, token: str) -> bool:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,128}", token):
            return False
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT expires_at, revoked_at FROM auth_sessions
                   WHERE token_hash=?""",
                (_token_hash(token),),
            ).fetchone()
        return bool(row and row["revoked_at"] is None and row["expires_at"] > _stamp())

    def revoke_session(self, token: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE auth_sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
                (_stamp(), _token_hash(token)),
            )

    def start_pairing(self) -> dict[str, str]:
        code = secrets.token_urlsafe(32)
        challenge = secrets.token_urlsafe(32)
        now = _now()
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO pairing_codes(code_hash, challenge, created_at, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (_token_hash(code), challenge, _stamp(now), _stamp(now + _PAIRING_LIFETIME)),
            )
        return {"pairing_code": code, "challenge": challenge,
                "expires_at": _stamp(now + _PAIRING_LIFETIME)}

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
        with self.database.connection() as connection:
            # Serialize one-time code consumption so two concurrent claims cannot both win.
            connection.execute("BEGIN IMMEDIATE")
            pairing = connection.execute(
                """SELECT challenge, expires_at, consumed_at FROM pairing_codes
                   WHERE code_hash=?""",
                (_token_hash(pairing_code),),
            ).fetchone()
            if (pairing is None or pairing["consumed_at"] is not None
                    or pairing["expires_at"] <= _stamp()):
                raise IdentityError("Pairing code is invalid or expired")
            try:
                key.verify(signature_bytes, pairing["challenge"].encode("utf-8"))
            except InvalidSignature as error:
                raise IdentityError("Device proof of possession failed") from error
            fingerprint = hashlib.sha256(key_bytes).hexdigest()
            if connection.execute(
                "SELECT 1 FROM trusted_devices WHERE key_fingerprint=?", (fingerprint,)
            ).fetchone() is not None:
                raise IdentityError("This device key is already registered")
            device_id = secrets.token_urlsafe(18)
            consumed = connection.execute(
                """UPDATE pairing_codes SET consumed_at=? WHERE code_hash=?
                   AND consumed_at IS NULL""",
                (_stamp(), _token_hash(pairing_code)),
            )
            if consumed.rowcount != 1:
                raise IdentityError("Pairing code is invalid or expired")
            connection.execute(
                """INSERT INTO trusted_devices
                   (device_id, device_name, public_key, key_fingerprint, status, created_at)
                   VALUES (?, ?, ?, ?, 'pending', ?)""",
                (device_id, device_name.strip(), base64.b64encode(key_bytes).decode("ascii"),
                 fingerprint, _stamp()),
            )
            connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_claimed', 'device', ?, ?)""",
                (device_id, _stamp()),
            )
        return {"device_id": device_id, "status": "pending", "key_fingerprint": fingerprint}

    def list_devices(self) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT device_id, device_name, key_fingerprint, status, created_at,
                          approved_at, revoked_at, last_seen_at
                   FROM trusted_devices ORDER BY created_at"""
            ).fetchall()
        return [dict(row) for row in rows]

    def approve_device(self, device_id: str) -> None:
        if not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        with self.database.connection() as connection:
            cursor = connection.execute(
                """UPDATE trusted_devices SET status='trusted', approved_at=?
                   WHERE device_id=? AND status='pending'""",
                (_stamp(), device_id),
            )
            if cursor.rowcount != 1:
                raise IdentityError("Device not found or not pending")
            connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_approved', 'owner', ?, ?)""",
                (device_id, _stamp()),
            )

    def revoke_device(self, device_id: str) -> None:
        if not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        with self.database.connection() as connection:
            cursor = connection.execute(
                """UPDATE trusted_devices SET status='revoked', revoked_at=?
                   WHERE device_id=? AND status!='revoked'""",
                (_stamp(), device_id),
            )
            if cursor.rowcount != 1:
                raise IdentityError("Device not found")
            connection.execute(
                "UPDATE device_sessions SET revoked_at=? "
                "WHERE device_id=? AND revoked_at IS NULL",
                (_stamp(), device_id),
            )
            connection.execute(
                "UPDATE device_auth_challenges SET consumed_at=? "
                "WHERE device_id=? AND consumed_at IS NULL",
                (_stamp(), device_id),
            )
            connection.execute(
                """INSERT INTO identity_events(event_type, actor, device_id, occurred_at)
                   VALUES ('device_revoked', 'owner', ?, ?)""",
                (device_id, _stamp()),
            )

    def device_events(self, device_id: str) -> list[dict[str, Any]]:
        if not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Device not found")
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT event_id, event_type, actor, device_id, occurred_at
                   FROM identity_events WHERE device_id=? ORDER BY event_id""",
                (device_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def device_signing_payload(device_id: str, challenge_id: str, nonce: str) -> bytes:
        """Return the versioned, purpose-bound bytes a device must sign."""
        message = "GLAFIRA-DEVICE-SESSION-V1\n" + f"{device_id}\n{challenge_id}\n{nonce}"
        return message.encode("utf-8")

    def start_device_auth(self, device_id: str) -> dict[str, str]:
        if not isinstance(device_id, str) or not _DEVICE_ID_RE.fullmatch(device_id):
            raise IdentityError("Trusted device not found")
        now = _now()
        challenge_id = secrets.token_urlsafe(18)
        nonce = secrets.token_urlsafe(32)
        expires_at = _stamp(now + _DEVICE_AUTH_CHALLENGE_LIFETIME)
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            device = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?",
                (device_id,),
            ).fetchone()
            if device is None or device["status"] != "trusted":
                raise IdentityError("Trusted device not found")
            connection.execute(
                """INSERT INTO device_auth_challenges
                   (challenge_id, device_id, nonce, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (challenge_id, device_id, nonce, _stamp(now), expires_at),
            )
        payload = self.device_signing_payload(device_id, challenge_id, nonce)
        return {
            "device_id": device_id,
            "challenge_id": challenge_id,
            "nonce": nonce,
            "signing_payload": base64.b64encode(payload).decode("ascii"),
            "expires_at": expires_at,
        }

    def exchange_device_auth(self, *, device_id: str, challenge_id: str, signature: str) -> str:
        if (
            not isinstance(device_id, str)
            or not _DEVICE_ID_RE.fullmatch(device_id)
            or not isinstance(challenge_id, str)
            or not _DEVICE_CHALLENGE_ID_RE.fullmatch(challenge_id)
        ):
            raise IdentityError("Device authentication challenge is invalid or expired")
        try:
            signature_bytes = base64.b64decode(signature, validate=True)
        except (ValueError, TypeError) as error:
            raise ValueError("Device signature encoding is invalid") from error
        now = _now()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT c.nonce, c.expires_at, c.consumed_at, d.public_key, d.status
                   FROM device_auth_challenges AS c
                   JOIN trusted_devices AS d ON d.device_id=c.device_id
                   WHERE c.challenge_id=? AND c.device_id=?""",
                (challenge_id, device_id),
            ).fetchone()
            if (
                row is None
                or row["status"] != "trusted"
                or row["consumed_at"] is not None
                or row["expires_at"] <= _stamp(now)
            ):
                raise IdentityError("Device authentication challenge is invalid or expired")
            try:
                public_key_bytes = base64.b64decode(row["public_key"], validate=True)
                public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
                payload = self.device_signing_payload(device_id, challenge_id, row["nonce"])
                public_key.verify(signature_bytes, payload)
            except (ValueError, TypeError, InvalidSignature) as error:
                raise IdentityError("Device authentication proof failed") from error
            consumed = connection.execute(
                "UPDATE device_auth_challenges SET consumed_at=? "
                "WHERE challenge_id=? AND consumed_at IS NULL",
                (_stamp(now), challenge_id),
            )
            if consumed.rowcount != 1:
                raise IdentityError("Device authentication challenge is invalid or expired")
            token = secrets.token_urlsafe(32)
            connection.execute(
                """INSERT INTO device_sessions
                   (session_id, device_id, token_hash, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    secrets.token_urlsafe(18),
                    device_id,
                    _token_hash(token),
                    _stamp(now),
                    _stamp(now + _DEVICE_SESSION_LIFETIME),
                ),
            )
            connection.execute(
                "UPDATE trusted_devices SET last_seen_at=? WHERE device_id=?",
                (_stamp(now), device_id),
            )
        return token

    def device_session_is_valid(self, token: str) -> bool:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,128}", token):
            return False
        with self.database.connection() as connection:
            row = connection.execute("""SELECT s.expires_at, s.revoked_at, d.status
                FROM device_sessions AS s JOIN trusted_devices AS d ON d.device_id=s.device_id
                WHERE s.token_hash=?""", (_token_hash(token),)).fetchone()
        return bool(
            row
            and row["revoked_at"] is None
            and row["status"] == "trusted"
            and row["expires_at"] > _stamp()
        )

    def device_session_info(self, token: str) -> dict[str, str] | None:
        if not self.device_session_is_valid(token):
            return None
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT d.device_id, d.device_name, d.key_fingerprint, s.expires_at
                   FROM device_sessions AS s
                   JOIN trusted_devices AS d ON d.device_id=s.device_id
                   WHERE s.token_hash=? AND s.revoked_at IS NULL
                     AND d.status='trusted' AND s.expires_at>?""",
                (_token_hash(token), _stamp()),
            ).fetchone()
            if row is None:
                return None
            connection.execute(
                "UPDATE device_sessions SET last_used_at=? WHERE token_hash=?",
                (_stamp(), _token_hash(token)),
            )
        return dict(row)

    def revoke_device_session(self, token: str) -> None:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,128}", token):
            return
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE device_sessions SET revoked_at=? "
                "WHERE token_hash=? AND revoked_at IS NULL",
                (_stamp(), _token_hash(token)),
            )

