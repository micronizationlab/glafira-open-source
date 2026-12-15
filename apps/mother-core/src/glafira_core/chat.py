"""Ciphertext-only chat persistence primitives for Core Lite.

This module deliberately treats encrypted message envelopes as opaque JSON.
Authorization belongs to the Bridge API layer and must be checked before
calling mutating repository methods.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Mapping

from .database import Database

_MAX_ENVELOPE_BYTES = 1_048_576
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class ChatRepositoryError(ValueError):
    """A chat repository operation cannot be completed safely."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _json_bytes(value: Mapping[str, Any]) -> bytes:
    try:
        encoded = json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")
    except (TypeError, ValueError) as exc:
        raise ChatRepositoryError("Encrypted envelope must be JSON serializable") from exc
    if len(encoded) > _MAX_ENVELOPE_BYTES:
        raise ChatRepositoryError("Encrypted envelope exceeds the 1 MiB limit")
    return encoded


def _require_id(value: str, field: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise ChatRepositoryError(f"Invalid {field}")
    return value


def _validate_content(content: Mapping[str, Any]) -> bytes:
    if not isinstance(content, Mapping):
        raise ChatRepositoryError("Encrypted content must be an object")
    expected = {"schema_version", "content_key_id", "algorithm", "nonce", "ciphertext"}
    if set(content) != expected:
        raise ChatRepositoryError("Encrypted content fields do not match Chat Bridge v1")
    if content.get("schema_version") != "1.0" or content.get("algorithm") != "AES_256_GCM":
        raise ChatRepositoryError("Unsupported encrypted content schema or algorithm")
    _require_id(content.get("content_key_id"), "content_key_id")
    nonce, ciphertext = content.get("nonce"), content.get("ciphertext")
    if not isinstance(nonce, str) or not 16 <= len(nonce) <= 64:
        raise ChatRepositoryError("Invalid encrypted content nonce")
    if not isinstance(ciphertext, str) or not 16 <= len(ciphertext) <= 900_000:
        raise ChatRepositoryError("Invalid encrypted content ciphertext")
    return _json_bytes(content)


class ChatRepository:
    """Transactional metadata and opaque-envelope storage over the existing SQLite DB."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def create_conversation(self, *, title: str | None = None) -> dict[str, Any]:
        """Create an empty LOCAL_ONLY aggregate; grants and sync selection are separate."""
        if title is not None and (not isinstance(title, str) or len(title) > 160):
            raise ChatRepositoryError("Conversation title must be at most 160 characters")
        now = _now()
        conversation_id = uuid.uuid4().hex
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """INSERT INTO chat_conversations(
                       conversation_id, title, created_at, updated_at,
                       message_count, next_sequence, sync_state, lifecycle
                   ) VALUES (?, ?, ?, ?, 0, 1, 'LOCAL_ONLY', 'ACTIVE')""",
                (conversation_id, title, now, now),
            )
        return {
            "conversation_id": conversation_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
            "sync_state": "LOCAL_ONLY",
            "lifecycle": "ACTIVE",
        }

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        _require_id(conversation_id, "conversation_id")
        with self.database.connection() as connection:
            row = connection.execute(
                """SELECT conversation_id, title, created_at, updated_at,
                          message_count, sync_state, lifecycle, purge_at
                   FROM chat_conversations WHERE conversation_id=?""",
                (conversation_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def append_encrypted_message(
        self,
        *,
        conversation_id: str,
        message_id: str,
        sender_device_id: str,
        content: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Append an immutable encrypted envelope; caller must authorize chat.send."""
        _require_id(conversation_id, "conversation_id")
        _require_id(message_id, "message_id")
        _require_id(sender_device_id, "sender_device_id")
        envelope = _validate_content(content)
        now = _now()
        with self.database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            conversation = connection.execute(
                """SELECT lifecycle, next_sequence FROM chat_conversations
                   WHERE conversation_id=?""",
                (conversation_id,),
            ).fetchone()
            if conversation is None or conversation["lifecycle"] != "ACTIVE":
                raise ChatRepositoryError("Conversation is unavailable")
            sequence = int(conversation["next_sequence"])
            connection.execute(
                """INSERT INTO chat_messages(
                       message_id, conversation_id, sender_device_id,
                       created_at, sequence, content_json
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                (message_id, conversation_id, sender_device_id, now, sequence, envelope.decode("ascii")),
            )
            connection.execute(
                """UPDATE chat_conversations
                   SET message_count=message_count+1, next_sequence=next_sequence+1, updated_at=?
                   WHERE conversation_id=?""",
                (now, conversation_id),
            )
        return {
            "message_id": message_id,
            "conversation_id": conversation_id,
            "sender_device_id": sender_device_id,
            "created_at": now,
            "sequence": sequence,
            "content": dict(content),
        }

    def list_encrypted_messages(
        self, *, conversation_id: str, after_sequence: int = 0, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Read ciphertext only; caller must authorize chat.read."""
        _require_id(conversation_id, "conversation_id")
        if isinstance(after_sequence, bool) or after_sequence < 0:
            raise ChatRepositoryError("Invalid message cursor")
        if isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ChatRepositoryError("Message page limit must be between 1 and 100")
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT message_id, conversation_id, sender_device_id,
                          created_at, sequence, content_json
                   FROM chat_messages
                   WHERE conversation_id=? AND sequence>?
                   ORDER BY sequence LIMIT ?""",
                (conversation_id, after_sequence, limit),
            ).fetchall()
        return [
            {
                "message_id": row["message_id"],
                "conversation_id": row["conversation_id"],
                "sender_device_id": row["sender_device_id"],
                "created_at": row["created_at"],
                "sequence": row["sequence"],
                "content": json.loads(row["content_json"]),
            }
            for row in rows
        ]
