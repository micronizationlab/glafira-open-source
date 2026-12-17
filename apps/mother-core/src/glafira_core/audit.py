"""Append-only Core Lite audit journal (SQLite candidate; not production authority)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

RETENTION_DAYS = {"SECURITY": 365, "OPERATION": 365, "DELIVERY": 90}
AUTHORITY_RETENTION_YEARS = 7
_ALLOWED_FIELDS = {
    "actor_type", "actor_ref", "device_ref", "session_ref", "action",
    "outcome", "reason_code", "correlation_ref", "policy_revision",
    "operation_id", "prior_generation", "target_generation", "request_fingerprint",
}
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
    def _validate_hold_selector(selector: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(selector, Mapping) or not selector:
            raise ValueError("legal hold selector must be a non-empty object")
        allowed = {"event_class", "event_id", "from", "to", "opaque_ref"}
        if set(selector) - allowed:
            raise ValueError("legal hold selector contains unsupported fields")
        normalized: dict[str, Any] = {}
        if "event_class" in selector:
            event_class = selector["event_class"]
            if not isinstance(event_class, str) or event_class not in {*RETENTION_DAYS, "AUTHORITY"}:
                raise ValueError("legal hold event_class is invalid")
            normalized["event_class"] = event_class
        if "event_id" in selector:
            event_id = selector["event_id"]
            if not isinstance(event_id, str) or not event_id or len(event_id) > 128:
                raise ValueError("legal hold event_id must be a bounded opaque string")
            normalized["event_id"] = event_id
        if ("from" in selector) != ("to" in selector):
            raise ValueError("legal hold time range requires both from and to")
        if "from" in selector:
            parsed_range = []
            for key in ("from", "to"):
                value = selector[key]
                if not isinstance(value, str):
                    raise ValueError("legal hold range timestamps must be strings")
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise ValueError("legal hold range timestamps must be ISO-8601") from exc
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ValueError("legal hold range timestamps must be timezone-aware")
                parsed_range.append(parsed.astimezone(timezone.utc))
            if parsed_range[0] >= parsed_range[1]:
                raise ValueError("legal hold range must satisfy from < to")
            normalized["from"] = parsed_range[0].isoformat(timespec="milliseconds").replace("+00:00", "Z")
            normalized["to"] = parsed_range[1].isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if "opaque_ref" in selector:
            opaque = selector["opaque_ref"]
            fields = {"actor_ref", "device_ref", "session_ref", "correlation_ref"}
            if not isinstance(opaque, Mapping) or len(opaque) != 1 or set(opaque) - fields:
                raise ValueError("opaque_ref must select exactly one approved reference field")
            key, value = next(iter(opaque.items()))
            if not isinstance(value, str) or not value or len(value) > 128:
                raise ValueError("opaque_ref value must be a bounded opaque string")
            normalized["opaque_ref"] = {key: value}
        if not normalized:
            raise ValueError("legal hold selector must contain at least one criterion")
        return normalized

    @staticmethod
    def place_legal_hold(connection: sqlite3.Connection, *, hold_id: str, selector: Mapping[str, Any],
                         actor_type: str, actor_ref: str) -> None:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may place an audit legal hold")
        if not isinstance(hold_id, str) or not hold_id or len(hold_id) > 115:
            raise ValueError("hold_id must be a bounded opaque string")
        if not isinstance(actor_ref, str) or not actor_ref or len(actor_ref) > 128:
            raise ValueError("actor_ref must be a bounded opaque string")
        normalized = AuditJournal._validate_hold_selector(selector)
        AuditJournal.ensure_schema(connection)
        connection.execute("INSERT INTO audit_legal_holds VALUES(?,?,?,?,?,?)",
                           (hold_id, json.dumps(normalized, sort_keys=True), _now(), None, actor_ref, None))
        AuditJournal.append(connection, event_id=f"hold:{hold_id}", event_class="AUTHORITY",
                            event_type="audit.legal_hold.placed",
                            metadata={"actor_type": actor_type, "actor_ref": actor_ref, "action": "legal_hold.place"})

    @staticmethod
    def release_legal_hold(connection: sqlite3.Connection, *, hold_id: str,
                           actor_type: str, actor_ref: str, released_at: str | None = None) -> bool:
        if actor_type != "OWNER":
            raise PermissionError("only the Owner may release an audit legal hold")
        if not isinstance(hold_id, str) or not hold_id or len(hold_id) > 115:
            raise ValueError("hold_id must be a bounded opaque string")
        if not isinstance(actor_ref, str) or not actor_ref or len(actor_ref) > 128:
            raise ValueError("actor_ref must be a bounded opaque string")
        stamp = released_at or _now()
        if not isinstance(stamp, str):
            raise ValueError("released_at must be an ISO-8601 timestamp with an explicit UTC offset")
        try:
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("released_at must be timezone-aware")
            stamp = parsed.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        except ValueError as exc:
            raise ValueError("released_at must be an ISO-8601 timestamp with an explicit UTC offset") from exc
        AuditJournal.ensure_schema(connection)
        row = connection.execute(
            "SELECT released_at FROM audit_legal_holds WHERE hold_id=?", (hold_id,)
        ).fetchone()
        if row is None:
            raise KeyError("audit legal hold does not exist")
        if row["released_at"] is not None:
            return False
        connection.execute(
            "UPDATE audit_legal_holds SET released_at=?, released_by=? WHERE hold_id=? AND released_at IS NULL",
            (stamp, actor_ref, hold_id),
        )
        AuditJournal.append(connection, event_id=f"hold-release:{hold_id}", event_class="AUTHORITY",
                            event_type="audit.legal_hold.released",
                            metadata={"actor_type": actor_type, "actor_ref": actor_ref, "action": "legal_hold.release"},
                            occurred_at=stamp)
        return True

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
            raw_event_id = event["event_id"]
            embedded_references = (
                metadata.get("actor_ref"), metadata.get("device_ref"),
                metadata.get("session_ref"), metadata.get("correlation_ref"),
            )
            exported_event_id = raw_event_id
            if any(
                isinstance(reference, str) and reference and reference in raw_event_id
                for reference in embedded_references
            ):
                exported_event_id = (
                    "sha256:" + hashlib.sha256(raw_event_id.encode("utf-8")).hexdigest()
                )
            redacted.append({
                "event_id": exported_event_id,
                "event_class": event["event_class"],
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
    def _event_matches_hold(event: sqlite3.Row, selector: Mapping[str, Any]) -> bool:
        if "event_class" in selector and event["event_class"] != selector["event_class"]:
            return False
        if "event_id" in selector and event["event_id"] != selector["event_id"]:
            return False
        if "from" in selector:
            if not (selector["from"] <= event["occurred_at"] < selector["to"]):
                return False
        if "opaque_ref" in selector:
            field, expected = next(iter(selector["opaque_ref"].items()))
            metadata = json.loads(event["metadata_json"])
            if metadata.get(field) != expected:
                return False
        return True

    @staticmethod
    def purge_expired(
        connection: sqlite3.Connection, *, purge_id: str, now: str | None = None
    ) -> int:
        if not connection.in_transaction:
            raise RuntimeError("Audit retention purge requires a caller-owned transaction")
        if not isinstance(purge_id, str) or not purge_id or len(purge_id) > 96:
            raise ValueError("purge_id must be a bounded opaque string")
        supplied_now = _now() if now is None else now
        if not isinstance(supplied_now, str):
            raise ValueError("purge time must be an ISO-8601 timestamp with an explicit offset")
        try:
            parsed_now = datetime.fromisoformat(supplied_now.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("purge time must be an ISO-8601 timestamp with an explicit offset") from exc
        if parsed_now.tzinfo is None or parsed_now.utcoffset() is None:
            raise ValueError("purge time must be timezone-aware")
        stamp = parsed_now.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        AuditJournal.ensure_schema(connection)
        purge_event_id = f"audit-retention-purge:{purge_id}"
        if connection.execute(
            "SELECT 1 FROM audit_events WHERE event_id=?", (purge_event_id,)
        ).fetchone():
            return 0

        active_holds = connection.execute(
            "SELECT selector_json FROM audit_legal_holds WHERE released_at IS NULL"
        ).fetchall()
        selectors = [
            AuditJournal._validate_hold_selector(json.loads(row["selector_json"]))
            for row in active_holds
        ]
        candidates = connection.execute(
            """SELECT event_id,event_class,occurred_at,retention_until,metadata_json
               FROM audit_events WHERE retention_until<=? ORDER BY occurred_at,event_id""",
            (stamp,),
        ).fetchall()
        purge_ids = [
            row["event_id"] for row in candidates
            if not any(AuditJournal._event_matches_hold(row, selector) for selector in selectors)
        ]

        connection.execute("SAVEPOINT audit_retention_purge")
        try:
            connection.execute("DROP TRIGGER audit_events_no_delete")
            for event_id in purge_ids:
                deleted = connection.execute(
                    "DELETE FROM audit_events WHERE event_id=? AND retention_until<=?",
                    (event_id, stamp),
                )
                if deleted.rowcount != 1:
                    raise RuntimeError("Audit purge target changed inside the caller transaction")
            connection.execute("""CREATE TRIGGER audit_events_no_delete
                BEFORE DELETE ON audit_events
                BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END""")
            AuditJournal.append(
                connection, event_id=purge_event_id, event_class="AUTHORITY",
                event_type="audit.retention.purged",
                metadata={
                    "actor_type": "MOTHER_CORE",
                    "action": "audit.retention.purge",
                    "outcome": "completed",
                    "reason_code": f"expired_records:{len(purge_ids)}",
                    "correlation_ref": purge_id,
                },
                occurred_at=stamp,
            )
            connection.execute("RELEASE SAVEPOINT audit_retention_purge")
        except Exception:
            connection.execute("ROLLBACK TO SAVEPOINT audit_retention_purge")
            connection.execute("RELEASE SAVEPOINT audit_retention_purge")
            raise
        return len(purge_ids)
