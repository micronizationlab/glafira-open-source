from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile
import unittest

from glafira_core.database import Database
from glafira_core.notifications import NotificationOutbox


class FixedRandom:
    def uniform(self, low, high):
        return high


class NotificationOutboxTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "core.sqlite3")
        self.db.initialize()
        self.outbox = NotificationOutbox(self.db)
        with self.db.connection() as connection:
            for device in ("device-a", "device-b"):
                connection.execute(
                    "INSERT INTO trusted_devices(device_id,device_name,public_key,key_fingerprint,status,created_at) VALUES(?,?,?,?,?,?)",
                    (device, device, "public-key-" + device, "fingerprint-" + device, "trusted", "2026-01-01T00:00:00Z"),
                )

    def add_trusted_device(self, device):
        with self.db.connection() as connection:
            connection.execute(
                "INSERT INTO trusted_devices(device_id,device_name,public_key,key_fingerprint,status,created_at) VALUES(?,?,?,?,?,?)",
                (device, device, "public-key-" + device, "fingerprint-" + device, "trusted", "2026-01-01T00:00:00Z"),
            )

    def test_event_time_recipient_snapshot_is_immutable_and_idempotent(self):
        with self.db.connection() as connection:
            self.assertEqual(NotificationOutbox.snapshot(connection, source_event_id="evt-1",
                safe_message="A security event needs review", opaque_reference="ref-1"), 2)
        self.add_trusted_device("device-c")
        with self.db.connection() as connection:
            self.assertEqual(NotificationOutbox.snapshot(connection, source_event_id="evt-1",
                safe_message="A security event needs review", opaque_reference="ref-1"), 0)
        self.assertEqual(len(self.outbox.poll(device_id="device-a")), 1)
        self.assertEqual(self.outbox.poll(device_id="device-c"), [])

    def test_delivery_and_acknowledgement_are_separate_and_device_scoped(self):
        now = datetime.now(timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-2",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=now)
        item = self.outbox.poll(device_id="device-a", now=now)[0]
        self.assertFalse(self.outbox.acknowledge(device_id="device-b", obligation_id=item["obligation_id"], now=now))
        self.assertTrue(self.outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now))
        self.assertFalse(self.outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now))

    def test_expiry_is_hard_seven_day_boundary(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-3",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(days=7)), [])

    def test_rejects_unapproved_free_form_message(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError):
                NotificationOutbox.snapshot(connection, source_event_id="evt-x",
                    safe_message="private recovery token 123", opaque_reference="opaque")

    def test_retry_persists_attempt_without_extending_expiry(self):
        outbox = NotificationOutbox(self.db, random_source=FixedRandom())
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-4",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        self.assertTrue(outbox.schedule_retry(obligation_id="evt-4:device-a", now=created))
        self.assertFalse(outbox.schedule_retry(obligation_id="evt-4:device-a", now=created))
        with self.db.connection() as connection:
            row = connection.execute("SELECT attempt_count,expires_at,next_attempt_at FROM notification_outbox").fetchone()
            self.assertEqual(row["attempt_count"], 1)
            self.assertTrue(row["expires_at"].startswith("2026-01-08"))
            self.assertTrue(row["next_attempt_at"].startswith("2026-01-01"))


if __name__ == "__main__":
    unittest.main()
