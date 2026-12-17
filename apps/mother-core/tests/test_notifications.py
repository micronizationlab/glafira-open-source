from datetime import datetime, timezone, timedelta
from pathlib import Path

from glafira_core.database import Database
from glafira_core.notifications import NotificationOutbox


class FixedRandom:
    def uniform(self, low, high):
        return high


def test_event_time_recipient_snapshot_is_immutable_and_idempotent(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    outbox = NotificationOutbox(db)
    outbox.initialize()
    with db.connection() as connection:
        assert NotificationOutbox.snapshot(connection, source_event_id="evt-1",
            recipients=["device-a", "device-b"], safe_message="A security event needs review",
            opaque_reference="ref-1") == 2
        assert NotificationOutbox.snapshot(connection, source_event_id="evt-1",
            recipients=["device-a", "device-b", "device-c"], safe_message="A security event needs review",
            opaque_reference="ref-1") == 1
    assert len(outbox.poll(device_id="device-a")) == 1
    assert outbox.poll(device_id="device-c") == []


def test_delivery_and_acknowledgement_are_separate_and_device_scoped(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    outbox = NotificationOutbox(db)
    now = datetime.now(timezone.utc)
    with db.connection() as connection:
        NotificationOutbox.snapshot(connection, source_event_id="evt-2", recipients=["device-a"],
            safe_message="Review required", opaque_reference="opaque", created_at=now)
    item = outbox.poll(device_id="device-a", now=now)[0]
    assert not outbox.acknowledge(device_id="device-b", obligation_id=item["obligation_id"], now=now)
    assert outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now)
    assert not outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now)


def test_expiry_is_hard_seven_day_boundary(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    outbox = NotificationOutbox(db)
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with db.connection() as connection:
        NotificationOutbox.snapshot(connection, source_event_id="evt-3", recipients=["device-a"],
            safe_message="Review required", opaque_reference="opaque", created_at=created)
    assert outbox.poll(device_id="device-a", now=created + timedelta(days=7)) == []


def test_retry_persists_attempt_without_extending_expiry(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    outbox = NotificationOutbox(db, random_source=FixedRandom())
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with db.connection() as connection:
        NotificationOutbox.snapshot(connection, source_event_id="evt-4", recipients=["device-a"],
            safe_message="Review required", opaque_reference="opaque", created_at=created)
    assert outbox.schedule_retry(obligation_id="evt-4:device-a", now=created)
    with db.connection() as connection:
        row = connection.execute("SELECT attempt_count,expires_at,next_attempt_at FROM notification_outbox").fetchone()
        assert row["attempt_count"] == 1
        assert row["expires_at"].startswith("2026-01-08")
        assert row["next_attempt_at"].startswith("2026-01-01")
