"""Append-only Core Lite audit journal (SQLite candidate; not production authority)."""
from __future__ import annotations

import json
import sqlite3
import uuid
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
        connection.execute("""CREATE TABLE IF NOT EXISTS audit_security_auditors (
            auditor_ref TEXT PRIMARY KEY, granted_at TEXT NOT NULL, granted_by TEXT NOT NULL,
            revoked_at TEXT, revoked_by TEXT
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
    def _access_event(connection: sqlite3.Connection, *, event_type: str,
                      actor_type: str, actor_ref: str, outcome: str,
                      correlation_ref: str | None = None) -> None:
        AuditJournal.append(
            connection, event_id="audit-access:" + uuid.uuid4().hex,
            event_class="AUTHORITY", event_type=event_type,
            metadata={
                "actor_type": actor_type, "actor_ref": actor_ref,
                "action": event_type, "outcome": outcome,
                **({"correlation_ref": correlation_ref} if correlation_ref else {}),
            },
        )

    @staticmethod
    def grant_security_auditor(connection: sqlite3.Connection, *,
                               actor_type: str, actor_ref: str,
                               auditor_ref: str) -> None:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may grant Security Auditor access")
        if not actor_ref or len(actor_ref) > 128:
            raise ValueError("invalid Owner identity")
        if not auditor_ref or len(auditor_ref) > 128 or auditor_ref == actor_ref:
            raise ValueError("invalid Security Auditor identity")
        AuditJournal.ensure_schema(connection)
        stamp = _now()
        connection.execute(
            """INSERT INTO audit_security_auditors(auditor_ref,granted_at,granted_by,revoked_at,revoked_by)
               VALUES(?,?,?,NULL,NULL)
               ON CONFLICT(auditor_ref) DO UPDATE SET
                 granted_at=excluded.granted_at, granted_by=excluded.granted_by,
                 revoked_at=NULL, revoked_by=NULL""",
            (auditor_ref, stamp, actor_ref),
        )
        AuditJournal._access_event(
            connection, event_type="audit.security_auditor.granted",
            actor_type=actor_type, actor_ref=actor_ref, outcome="success",
            correlation_ref=auditor_ref,
        )

    @staticmethod
    def revoke_security_auditor(connection: sqlite3.Connection, *,
                                actor_type: str, actor_ref: str,
                                auditor_ref: str) -> bool:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may revoke Security Auditor access")
        if not actor_ref or len(actor_ref) > 128:
            raise ValueError("invalid Owner identity")
        if not auditor_ref or len(auditor_ref) > 128:
            raise ValueError("invalid Security Auditor identity")
        AuditJournal.ensure_schema(connection)
        stamp = _now()
        cursor = connection.execute(
            """UPDATE audit_security_auditors SET revoked_at=?, revoked_by=?
               WHERE auditor_ref=? AND revoked_at IS NULL""",
            (stamp, actor_ref, auditor_ref),
        )
        if cursor.rowcount:
            AuditJournal._access_event(
                connection, event_type="audit.security_auditor.revoked",
                actor_type=actor_type, actor_ref=actor_ref, outcome="success",
                correlation_ref=auditor_ref,
            )
        return cursor.rowcount == 1

    @staticmethod
    def read_events(connection: sqlite3.Connection, *, actor_type: str,
                    actor_ref: str, start: str, end: str,
                    event_classes: tuple[str, ...] = ("SECURITY", "AUTHORITY", "OPERATION", "DELIVERY"),
                    limit: int = 500) -> list[dict[str, Any]]:
        if actor_type not in {"OWNER", "SECURITY_AUDITOR"}:
            raise PermissionError("audit read access is restricted to Owner and Security Auditor")
        if not actor_ref or len(actor_ref) > 128:
            raise ValueError("invalid audit reader identity")
        if not 1 <= limit <= 1000:
            raise ValueError("audit read limit must be between 1 and 1000")
        allowed = {"SECURITY", "AUTHORITY", "OPERATION", "DELIVERY"}
        if not event_classes or len(set(event_classes)) != len(event_classes) or set(event_classes) - allowed:
            raise ValueError("invalid audit event class filter")
        try:
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        except (AttributeError, ValueError) as exc:
            raise ValueError("audit range must use ISO-8601 timestamps with explicit offsets") from exc
        if (start_dt.tzinfo is None or end_dt.tzinfo is None
                or start_dt.utcoffset() is None or end_dt.utcoffset() is None
                or start_dt >= end_dt):
            raise ValueError("audit range must be timezone-aware and increasing")
        start_stamp = start_dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        end_stamp = end_dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        AuditJournal.ensure_schema(connection)
        if actor_type == "SECURITY_AUDITOR":
            grant = connection.execute(
                """SELECT 1 FROM audit_security_auditors
                   WHERE auditor_ref=? AND revoked_at IS NULL""", (actor_ref,)
            ).fetchone()
            if grant is None:
                raise PermissionError("Security Auditor grant is missing or revoked")
        placeholders = ",".join("?" for _ in event_classes)
        rows = connection.execute(
            f"""SELECT event_id,event_class,event_type,occurred_at,retention_until,
                       metadata_json,policy_revision
                FROM audit_events
                WHERE occurred_at>=? AND occurred_at<? AND event_class IN ({placeholders})
                ORDER BY occurred_at,event_id LIMIT ?""",
            (start_stamp, end_stamp, *event_classes, limit),
        ).fetchall()
        result = [{
            "event_id": row["event_id"], "event_class": row["event_class"],
            "event_type": row["event_type"], "occurred_at": row["occurred_at"],
            "retention_until": row["retention_until"],
            "metadata": json.loads(row["metadata_json"]),
            "policy_revision": row["policy_revision"],
        } for row in rows]
        AuditJournal._access_event(
            connection, event_type="audit.records.read",
            actor_type=actor_type, actor_ref=actor_ref, outcome="success",
            correlation_ref=f"classes:{','.join(event_classes)}",
        )
        return result

    @staticmethod
    def export_redacted(connection: sqlite3.Connection, *, actor_type: str,
                        actor_ref: str, start: str, end: str,
                        event_classes: tuple[str, ...],
                        limit: int = 500) -> str:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may export audit records")
        events = AuditJournal.read_events(
            connection, actor_type=actor_type, actor_ref=actor_ref,
            start=start, end=end, event_classes=event_classes, limit=limit,
        )
        redacted = []
        for event in events:
            metadata = event["metadata"]
            safe_metadata = {
                key: ("[REDACTED]" if key in {
                    "actor_ref", "device_ref", "session_ref", "correlation_ref"
                } else value)
                for key, value in metadata.items()
                if key in _ALLOWED_FIELDS
            }
            redacted.append({
                "event_id": event["event_id"], "event_class": event["event_class"],
                "event_type": event["event_type"], "occurred_at": event["occurred_at"],
                "retention_until": event["retention_until"],
                "policy_revision": event["policy_revision"], "metadata": safe_metadata,
            })
        AuditJournal._access_event(
            connection, event_type="audit.records.exported",
            actor_type=actor_type, actor_ref=actor_ref, outcome="success",
            correlation_ref=f"count:{len(redacted)}",
        )
        return json.dumps(redacted, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def purge_expired(connection: sqlite3.Connection, *, now: str | None = None) -> int:
        stamp = now or _now()
        # The append-only trigger is deliberately authoritative: retention purge is
        # not enabled until a separately reviewed, audited purge capability exists.
        held = connection.execute("SELECT 1 FROM audit_legal_holds WHERE released_at IS NULL LIMIT 1").fetchone()
        if held:
            return 0
        return 0
