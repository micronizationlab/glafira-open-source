"""Append-only Core Lite audit journal (SQLite candidate; not production authority)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

RETENTION_DAYS = {"SECURITY": 365, "OPERATION": 365, "DELIVERY": 90}
AUTHORITY_RETENTION_YEARS = 7
_ALLOWED_FIELDS = {"actor_type", "actor_ref", "device_ref", "session_ref", "action", "outcome", "reason_code", "correlation_ref", "policy_revision"}
_FORBIDDEN_PARTS = ("password", "secret", "token", "private", "recovery", "proof", "challenge", "prompt", "message", "payload", "exception")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _safe_metadata(metadata: Mapping[str, Any]) -> str:
    if not isinstance(metadata, Mapping) or set(metadata) - _ALLOWED_FIELDS:
        raise ValueError("audit metadata contains fields outside the explicit allowlist")
    for key, value in metadata.items():
        lowered = key.lower()
        if any(part in lowered for part in _FORBIDDEN_PARTS):
            raise ValueError("sensitive audit metadata is forbidden")
        if not isinstance(value, (str, int, bool)) and value is not None:
            raise ValueError("audit metadata values must be scalar")
        if isinstance(value, str) and len(value) > 256:
            raise ValueError("audit metadata value exceeds 256 characters")
    return json.dumps(dict(metadata), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class AuditJournal:
    """Durable append-only writer. Call append(connection, ...) inside the caller's transaction."""

    def __init__(self, database):
        self.database = database

    @staticmethod
    def ensure_schema(connection: sqlite3.Connection) -> None:
        connection.execute("""CREATE TABLE IF NOT EXISTS audit_events (
            event_id TEXT PRIMARY KEY, event_class TEXT NOT NULL CHECK(event_class IN ('SECURITY','AUTHORITY','OPERATION','DELIVERY')),
            event_type TEXT NOT NULL, occurred_at TEXT NOT NULL, retention_until TEXT NOT NULL,
            metadata_json TEXT NOT NULL, policy_revision INTEGER NOT NULL CHECK(policy_revision >= 1)
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS audit_legal_holds (
            hold_id TEXT PRIMARY KEY, selector_json TEXT NOT NULL, created_at TEXT NOT NULL,
            released_at TEXT, created_by TEXT NOT NULL, released_by TEXT
        )""")
        connection.execute("""CREATE TRIGGER IF NOT EXISTS audit_events_no_update
            BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END""")
        connection.execute("""CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
            BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END""")

    def initialize(self) -> None:
        with self.database.connection() as connection:
            self.ensure_schema(connection)

    @staticmethod
    def append(connection: sqlite3.Connection, *, event_id: str, event_class: str,
               event_type: str, metadata: Mapping[str, Any], policy_revision: int = 1,
               occurred_at: str | None = None) -> None:
        if event_class not in {*RETENTION_DAYS, "AUTHORITY"}:
            raise ValueError("unknown audit event class")
        if not event_id or len(event_id) > 128 or not event_type or len(event_type) > 96:
            raise ValueError("invalid audit event identity or type")
        if isinstance(policy_revision, bool) or not isinstance(policy_revision, int) or policy_revision < 1:
            raise ValueError("policy_revision must be a positive integer")
        stamp = occurred_at or _now()
        try:
            supplied = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if supplied.tzinfo is None or supplied.utcoffset() is None:
                raise ValueError("occurred_at must include an explicit UTC offset")
            parsed = supplied.astimezone(timezone.utc)
        except ValueError as exc:
            raise ValueError("occurred_at must be an ISO-8601 timestamp with an explicit UTC offset") from exc
        # Persist one canonical UTC representation, not the caller's local offset.
        stamp = parsed.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if event_class == "AUTHORITY":
            try:
                retained_until = parsed.replace(year=parsed.year + AUTHORITY_RETENTION_YEARS)
            except ValueError:  # February 29 into a non-leap target year.
                retained_until = parsed.replace(year=parsed.year + AUTHORITY_RETENTION_YEARS, day=28)
        else:
            retained_until = parsed + timedelta(days=RETENTION_DAYS[event_class])
        deadline = retained_until.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        AuditJournal.ensure_schema(connection)
        connection.execute(
            """INSERT INTO audit_events(event_id,event_class,event_type,occurred_at,retention_until,metadata_json,policy_revision)
               VALUES(?,?,?,?,?,?,?)""",
            (event_id, event_class, event_type, stamp, deadline, _safe_metadata(metadata), policy_revision),
        )

    @staticmethod
    def place_legal_hold(connection: sqlite3.Connection, *, hold_id: str, selector: Mapping[str, Any],
                         actor_type: str, actor_ref: str) -> None:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may place an audit legal hold")
        if not selector or set(selector) - {"event_class", "event_id", "from", "to"}:
            raise ValueError("legal hold selector must be bounded")
        AuditJournal.ensure_schema(connection)
        connection.execute("INSERT INTO audit_legal_holds VALUES(?,?,?,?,?,?)",
                           (hold_id, json.dumps(dict(selector), sort_keys=True), _now(), None, actor_ref, None))
        AuditJournal.append(connection, event_id=f"hold:{hold_id}", event_class="AUTHORITY",
                            event_type="audit.legal_hold.placed",
                            metadata={"actor_type": actor_type, "actor_ref": actor_ref, "action": "legal_hold.place"})

    @staticmethod
    def purge_expired(connection: sqlite3.Connection, *, now: str | None = None) -> int:
        stamp = now or _now()
        # The append-only trigger is deliberately authoritative: retention purge is
        # not enabled until a separately reviewed, audited purge capability exists.
        held = connection.execute("SELECT 1 FROM audit_legal_holds WHERE released_at IS NULL LIMIT 1").fetchone()
        if held:
            return 0
        return 0
