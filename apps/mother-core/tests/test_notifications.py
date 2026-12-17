from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile
import sqlite3
import unittest

from glafira_core.database import Database
from glafira_core.notifications import NotificationOutbox


class FixedRandom:
    def uniform(self, low, high):
        return high


class ZeroRandom:
    def uniform(self, low, high):
        return low


class RaisingRandom:
    def uniform(self, low, high):
        raise RuntimeError("simulated delivery scheduling failure")


class NotificationOutboxTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "core.sqlite3")
        self.db.initialize()
        self.outbox = NotificationOutbox(self.db, random_source=FixedRandom())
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
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT safe_message,opaque_reference FROM notification_outbox "
                "WHERE source_event_id='evt-1' AND device_id='device-a'"
            ).fetchone()
            self.assertEqual(row["safe_message"], "A security event needs review")
            self.assertEqual(row["opaque_reference"], "ref-1")

    def test_delivery_and_acknowledgement_are_separate_and_device_scoped(self):
        now = datetime.now(timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-2",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=now)
        item = self.outbox.poll(device_id="device-a", now=now)[0]
        self.assertFalse(self.outbox.acknowledge(device_id="device-b", obligation_id=item["obligation_id"], now=now))
        self.assertTrue(self.outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now))
        self.assertTrue(self.outbox.acknowledge(device_id="device-a", obligation_id=item["obligation_id"], now=now))

    def test_expiry_is_hard_seven_day_boundary(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-3",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(days=7)), [])

    def test_delivered_unacknowledged_obligation_expires(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-expire-delivered",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        item = self.outbox.poll(device_id="device-a", now=created)[0]
        self.assertIsNotNone(item)
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(days=7)), [])
        with self.db.connection() as connection:
            row = connection.execute("SELECT delivery_status,acknowledgement_status FROM notification_outbox WHERE source_event_id='evt-expire-delivered' AND device_id='device-a'").fetchone()
            self.assertEqual(row["delivery_status"], "expired")
            self.assertEqual(row["acknowledgement_status"], "pending")

    def test_revoked_device_cannot_poll_or_acknowledge(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-revoked",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
            connection.execute("UPDATE trusted_devices SET status='revoked' WHERE device_id='device-a'")
            NotificationOutbox.mark_revoked(connection, device_id="device-a", now=created)
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created), [])
        with self.db.connection() as connection:
            row = connection.execute("SELECT obligation_id FROM notification_outbox WHERE source_event_id='evt-revoked' AND device_id='device-a'").fetchone()
        self.assertFalse(self.outbox.acknowledge(device_id="device-a", obligation_id=row["obligation_id"], now=created))

    def test_rejects_unapproved_free_form_message(self):
        with self.db.connection() as connection:
            with self.assertRaises(ValueError):
                NotificationOutbox.snapshot(connection, source_event_id="evt-x",
                    safe_message="private recovery token 123", opaque_reference="opaque")

    def test_snapshot_rolls_back_atomically_with_source_event(self):
        with self.assertRaises(RuntimeError):
            with self.db.connection() as connection:
                NotificationOutbox.snapshot(connection, source_event_id="evt-source-rollback",
                    safe_message="A security event needs review", opaque_reference="opaque")
                raise RuntimeError("simulated source event failure")
        with self.db.connection() as connection:
            marker = connection.execute(
                "SELECT 1 FROM notification_event_snapshots WHERE source_event_id='evt-source-rollback'"
            ).fetchone()
            rows = connection.execute(
                "SELECT COUNT(*) AS count FROM notification_outbox WHERE source_event_id='evt-source-rollback'"
            ).fetchone()
            self.assertIsNone(marker)
            self.assertEqual(rows["count"], 0)
        with self.db.connection() as connection:
            self.assertEqual(NotificationOutbox.snapshot(connection, source_event_id="evt-source-rollback",
                safe_message="A security event needs review", opaque_reference="opaque"), 2)

    def test_poll_delivery_state_rolls_back_if_retry_schedule_fails(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-poll-rollback",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        failing = NotificationOutbox(self.db, random_source=RaisingRandom())
        with self.assertRaises(RuntimeError):
            failing.poll(device_id="device-a", now=created)
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT delivery_status,attempt_count FROM notification_outbox "
                "WHERE source_event_id='evt-poll-rollback' AND device_id='device-a'"
            ).fetchone()
            self.assertEqual(row["delivery_status"], "pending")
            self.assertEqual(row["attempt_count"], 0)
        self.assertEqual(len(self.outbox.poll(device_id="device-a", now=created)), 1)

    def test_delivered_unacknowledged_obligation_is_not_retried(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-no-redelivery",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        first = self.outbox.poll(device_id="device-a", now=created)
        self.assertEqual(len(first), 1)
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(seconds=60)), [])
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT attempt_count,delivery_status,acknowledgement_status FROM notification_outbox WHERE obligation_id=?",
                (first[0]["obligation_id"],),
            ).fetchone()
            self.assertEqual(row["attempt_count"], 1)
            self.assertEqual(row["delivery_status"], "delivered")
            self.assertEqual(row["acknowledgement_status"], "pending")
        self.assertTrue(self.outbox.acknowledge(
            device_id="device-a", obligation_id=first[0]["obligation_id"],
            now=created + timedelta(seconds=60),
        ))
        self.assertTrue(self.outbox.acknowledge(
            device_id="device-a", obligation_id=first[0]["obligation_id"],
            now=created + timedelta(seconds=61),
        ))
        self.assertFalse(self.outbox.acknowledge(
            device_id="device-b", obligation_id=first[0]["obligation_id"],
            now=created + timedelta(seconds=61),
        ))
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(minutes=3)), [])

    def test_retry_persists_attempt_without_extending_expiry(self):
        outbox = NotificationOutbox(self.db, random_source=FixedRandom())
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(connection, source_event_id="evt-4",
                safe_message="A security event needs review", opaque_reference="opaque", created_at=created)
        with self.db.connection() as connection:
            obligation_id = connection.execute("SELECT obligation_id FROM notification_outbox WHERE source_event_id='evt-4' AND device_id='device-a'").fetchone()["obligation_id"]
        self.assertTrue(outbox.schedule_retry(obligation_id=obligation_id, now=created))
        self.assertFalse(outbox.schedule_retry(obligation_id=obligation_id, now=created))
        with self.db.connection() as connection:
            row = connection.execute("SELECT attempt_count,expires_at,next_attempt_at FROM notification_outbox WHERE source_event_id='evt-4' AND device_id='device-a'").fetchone()
            self.assertEqual(row["attempt_count"], 1)
            self.assertTrue(row["expires_at"].startswith("2026-01-08"))
            self.assertTrue(row["next_attempt_at"].startswith("2026-01-01"))


    def test_notification_deadline_inputs_reject_naive_datetimes(self):
        naive = datetime(2026, 1, 1, 12, 0, 0)
        with self.db.connection() as connection:
            with self.assertRaisesRegex(ValueError, "timezone-aware"):
                NotificationOutbox.snapshot(
                    connection, source_event_id="evt-naive-time",
                    safe_message="A security event needs review",
                    opaque_reference="opaque", created_at=naive,
                )
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.outbox.poll(device_id="device-a", now=naive)
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.outbox.acknowledge(
                device_id="device-a", obligation_id="missing-obligation", now=naive,
            )


    def test_snapshot_normalizes_offset_timestamps_and_keeps_fixed_expiry(self):
        created = datetime(2026, 1, 1, 5, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-offset-time",
                safe_message="A security event needs review",
                opaque_reference="opaque", created_at=created,
            )
            row = connection.execute(
                "SELECT created_at,expires_at FROM notification_outbox "
                "WHERE source_event_id='evt-offset-time' AND device_id='device-a'"
            ).fetchone()
            self.assertEqual(row["created_at"], "2026-01-01T00:00:00.000Z")
            self.assertEqual(row["expires_at"], "2026-01-08T00:00:00.000Z")


    def test_notification_retry_backoff_caps_at_six_hours(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-backoff-cap",
                safe_message="A security event needs review",
                opaque_reference="opaque", created_at=created,
            )
            connection.execute(
                "UPDATE notification_outbox SET attempt_count=100 "
                "WHERE source_event_id='evt-backoff-cap' AND device_id='device-a'"
            )
        item = self.outbox.poll(device_id="device-a", now=created)
        self.assertEqual(len(item), 1)
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT next_attempt_at FROM notification_outbox "
                "WHERE source_event_id='evt-backoff-cap' AND device_id='device-a'"
            ).fetchone()
            self.assertEqual(row["next_attempt_at"], "2026-01-01T06:00:00.000Z")


    def test_notification_retry_full_jitter_includes_zero_lower_bound(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-zero-jitter",
                safe_message="A security event needs review",
                opaque_reference="opaque", created_at=created,
            )
        zero_jitter = NotificationOutbox(self.db, random_source=ZeroRandom())
        self.assertEqual(len(zero_jitter.poll(device_id="device-a", now=created)), 1)
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT next_attempt_at,attempt_count FROM notification_outbox "
                "WHERE source_event_id='evt-zero-jitter' AND device_id='device-a'"
            ).fetchone()
            self.assertEqual(row["next_attempt_at"], "2026-01-01T00:00:00.000Z")
            self.assertEqual(row["attempt_count"], 1)


    def test_ack_can_confirm_prepared_delivery_before_background_marker(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-ack-race",
                safe_message="A security event needs review",
                opaque_reference="opaque-ack-race", created_at=created,
            )
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            item = self.outbox.prepare_poll_in_connection(
                connection, device_id="device-a", now=created,
            )[0]
            self.assertTrue(NotificationOutbox.acknowledge_in_connection(
                connection, device_id="device-a",
                obligation_id=item["obligation_id"], now=created,
            ))
            self.assertEqual(NotificationOutbox.mark_delivered_in_connection(
                connection, device_id="device-a",
                obligation_ids=[item["obligation_id"]], delivered_at=created,
            ), 0)
            row = connection.execute(
                "SELECT delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id='device-a'",
                (item["obligation_id"],),
            ).fetchone()
            self.assertEqual(row["delivery_status"], "delivered")
            self.assertEqual(row["acknowledgement_status"], "acknowledged")

    def test_unconfirmed_poll_retries_but_confirmed_delivery_stops_retry(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-unconfirmed-poll",
                safe_message="A security event needs review",
                opaque_reference="opaque", created_at=created,
            )
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            first = self.outbox.prepare_poll_in_connection(
                connection, device_id="device-a", now=created,
            )[0]
            self.assertEqual(self.outbox.prepare_poll_in_connection(
                connection, device_id="device-a", now=created + timedelta(seconds=59),
            ), [])
            second = self.outbox.prepare_poll_in_connection(
                connection, device_id="device-a", now=created + timedelta(seconds=60),
            )[0]
            self.assertEqual(second["obligation_id"], first["obligation_id"])
            self.assertEqual(NotificationOutbox.mark_delivered_in_connection(
                connection, device_id="device-a",
                obligation_ids=[first["obligation_id"]],
                delivered_at=created + timedelta(seconds=60),
            ), 1)
        with self.db.connection() as connection:
            row = connection.execute(
                "SELECT attempt_count,delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id='device-a'",
                (first["obligation_id"],),
            ).fetchone()
            self.assertEqual(row["attempt_count"], 2)
            self.assertEqual(row["delivery_status"], "delivered")
            self.assertEqual(row["acknowledgement_status"], "pending")
        self.assertEqual(self.outbox.poll(
            device_id="device-a", now=created + timedelta(minutes=10)
        ), [])


    def test_revocation_marks_delivered_unacknowledged_obligation_revoked(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-delivered-revoked",
                safe_message="A security event needs review",
                opaque_reference="opaque", created_at=created,
            )
        item = self.outbox.poll(device_id="device-a", now=created)[0]
        with self.db.connection() as connection:
            NotificationOutbox.mark_revoked(connection, device_id="device-a", now=created)
            row = connection.execute(
                "SELECT delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id='device-a'",
                (item["obligation_id"],),
            ).fetchone()
            self.assertEqual(row["delivery_status"], "revoked")
            self.assertEqual(row["acknowledgement_status"], "pending")
        self.assertFalse(self.outbox.acknowledge(
            device_id="device-a", obligation_id=item["obligation_id"], now=created,
        ))


    def test_revocation_does_not_reopen_or_rewrite_acknowledged_obligation(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-ack-before-revoke",
                safe_message="A security event needs review",
                opaque_reference="opaque-ack-before-revoke", created_at=created,
            )
        item = self.outbox.poll(device_id="device-a", now=created)[0]
        self.assertTrue(self.outbox.acknowledge(
            device_id="device-a", obligation_id=item["obligation_id"],
            now=created + timedelta(seconds=1),
        ))
        with self.db.connection() as connection:
            NotificationOutbox.mark_revoked(
                connection, device_id="device-a", now=created + timedelta(seconds=2)
            )
            row = connection.execute(
                "SELECT delivery_status,acknowledgement_status FROM notification_outbox "
                "WHERE obligation_id=? AND device_id='device-a'",
                (item["obligation_id"],),
            ).fetchone()
        self.assertEqual(row["delivery_status"], "delivered")
        self.assertEqual(row["acknowledgement_status"], "acknowledged")

    def test_revocation_is_scoped_to_exact_snapshotted_device(self):
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with self.db.connection() as connection:
            NotificationOutbox.snapshot(
                connection, source_event_id="evt-revoke-scope",
                safe_message="A security event needs review",
                opaque_reference="opaque-revoke-scope", created_at=created,
            )
        a_item = self.outbox.poll(device_id="device-a", now=created)[0]
        b_item = self.outbox.poll(device_id="device-b", now=created)[0]
        with self.db.connection() as connection:
            NotificationOutbox.mark_revoked(
                connection, device_id="device-a", now=created + timedelta(seconds=1)
            )
        self.assertEqual(self.outbox.poll(device_id="device-a", now=created + timedelta(seconds=2)), [])
        self.assertFalse(self.outbox.acknowledge(
            device_id="device-a", obligation_id=a_item["obligation_id"],
            now=created + timedelta(seconds=2),
        ))
        self.assertTrue(self.outbox.acknowledge(
            device_id="device-b", obligation_id=b_item["obligation_id"],
            now=created + timedelta(seconds=2),
        ))

    def test_snapshot_insert_failure_rolls_back_source_and_event_markers(self):
        with self.db.connection() as connection:
            NotificationOutbox.ensure_schema(connection)
            connection.execute("CREATE TABLE source_transition_marker(event_id TEXT PRIMARY KEY)")
            connection.execute("""
                CREATE TRIGGER fail_notification_recipient_insert
                BEFORE INSERT ON notification_outbox
                BEGIN
                    SELECT RAISE(ROLLBACK, 'simulated notification recipient insert failure');
                END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "simulated notification recipient insert failure"):
            with self.db.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "INSERT INTO source_transition_marker(event_id) VALUES('evt-fail-snapshot')"
                )
                NotificationOutbox.snapshot(
                    connection, source_event_id="evt-fail-snapshot",
                    safe_message="A security event needs review",
                    opaque_reference="opaque-failure",
                    created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                )
        with self.db.connection() as connection:
            source = connection.execute(
                "SELECT 1 FROM source_transition_marker WHERE event_id='evt-fail-snapshot'"
            ).fetchone()
            snapshot = connection.execute(
                "SELECT 1 FROM notification_event_snapshots WHERE source_event_id='evt-fail-snapshot'"
            ).fetchone()
            obligations = connection.execute(
                "SELECT COUNT(*) AS count FROM notification_outbox WHERE source_event_id='evt-fail-snapshot'"
            ).fetchone()
            self.assertIsNone(source)
            self.assertIsNone(snapshot)
            self.assertEqual(obligations["count"], 0)
            connection.execute("DROP TRIGGER fail_notification_recipient_insert")
        with self.db.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO source_transition_marker(event_id) VALUES('evt-fail-snapshot')"
            )
            inserted = NotificationOutbox.snapshot(
                connection, source_event_id="evt-fail-snapshot",
                safe_message="A security event needs review",
                opaque_reference="opaque-failure",
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            self.assertEqual(inserted, 2)
        with self.db.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM notification_outbox WHERE source_event_id='evt-fail-snapshot'"
            ).fetchone()[0], 2)



    def test_event_time_snapshot_does_not_backfill_later_trusted_devices(self):
        with self.db.connection() as connection:
            connection.execute("DELETE FROM trusted_devices")
            inserted = NotificationOutbox.snapshot(
                connection, source_event_id="evt-no-recipients-at-commit",
                safe_message="A security event needs review",
                opaque_reference="opaque-no-recipients",
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            self.assertEqual(inserted, 0)
            connection.execute(
                """INSERT INTO trusted_devices(
                       device_id,device_name,public_key,key_fingerprint,status,
                       created_at,approved_at,revoked_at,last_seen_at
                   ) VALUES('device-added-later','Later Device','public-key','f', 'trusted',
                            '2026-01-01T00:00:00Z','2026-01-01T00:00:00Z',NULL,NULL)"""
            )
            replay = NotificationOutbox.snapshot(
                connection, source_event_id="evt-no-recipients-at-commit",
                safe_message="A security event needs review",
                opaque_reference="opaque-no-recipients",
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            self.assertEqual(replay, 0)
            count = connection.execute(
                "SELECT COUNT(*) FROM notification_outbox WHERE source_event_id='evt-no-recipients-at-commit'"
            ).fetchone()[0]
            marker_count = connection.execute(
                "SELECT COUNT(*) FROM notification_event_snapshots WHERE source_event_id='evt-no-recipients-at-commit'"
            ).fetchone()[0]
            self.assertEqual(count, 0)
            self.assertEqual(marker_count, 1)



if __name__ == "__main__":
    unittest.main()
