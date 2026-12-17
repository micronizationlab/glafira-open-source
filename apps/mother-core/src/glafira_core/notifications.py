"""Durable Core Lite notification outbox; Mother Core polling only."""
from __future__ import annotations

import hashlib
import json
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Iterable, Mapping

EXPIRY_DAYS = 7
BASE_BACKOFF_SECONDS = 60
MAX_BACKOFF_SECONDS = 6 * 60 * 60
SAFE_MESSAGES = {
    "A security event needs review",
    "A device approval is pending",
    "A permission change needs review",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("notification timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class NotificationOutbox:
    """Persist immutable event-time recipients and independent delivery/ack states."""

    def __init__(self, database, *, random_source=None):
        self.database = database
        self.random = random_source or random.SystemRandom()

    @staticmethod
    def ensure_schema(connection: sqlite3.Connection) -> None:
        connection.execute("""CREATE TABLE IF NOT EXISTS notification_event_snapshots (
            source_event_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS notification_outbox (
            obligation_id TEXT PRIMARY KEY,
            source_event_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            next_attempt_at TEXT NOT NULL,
            attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
            delivery_status TEXT NOT NULL CHECK(delivery_status IN ('pending','delivered','expired','revoked')),
            delivered_at TEXT,
            acknowledgement_status TEXT NOT NULL CHECK(acknowledgement_status IN ('pending','acknowledged')),
            acknowledged_at TEXT,
            safe_message TEXT NOT NULL,
            opaque_reference TEXT NOT NULL,
            UNIQUE(source_event_id, device_id)
        )""")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_notification_poll ON notification_outbox(device_id, delivery_status, next_attempt_at, expires_at)")

    def initialize(self) -> None:
        with self.database.connection() as connection:
            self.ensure_schema(connection)

    @staticmethod
    def snapshot(connection: sqlite3.Connection, *, source_event_id: str,
                 safe_message: str, opaque_reference: str,
                 created_at: datetime | None = None) -> int:
        """Snapshot all trusted Devices exactly once, in the source event transaction."""
        if not source_event_id or len(source_event_id) > 128:
            raise ValueError("invalid source event id")
        if safe_message not in SAFE_MESSAGES:
            raise ValueError("notification message must use an approved generic message template")
        if not isinstance(opaque_reference, str) or not opaque_reference or len(opaque_reference) > 128:
            raise ValueError("invalid opaque reference")
        stamp = created_at or _now()
        created = _stamp(stamp)
        expires = _stamp(stamp + timedelta(days=EXPIRY_DAYS))
        NotificationOutbox.ensure_schema(connection)
        marker = connection.execute(
            "INSERT OR IGNORE INTO notification_event_snapshots(source_event_id,created_at) VALUES(?,?)",
            (source_event_id, created),
        )
        if marker.rowcount != 1:
            return 0
        devices = connection.execute(
            "SELECT device_id FROM trusted_devices WHERE status='trusted' ORDER BY device_id"
        ).fetchall()
        inserted = 0
        for row in devices:
            device = row["device_id"]
            identity = hashlib.sha256((source_event_id + chr(0) + device).encode("utf-8")).hexdigest()
            obligation_id = "notif_" + identity
            cursor = connection.execute(
                """INSERT INTO notification_outbox(
                    obligation_id,source_event_id,device_id,created_at,expires_at,next_attempt_at,
                    delivery_status,acknowledgement_status,safe_message,opaque_reference
                ) VALUES(?,?,?,?,?,?,'pending','pending',?,?)""",
                (obligation_id, source_event_id, device, created, expires, created, safe_message, opaque_reference),
            )
            inserted += cursor.rowcount
        return inserted

    def prepare_poll_in_connection(
        self, connection: sqlite3.Connection, *, device_id: str,
        now: datetime | None = None, limit: int = 50,
    ) -> list[dict[str, str]]:
        """Prepare pending obligations; they remain retryable until response delivery is confirmed."""
        if not isinstance(device_id, str) or not device_id or not 1 <= limit <= 100:
            raise ValueError("invalid Device or poll limit")
        current = now or _now()
        stamp = _stamp(current)
        self.ensure_schema(connection)
        trusted = connection.execute(
            "SELECT 1 FROM trusted_devices WHERE device_id=? AND status='trusted'",
            (device_id,),
        ).fetchone()
        if trusted is None:
            return []
        connection.execute(
            """UPDATE notification_outbox SET delivery_status='expired'
               WHERE device_id=? AND delivery_status IN ('pending','delivered')
                 AND acknowledgement_status='pending' AND expires_at<=?""",
            (device_id, stamp),
        )
        rows = connection.execute(
            """SELECT obligation_id,safe_message,opaque_reference,attempt_count FROM notification_outbox
               WHERE device_id=? AND delivery_status='pending'
                 AND acknowledgement_status='pending' AND next_attempt_at<=? AND expires_at>?
               ORDER BY created_at, obligation_id LIMIT ?""",
            (device_id, stamp, stamp, limit),
        ).fetchall()
        result = []
        for row in rows:
            ceiling = min(
                MAX_BACKOFF_SECONDS,
                BASE_BACKOFF_SECONDS * (2 ** min(int(row["attempt_count"]), 16)),
            )
            delay = self.random.uniform(0, ceiling)
            next_at = _stamp(current + timedelta(seconds=delay))
            connection.execute(
                """UPDATE notification_outbox
                   SET attempt_count=attempt_count+1, next_attempt_at=?
                   WHERE obligation_id=? AND device_id=? AND acknowledgement_status='pending'
                     AND delivery_status='pending' AND expires_at>?""",
                (next_at, row["obligation_id"], device_id, stamp),
            )
            result.append({
                "obligation_id": row["obligation_id"],
                "safe_message": row["safe_message"],
                "opaque_reference": row["opaque_reference"],
            })
        return result

    @staticmethod
    def mark_delivered_in_connection(
        connection: sqlite3.Connection, *, device_id: str,
        obligation_ids: list[str], delivered_at: datetime | None = None,
    ) -> int:
        if not isinstance(device_id, str) or not device_id:
            raise ValueError("invalid Device identity")
        if not isinstance(obligation_ids, list) or len(obligation_ids) > 100 or any(
            not isinstance(item, str) or not item or len(item) > 128 for item in obligation_ids
        ):
            raise ValueError("invalid notification obligation identities")
        if not obligation_ids:
            return 0
        stamp = _stamp(delivered_at or _now())
        NotificationOutbox.ensure_schema(connection)
        placeholders = ",".join("?" for _ in obligation_ids)
        cursor = connection.execute(
            f"""UPDATE notification_outbox SET delivery_status='delivered', delivered_at=?
                WHERE device_id=? AND obligation_id IN ({placeholders})
                  AND delivery_status='pending' AND acknowledgement_status='pending'
                  AND expires_at>?
                  AND EXISTS (SELECT 1 FROM trusted_devices WHERE device_id=? AND status='trusted')""",
            (stamp, device_id, *obligation_ids, stamp, device_id),
        )
        return cursor.rowcount

    def poll_in_connection(
        self, connection: sqlite3.Connection, *, device_id: str,
        now: datetime | None = None, limit: int = 50,
    ) -> list[dict[str, str]]:
        """Synchronous Core Lite poll wrapper: a returned response is treated as delivered."""
        items = self.prepare_poll_in_connection(
            connection, device_id=device_id, now=now, limit=limit,
        )
        self.mark_delivered_in_connection(
            connection, device_id=device_id,
            obligation_ids=[item["obligation_id"] for item in items],
            delivered_at=now,
        )
        return items

    def poll(self, *, device_id: str, now: datetime | None = None, limit: int = 50) -> list[dict[str, str]]:
        with self.database.connection() as connection:
            return self.poll_in_connection(connection, device_id=device_id, now=now, limit=limit)

    @staticmethod
    def acknowledge_in_connection(
        connection: sqlite3.Connection, *, device_id: str, obligation_id: str,
        now: datetime | None = None,
    ) -> bool:
        stamp = _stamp(now or _now())
        if not isinstance(device_id, str) or not device_id or not isinstance(obligation_id, str) or not obligation_id:
            raise ValueError("invalid Device or obligation identity")
        NotificationOutbox.ensure_schema(connection)
        cursor = connection.execute(
            """UPDATE notification_outbox
               SET delivery_status='delivered', delivered_at=COALESCE(delivered_at,?),
                   acknowledgement_status='acknowledged', acknowledged_at=?
               WHERE obligation_id=? AND device_id=? AND delivery_status IN ('pending','delivered')
                 AND attempt_count>0 AND acknowledgement_status='pending' AND expires_at>?
                 AND EXISTS (SELECT 1 FROM trusted_devices WHERE device_id=? AND status='trusted')""",
            (stamp, stamp, obligation_id, device_id, stamp, device_id),
        )
        if cursor.rowcount == 1:
            return True
        existing = connection.execute(
            """SELECT 1 FROM notification_outbox
               WHERE obligation_id=? AND device_id=? AND acknowledgement_status='acknowledged'""",
            (obligation_id, device_id),
        ).fetchone()
        return existing is not None

    def acknowledge(self, *, device_id: str, obligation_id: str, now: datetime | None = None) -> bool:
        with self.database.connection() as connection:
            return self.acknowledge_in_connection(
                connection, device_id=device_id, obligation_id=obligation_id, now=now,
            )

    def schedule_retry(self, *, obligation_id: str, now: datetime | None = None) -> bool:
        """Persist exponential full-jitter retry; expiry remains anchored to source event."""
        current = now or _now()
        stamp = _stamp(current)
        with self.database.connection() as connection:
            self.ensure_schema(connection)
            row = connection.execute(
                """SELECT attempt_count,expires_at FROM notification_outbox
                   WHERE obligation_id=? AND delivery_status='pending' AND next_attempt_at<=?""", (obligation_id, stamp)
            ).fetchone()
            if row is None or row["expires_at"] <= stamp:
                return False
            ceiling = min(MAX_BACKOFF_SECONDS, BASE_BACKOFF_SECONDS * (2 ** min(int(row["attempt_count"]), 16)))
            delay = self.random.uniform(0, ceiling)
            next_at = _stamp(current + timedelta(seconds=delay))
            connection.execute(
                """UPDATE notification_outbox SET attempt_count=attempt_count+1,next_attempt_at=?
                   WHERE obligation_id=? AND delivery_status='pending'""",
                (next_at, obligation_id),
            )
            return True

    @staticmethod
    def mark_revoked(connection: sqlite3.Connection, *, device_id: str, now: datetime | None = None) -> int:
        stamp = _stamp(now or _now())
        NotificationOutbox.ensure_schema(connection)
        cursor = connection.execute(
            """UPDATE notification_outbox SET delivery_status='revoked'
               WHERE device_id=? AND delivery_status IN ('pending','delivered')
                 AND acknowledgement_status='pending'""", (device_id,)
        )
        return cursor.rowcount
