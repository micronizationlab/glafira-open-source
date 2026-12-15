"""Contract-bound ciphertext-only Chat Bridge runtime (Core Lite)."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response

from .identity import IdentityStore
from .chat import ChatRepositoryError, _validate_content

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_KEY = re.compile(r"^[A-Za-z0-9._~-]{16,128}$")


def _stamp(value: datetime | None = None) -> str:
    return (value or datetime.now(timezone.utc)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _cursor_encode(device_id: str, conversation_id: str, sequence: int) -> str:
    raw = json.dumps([device_id, conversation_id, sequence], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _cursor_decode(cursor: str | None, device_id: str, conversation_id: str) -> int:
    if cursor is None:
        return 0
    if not isinstance(cursor, str) or len(cursor) > 512:
        raise HTTPException(400, "Malformed chat cursor")
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        value = json.loads(raw)
        if (not isinstance(value, list) or len(value) != 3
                or value[0] != device_id or value[1] != conversation_id
                or isinstance(value[2], bool) or not isinstance(value[2], int)
                or value[2] < 0):
            raise ValueError
        return value[2]
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(400, "Malformed or conversation-mismatched chat cursor") from None


def _session_and_grant(connection: sqlite3.Connection, token: str | None,
                       conversation_id: str, scope: str) -> dict:
    session = IdentityStore.__new__(IdentityStore)
    # Use the same Database instance bound by the caller; the connection-scoped
    # validator keeps session and conversation grant in one SQLite snapshot.
    store = getattr(connection, "_glafira_identity_store", None)
    if store is None:
        raise HTTPException(401, "Trusted device session missing, expired or revoked")
    current = store.get_device_session_in_connection(connection, token or "")
    if current is None:
        raise HTTPException(401, "Trusted device session missing, expired or revoked")
    grant = connection.execute(
        """SELECT 1 FROM chat_permissions
           WHERE device_id=? AND conversation_id=? AND revoked_at IS NULL
             AND expires_at>? AND EXISTS (
               SELECT 1 FROM json_each(chat_permissions.scopes_json) s WHERE s.value=?
             ) LIMIT 1""",
        (current["device_id"], conversation_id, _stamp(), scope),
    ).fetchone()
    if grant is None:
        raise HTTPException(403, f"No {scope} grant for this device and conversation")
    return current


def create_chat_router() -> APIRouter:
    router = APIRouter()

    @router.get("/bridge/v1/chat/conversations/{conversation_id}/messages")
    async def list_messages(
        request: Request, response: Response, conversation_id: str,
        authorization: str | None = Header(default=None),
        cursor: str | None = Query(default=None, max_length=512),
        limit: int = Query(default=50, ge=1, le=100),
    ):
        if not _ID.fullmatch(conversation_id):
            raise HTTPException(404, "Conversation not found")
        database = request.app.state.database
        store = IdentityStore(database)
        token = (authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else "")
        with database.connection() as connection:
            connection.execute("BEGIN")
            session = store.get_device_session_in_connection(connection, token)
            if session is None:
                raise HTTPException(401, "Trusted device session missing, expired or revoked")
            grant = connection.execute(
                """SELECT 1 FROM chat_permissions
                   WHERE device_id=? AND conversation_id=? AND revoked_at IS NULL
                     AND expires_at>? AND EXISTS (
                       SELECT 1 FROM json_each(chat_permissions.scopes_json) s WHERE s.value='chat.read'
                     ) LIMIT 1""",
                (session["device_id"], conversation_id, _stamp()),
            ).fetchone()
            if grant is None:
                exists = connection.execute(
                    "SELECT 1 FROM chat_conversations WHERE conversation_id=? AND lifecycle='ACTIVE'",
                    (conversation_id,),
                ).fetchone()
                raise HTTPException(403 if exists else 404, "Chat is not visible to this device")
            after = _cursor_decode(cursor, session["device_id"], conversation_id)
            rows = connection.execute(
                """SELECT message_id, conversation_id, sender_device_id, created_at, sequence, content_json
                   FROM chat_messages WHERE conversation_id=? AND sequence>?
                   ORDER BY sequence LIMIT ?""",
                (conversation_id, after, limit + 1),
            ).fetchall()
        complete = len(rows) <= limit
        page = rows[:limit]
        items = [{"message_id": r["message_id"], "conversation_id": r["conversation_id"],
                  "sender_device_id": r["sender_device_id"], "created_at": r["created_at"],
                  "sequence": r["sequence"], "content": json.loads(r["content_json"])} for r in page]
        next_cursor = None if complete or not page else _cursor_encode(
            session["device_id"], conversation_id, int(page[-1]["sequence"])
        )
        response.headers["Cache-Control"] = "no-store"
        return {"items": items, "next_cursor": next_cursor, "complete": complete}

    @router.post("/bridge/v1/chat/conversations/{conversation_id}/messages", status_code=202)
    async def submit_message(
        request: Request, response: Response, conversation_id: str,
        payload: dict,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ):
        if not _ID.fullmatch(conversation_id):
            raise HTTPException(404, "Conversation not found")
        if not isinstance(idempotency_key, str) or not _KEY.fullmatch(idempotency_key):
            raise HTTPException(400, "A valid Idempotency-Key is required")
        if not isinstance(payload, dict) or set(payload) != {
            "schema_version", "message_id", "sender_device_id", "content"
        } or payload.get("schema_version") != "1.0":
            raise HTTPException(400, "Invalid encrypted message submission")
        for field in ("message_id", "sender_device_id"):
            if not isinstance(payload.get(field), str) or not _ID.fullmatch(payload[field]):
                raise HTTPException(400, f"Invalid {field}")
        try:
            _validate_content(payload["content"])
        except (ChatRepositoryError, TypeError):
            raise HTTPException(422, "Unsupported or invalid encrypted content") from None

        database = request.app.state.database
        store = IdentityStore(database)
        token = (authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else "")
        fingerprint_payload = json.dumps(
            {"conversation_id": conversation_id, "submission": payload},
            ensure_ascii=True, sort_keys=True, separators=(",", ":"),
        ).encode()
        fingerprint = hashlib.sha256(fingerprint_payload).hexdigest()
        now = datetime.now(timezone.utc)
        now_s = _stamp(now)
        expires = _stamp(now + timedelta(days=90))
        with database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            session = store.get_device_session_in_connection(connection, token)
            if session is None:
                raise HTTPException(401, "Trusted device session missing, expired or revoked")
            if payload["sender_device_id"] != session["device_id"]:
                raise HTTPException(403, "Sender device does not match authenticated session")
            conversation = connection.execute(
                "SELECT lifecycle FROM chat_conversations WHERE conversation_id=?",
                (conversation_id,),
            ).fetchone()
            if conversation is None:
                raise HTTPException(404, "Conversation not found")
            if conversation["lifecycle"] != "ACTIVE":
                raise HTTPException(410, "Conversation is not active")
            grant = connection.execute(
                """SELECT 1 FROM chat_permissions
                   WHERE device_id=? AND conversation_id=? AND revoked_at IS NULL
                     AND expires_at>? AND EXISTS (
                       SELECT 1 FROM json_each(chat_permissions.scopes_json) s WHERE s.value='chat.send'
                     ) LIMIT 1""",
                (session["device_id"], conversation_id, now_s),
            ).fetchone()
            if grant is None:
                raise HTTPException(403, "No chat.send grant for this device and conversation")
            prior = connection.execute(
                """SELECT request_fingerprint, response_json FROM chat_operations
                   WHERE owner_scope_id=? AND idempotency_key=?""",
                (session["owner_scope_id"], idempotency_key),
            ).fetchone()
            if prior is not None:
                if prior["request_fingerprint"] != fingerprint:
                    raise HTTPException(409, "Idempotency key was reused with a different request")
                receipt = json.loads(prior["response_json"])
                response.headers["Cache-Control"] = "no-store"
                return receipt
            next_row = connection.execute(
                "SELECT next_sequence FROM chat_conversations WHERE conversation_id=?",
                (conversation_id,),
            ).fetchone()
            sequence = int(next_row["next_sequence"])
            operation_id = uuid.uuid4().hex
            connection.execute(
                """INSERT INTO chat_messages(message_id,conversation_id,sender_device_id,created_at,sequence,content_json)
                   VALUES(?,?,?,?,?,?)""",
                (payload["message_id"], conversation_id, session["device_id"], now_s,
                 sequence, json.dumps(payload["content"], ensure_ascii=True, sort_keys=True, separators=(",", ":"))),
            )
            connection.execute(
                """UPDATE chat_conversations SET message_count=message_count+1,
                   next_sequence=next_sequence+1, updated_at=? WHERE conversation_id=?""",
                (now_s, conversation_id),
            )
            receipt = {
                "operation_id": operation_id, "idempotency_key": idempotency_key,
                "request_fingerprint": fingerprint, "state": "COMMITTED",
                "created_at": now_s, "acknowledged_at": None,
            }
            connection.execute(
                """INSERT INTO chat_operations(
                   operation_id,idempotency_key,request_fingerprint,owner_scope_id,device_id,
                   session_id,conversation_id,operation_type,state,created_at,expires_at,response_json
                   ) VALUES(?,?,?,?,?,?,?,'MESSAGE_SUBMIT','COMMITTED',?,?,?)""",
                (operation_id, idempotency_key, fingerprint, session["owner_scope_id"],
                 session["device_id"], session["session_id"], conversation_id,
                 now_s, expires, json.dumps(receipt, separators=(",", ":"), sort_keys=True)),
            )
            connection.execute(
                """INSERT INTO chat_changes(conversation_id,change_type,entity_id,payload_json,created_at)
                   VALUES(?,'MESSAGE_CREATED',?,?,?)""",
                (conversation_id, payload["message_id"], json.dumps({"sequence": sequence}), now_s),
            )
        response.headers["Cache-Control"] = "no-store"
        return receipt

    return router
