"""SQLite bootstrap and health checks for Mother Local."""

from __future__ import annotations

import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


POLICY_RULESET_REVISION = 1
SCHEMA_VERSION = 25
INITIALIZATION_TIMEOUT_SECONDS = 10.0


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(
        self,
        *,
        readonly: bool = False,
        timeout: float = 5.0,
    ) -> sqlite3.Connection:
        if str(self.path) == ":memory:":
            raise ValueError("A file-backed SQLite database is required for the local Core")
        if readonly:
            database_uri = f"{self.path.resolve().as_uri()}?mode=ro"
            connection = sqlite3.connect(database_uri, uri=True, timeout=timeout)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=timeout)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA recursive_triggers = ON")
            connection.execute(f"PRAGMA busy_timeout = {max(0, int(timeout * 1000))}")
            return connection
        except BaseException:
            connection.close()
            raise

    @contextmanager
    def connection(self, *, timeout: float = 5.0) -> Iterator[sqlite3.Connection]:
        connection = self._connect(timeout=timeout)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _migrate_v1_to_v2(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE,
                task_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
                attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
                failure_code TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS task_state_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                from_status TEXT
                    CHECK (from_status IS NULL OR from_status IN
                        ('pending', 'running', 'completed', 'failed', 'cancelled')),
                to_status TEXT NOT NULL
                    CHECK (to_status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
                occurred_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tasks_status_updated "
            "ON tasks(status, updated_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "2"),
        )
        connection.execute("PRAGMA user_version = 2")


    @staticmethod
    def _migrate_v2_to_v3(connection: sqlite3.Connection) -> None:
        connection.execute("ALTER TABLE tasks ADD COLUMN lease_generation INTEGER NOT NULL DEFAULT 0 CHECK (lease_generation >= 0)")
        connection.execute("ALTER TABLE tasks ADD COLUMN lease_token_hash TEXT")
        connection.execute("ALTER TABLE tasks ADD COLUMN lease_expires_at TEXT")
        connection.execute("ALTER TABLE tasks ADD COLUMN worker_id TEXT")
        # A schema-v2 running task has no lease identity. Requeue it rather
        # than leaving work permanently unclaimable after the lease migration.
        legacy_running = connection.execute(
            "SELECT task_id FROM tasks WHERE status = 'running'"
        ).fetchall()
        migration_time = connection.execute(
            "SELECT strftime('%Y-%m-%dT%H:%M:%fZ', 'now')"
        ).fetchone()[0]
        for legacy in legacy_running:
            connection.execute(
                """INSERT INTO task_state_events(task_id, from_status, to_status, occurred_at)
                   VALUES (?, 'running', 'pending', ?)""",
                (legacy["task_id"], migration_time),
            )
        connection.execute(
            """UPDATE tasks SET status='pending', worker_id=NULL,
               lease_token_hash=NULL, lease_expires_at=NULL, updated_at=?
               WHERE status='running'""",
            (migration_time,),
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_tasks_lease_expiry ON tasks(status, lease_expires_at)")
        connection.execute("INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)", ("schema_version", "3"))
        connection.execute("PRAGMA user_version = 3")


    @staticmethod
    def _migrate_v3_to_v4(connection: sqlite3.Connection) -> None:
        connection.execute("ALTER TABLE tasks ADD COLUMN checkpoint_json TEXT")
        connection.execute("ALTER TABLE tasks ADD COLUMN checkpoint_updated_at TEXT")
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "4"),
        )
        connection.execute("PRAGMA user_version = 4")


    @staticmethod
    def _migrate_v4_to_v5(connection: sqlite3.Connection) -> None:
        connection.execute(
            """CREATE TABLE task_effects (
                effect_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                idempotency_key TEXT NOT NULL,
                effect_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN
                    ('PREPARED', 'IN_FLIGHT', 'COMMITTED', 'OUTCOME_UNKNOWN', 'COMPENSATED')),
                provider_reference TEXT,
                reconciliation_evidence TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(task_id, idempotency_key)
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_task_effects_task_status ON task_effects(task_id, status)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "5"),
        )
        connection.execute("PRAGMA user_version = 5")


    @staticmethod
    def _migrate_v5_to_v6(connection: sqlite3.Connection) -> None:
        connection.execute(
            "ALTER TABLE tasks ADD COLUMN checkpoint_revision INTEGER NOT NULL DEFAULT 0 "
            "CHECK (checkpoint_revision >= 0)"
        )
        # Existing effects predate request fingerprints. Keep them visible,
        # but never accept an unverified replay as an identical external action.
        connection.execute("ALTER TABLE task_effects ADD COLUMN request_fingerprint TEXT")
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "6"),
        )
        connection.execute("PRAGMA user_version = 6")

    @staticmethod
    def _migrate_v6_to_v7(connection: sqlite3.Connection) -> None:
        # A provider may confirm that an uncertain request was never committed.
        # Preserve existing journal rows while extending the constrained state set.
        connection.execute(
            """CREATE TABLE task_effects_v7 (
                effect_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                idempotency_key TEXT NOT NULL,
                effect_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN
                    ('PREPARED', 'IN_FLIGHT', 'COMMITTED', 'OUTCOME_UNKNOWN',
                     'COMPENSATED', 'NOT_COMMITTED')),
                provider_reference TEXT,
                reconciliation_evidence TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                request_fingerprint TEXT,
                UNIQUE(task_id, idempotency_key)
            )"""
        )
        connection.execute(
            """INSERT INTO task_effects_v7(
                effect_id, task_id, idempotency_key, effect_type, status,
                provider_reference, reconciliation_evidence, created_at, updated_at,
                request_fingerprint
            )
            SELECT effect_id, task_id, idempotency_key, effect_type, status,
                   provider_reference, reconciliation_evidence, created_at, updated_at,
                   request_fingerprint
            FROM task_effects"""
        )
        connection.execute("DROP TABLE task_effects")
        connection.execute("ALTER TABLE task_effects_v7 RENAME TO task_effects")
        connection.execute(
            "CREATE INDEX idx_task_effects_task_status ON task_effects(task_id, status)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "7"),
        )
        connection.execute("PRAGMA user_version = 7")



    @staticmethod
    def _migrate_v7_to_v8(connection: sqlite3.Connection) -> None:
        # Cancellation requests are durable state events even when the task can
        # be finalized as cancelled in the same transaction.
        connection.execute(
            """CREATE TABLE task_state_events_v8 (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
                from_status TEXT
                    CHECK (from_status IS NULL OR from_status IN
                        ('pending', 'running', 'cancel_requested', 'completed', 'failed', 'cancelled')),
                to_status TEXT NOT NULL
                    CHECK (to_status IN
                        ('pending', 'running', 'cancel_requested', 'completed', 'failed', 'cancelled')),
                occurred_at TEXT NOT NULL
            )"""
        )
        existing_events = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_state_events'"
        ).fetchone()
        previous_sequence = None
        if existing_events is not None:
            sequence = connection.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='task_state_events'"
            ).fetchone()
            previous_sequence = int(sequence["seq"]) if sequence is not None else None
            connection.execute(
                """INSERT INTO task_state_events_v8(
                    event_id, task_id, from_status, to_status, occurred_at
                )
                SELECT event_id, task_id, from_status, to_status, occurred_at
                FROM task_state_events"""
            )
            connection.execute("DROP TABLE task_state_events")
        connection.execute("ALTER TABLE task_state_events_v8 RENAME TO task_state_events")
        if previous_sequence is not None:
            current_sequence = connection.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='task_state_events'"
            ).fetchone()
            if current_sequence is None:
                connection.execute(
                    "INSERT INTO sqlite_sequence(name, seq) VALUES ('task_state_events', ?)",
                    (previous_sequence,),
                )
            elif int(current_sequence["seq"]) < previous_sequence:
                connection.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='task_state_events'",
                    (previous_sequence,),
                )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "8"),
        )
        connection.execute("PRAGMA user_version = 8")


    @staticmethod
    def _migrate_v8_to_v9(connection: sqlite3.Connection) -> None:
        connection.execute(
            """CREATE TABLE operation_log (
                operation_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE,
                request_fingerprint TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                device_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                schema_version INTEGER NOT NULL CHECK (schema_version >= 1),
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                base_version INTEGER NOT NULL CHECK (base_version >= 0),
                device_sequence INTEGER NOT NULL CHECK (device_sequence >= 1),
                causal_parent_id TEXT,
                status TEXT NOT NULL CHECK (status IN
                    ('pending', 'applied', 'quarantined', 'expired')),
                result_json TEXT,
                failure_code TEXT,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                committed_at TEXT,
                CHECK ((status = 'applied' AND result_json IS NOT NULL AND committed_at IS NOT NULL)
                    OR status != 'applied')
            )"""
        )
        connection.execute("CREATE INDEX idx_operation_log_status_created ON operation_log(status, created_at)")
        connection.execute("CREATE INDEX idx_operation_log_expiry ON operation_log(status, expires_at)")
        connection.execute(
            "CREATE UNIQUE INDEX idx_operation_log_device_sequence ON operation_log(device_id, device_sequence)"
        )
        connection.execute(
            """CREATE TABLE operation_tombstones (
                domain TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                operation_id TEXT NOT NULL,
                base_version INTEGER NOT NULL CHECK (base_version >= 0),
                device_sequence INTEGER NOT NULL CHECK (device_sequence >= 1),
                created_at TEXT NOT NULL,
                PRIMARY KEY(domain, aggregate_id)
            )"""
        )
        connection.execute("INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)", ("schema_version", "9"))
        connection.execute("PRAGMA user_version = 9")

    @staticmethod
    def _migrate_v9_to_v10(connection: sqlite3.Connection) -> None:
        """Add local owner credentials, revocable sessions and device enrollment."""
        connection.execute(
            """CREATE TABLE owner_credentials (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                password_hash TEXT NOT NULL,
                failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
                locked_until TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE auth_sessions (
                session_id TEXT PRIMARY KEY,
                token_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_auth_sessions_expiry ON auth_sessions(expires_at, revoked_at)"
        )
        connection.execute(
            """CREATE TABLE trusted_devices (
                device_id TEXT PRIMARY KEY,
                device_name TEXT NOT NULL,
                public_key TEXT NOT NULL,
                key_fingerprint TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (status IN ('pending', 'trusted', 'revoked')),
                created_at TEXT NOT NULL,
                approved_at TEXT,
                revoked_at TEXT,
                last_seen_at TEXT
            )"""
        )
        connection.execute(
            """CREATE TABLE pairing_codes (
                code_hash TEXT PRIMARY KEY,
                challenge TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                consumed_at TEXT,
                claimed_device_id TEXT
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_pairing_codes_expiry ON pairing_codes(expires_at, consumed_at)"
        )
        connection.execute(
            """CREATE TABLE identity_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL CHECK (event_type IN
                    ('device_claimed', 'device_approved', 'device_revoked')),
                actor TEXT NOT NULL CHECK (actor IN ('device', 'owner')),
                device_id TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_identity_events_device ON identity_events(device_id, event_id)"
        )
        connection.execute(
            """CREATE TRIGGER identity_events_no_update
               BEFORE UPDATE ON identity_events
               BEGIN SELECT RAISE(ABORT, 'identity_events is append-only'); END"""
        )
        connection.execute(
            """CREATE TRIGGER identity_events_no_delete
               BEFORE DELETE ON identity_events
               BEGIN SELECT RAISE(ABORT, 'identity_events is append-only'); END"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "10"),
        )
        connection.execute("PRAGMA user_version = 10")

    @staticmethod
    def _migrate_v10_to_v11(connection: sqlite3.Connection) -> None:
        """Index the stable keyset order used by trusted-device inventory pages."""
        connection.execute(
            "CREATE INDEX idx_trusted_devices_created_device "
            "ON trusted_devices(created_at, device_id)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "11"),
        )
        connection.execute("PRAGMA user_version = 11")

    @staticmethod
    def _migrate_v11_to_v12(connection: sqlite3.Connection) -> None:
        """Associate owner sessions with a stable local Desktop installation."""
        connection.execute("ALTER TABLE auth_sessions ADD COLUMN client_id TEXT")
        connection.execute(
            "CREATE INDEX idx_auth_sessions_client "
            "ON auth_sessions(client_id, revoked_at, expires_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "12"),
        )
        connection.execute("PRAGMA user_version = 12")

    @staticmethod
    def _migrate_v12_to_v13(connection: sqlite3.Connection) -> None:
        """Add device-bound short-lived sessions and one-time proof challenges."""
        connection.execute(
            """CREATE TABLE device_sessions (
                session_id TEXT PRIMARY KEY,
                owner_id INTEGER NOT NULL REFERENCES owner_credentials(singleton_id) ON DELETE RESTRICT,
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                token_hash TEXT NOT NULL UNIQUE,
                scopes_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                replaced_by_session_id TEXT REFERENCES device_sessions(session_id) ON DELETE RESTRICT,
                CHECK (replaced_by_session_id IS NULL OR replaced_by_session_id != session_id)
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_device_sessions_device_expiry "
            "ON device_sessions(device_id, revoked_at, expires_at)"
        )
        connection.execute(
            "CREATE INDEX idx_device_sessions_expiry "
            "ON device_sessions(expires_at, revoked_at)"
        )
        connection.execute(
            """CREATE TABLE device_auth_challenges (
                challenge_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                purpose TEXT NOT NULL CHECK (purpose IN ('issue', 'renew')),
                nonce TEXT NOT NULL,
                session_id TEXT REFERENCES device_sessions(session_id) ON DELETE RESTRICT,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                consumed_at TEXT,
                CHECK ((purpose = 'issue' AND session_id IS NULL)
                    OR (purpose = 'renew' AND session_id IS NOT NULL))
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_device_auth_challenges_device_expiry "
            "ON device_auth_challenges(device_id, expires_at, consumed_at)"
        )
        connection.execute(
            """CREATE TABLE device_session_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL CHECK (event_type IN ('issued', 'renewed', 'revoked')),
                actor TEXT NOT NULL CHECK (actor IN ('device', 'owner')),
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                session_id TEXT NOT NULL REFERENCES device_sessions(session_id) ON DELETE RESTRICT,
                occurred_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_device_session_events_device "
            "ON device_session_events(device_id, event_id)"
        )
        connection.execute(
            """CREATE TRIGGER device_session_events_no_update
               BEFORE UPDATE ON device_session_events
               BEGIN SELECT RAISE(ABORT, 'device_session_events is append-only'); END"""
        )
        connection.execute(
            """CREATE TRIGGER device_session_events_no_delete
               BEFORE DELETE ON device_session_events
               BEGIN SELECT RAISE(ABORT, 'device_session_events is append-only'); END"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "13"),
        )
        connection.execute("PRAGMA user_version = 13")


    @staticmethod
    def _migrate_v13_to_v14(connection: sqlite3.Connection) -> None:
        """Add explicit owner-controlled per-device business-operation grants."""
        connection.execute(
            """CREATE TABLE device_operation_grants (
                device_id TEXT PRIMARY KEY REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                granted_at TEXT NOT NULL,
                revoked_at TEXT,
                CHECK (revoked_at IS NULL OR revoked_at >= granted_at)
            )"""
        )
        connection.execute(
            """CREATE TABLE shared_entities (
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1),
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(domain, aggregate_id)
            )"""
        )
        connection.execute(
            """CREATE TABLE device_operation_grant_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                action TEXT NOT NULL CHECK (action IN ('granted', 'revoked')),
                actor TEXT NOT NULL CHECK (actor = 'owner'),
                occurred_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_device_operation_grants_active "
            "ON device_operation_grants(device_id, revoked_at)"
        )
        connection.execute(
            """CREATE TRIGGER device_operation_grant_events_no_update
               BEFORE UPDATE ON device_operation_grant_events
               BEGIN SELECT RAISE(ABORT, 'device_operation_grant_events is append-only'); END"""
        )
        connection.execute(
            """CREATE TRIGGER device_operation_grant_events_no_delete
               BEFORE DELETE ON device_operation_grant_events
               BEGIN SELECT RAISE(ABORT, 'device_operation_grant_events is append-only'); END"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "14"),
        )
        connection.execute("PRAGMA user_version = 14")


    @staticmethod
    def _migrate_v15_to_v16(connection: sqlite3.Connection) -> None:
        """Add the durable, globally ordered Bridge change feed."""
        connection.execute(
            """CREATE TABLE shared_change_log (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                change_type TEXT NOT NULL CHECK (change_type IN ('upsert', 'delete')),
                version INTEGER NOT NULL CHECK (version >= 1),
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_shared_change_log_domain_sequence "
            "ON shared_change_log(domain, sequence)"
        )
        connection.execute(
            "CREATE INDEX idx_operation_tombstones_created_at "
            "ON operation_tombstones(created_at)"
        )
        connection.execute(
            """CREATE TABLE shared_change_feed_metadata (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                retained_floor_sequence INTEGER NOT NULL CHECK (retained_floor_sequence >= 1),
                retained_event_count INTEGER NOT NULL DEFAULT 0 CHECK (retained_event_count >= 0),
                retained_payload_bytes INTEGER NOT NULL DEFAULT 0 CHECK (retained_payload_bytes >= 0),
                baseline_required INTEGER NOT NULL DEFAULT 1 CHECK (baseline_required IN (0, 1))
            )"""
        )
        # Every installation takes one atomic snapshot before consuming a new
        # feed, including upgraded databases whose pre-v16 state has no events.
        connection.execute(
            """INSERT INTO shared_change_feed_metadata(
                   singleton_id, retained_floor_sequence, retained_event_count,
                   retained_payload_bytes, baseline_required
               ) VALUES (1, 1, 0, 0, 1)"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "16"),
        )
        connection.execute("PRAGMA user_version = 16")

    @staticmethod
    def _migrate_v14_to_v15(connection: sqlite3.Connection) -> None:
        """Add a separate owner-controlled per-device shared-data read grant."""
        connection.execute(
            """CREATE TABLE IF NOT EXISTS device_shared_read_grants (
                device_id TEXT PRIMARY KEY REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                granted_at TEXT NOT NULL,
                revoked_at TEXT,
                CHECK (revoked_at IS NULL OR revoked_at >= granted_at)
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS device_shared_read_grant_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                action TEXT NOT NULL CHECK (action IN ('granted', 'revoked')),
                actor TEXT NOT NULL CHECK (actor = 'owner'),
                occurred_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_device_shared_read_grants_active "
            "ON device_shared_read_grants(device_id, revoked_at)"
        )
        connection.execute(
            """CREATE TRIGGER IF NOT EXISTS device_shared_read_grant_events_no_update
               BEFORE UPDATE ON device_shared_read_grant_events
               BEGIN SELECT RAISE(ABORT, 'device_shared_read_grant_events is append-only'); END"""
        )
        connection.execute(
            """CREATE TRIGGER IF NOT EXISTS device_shared_read_grant_events_no_delete
               BEFORE DELETE ON device_shared_read_grant_events
               BEGIN SELECT RAISE(ABORT, 'device_shared_read_grant_events is append-only'); END"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "15"),
        )
        connection.execute("PRAGMA user_version = 15")

    @staticmethod
    def _migrate_v16_to_v17(connection: sqlite3.Connection) -> None:
        """Bind Bridge cursors to a durable database-generation identity."""
        connection.execute(
            "ALTER TABLE shared_change_feed_metadata "
            "ADD COLUMN feed_generation TEXT NOT NULL DEFAULT ''"
        )
        connection.execute(
            """UPDATE shared_change_feed_metadata
               SET feed_generation=lower(hex(randomblob(16)))
               WHERE singleton_id=1"""
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "17"),
        )
        connection.execute("PRAGMA user_version = 17")

    @staticmethod
    def _migrate_v17_to_v18(connection: sqlite3.Connection) -> None:
        """Persist only hashed, short-lived, one-use owner action proofs."""
        connection.execute(
            """CREATE TABLE IF NOT EXISTS owner_action_proofs (
                proof_hash TEXT PRIMARY KEY CHECK (length(proof_hash) = 64),
                owner_session_token_hash TEXT NOT NULL CHECK (length(owner_session_token_hash) = 64),
                action TEXT NOT NULL CHECK (action IN ('device.revoke')),
                resource_id TEXT NOT NULL CHECK (length(resource_id) BETWEEN 16 AND 80),
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                consumed_at TEXT,
                CHECK (expires_at > created_at),
                CHECK (consumed_at IS NULL OR consumed_at >= created_at)
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_owner_action_proofs_expiry "
            "ON owner_action_proofs(expires_at, consumed_at)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_owner_action_proofs_scope "
            "ON owner_action_proofs(owner_session_token_hash, action, resource_id, consumed_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "18"),
        )
        connection.execute("PRAGMA user_version = 18")

    @staticmethod
    def _migrate_v18_to_v19(connection: sqlite3.Connection) -> None:
        """Create a stable opaque owner scope for authenticated device sessions."""
        connection.execute(
            "INSERT OR IGNORE INTO core_metadata(key, value) VALUES (?, ?)",
            ("owner_scope_id", "owner_" + secrets.token_urlsafe(24)),
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "19"),
        )
        connection.execute("PRAGMA user_version = 19")

    @staticmethod
    def _migrate_v19_to_v20(connection: sqlite3.Connection) -> None:
        """Add a separate owner-confirmed memory domain with version history."""
        connection.execute(
            """CREATE TABLE owner_memory_entries (
                memory_id TEXT PRIMARY KEY CHECK (length(memory_id) = 32),
                title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 160),
                content TEXT NOT NULL CHECK (length(content) BETWEEN 1 AND 16384),
                source_label TEXT CHECK (source_label IS NULL OR length(source_label) <= 80),
                source_reference TEXT CHECK (source_reference IS NULL OR length(source_reference) <= 512),
                version INTEGER NOT NULL CHECK (version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                deleted_at TEXT
            )"""
        )
        connection.execute(
            """CREATE TABLE owner_memory_versions (
                memory_id TEXT NOT NULL REFERENCES owner_memory_entries(memory_id) ON DELETE CASCADE,
                version INTEGER NOT NULL CHECK (version >= 1),
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                source_label TEXT,
                source_reference TEXT,
                change_type TEXT NOT NULL CHECK (change_type IN ('created','updated','restored','deleted')),
                created_at TEXT NOT NULL,
                PRIMARY KEY(memory_id, version)
            )"""
        )
        connection.execute("CREATE INDEX idx_owner_memory_active_updated ON owner_memory_entries(deleted_at, updated_at DESC, memory_id)")
        connection.execute(
            """CREATE TRIGGER owner_memory_versions_no_update
               BEFORE UPDATE ON owner_memory_versions
               BEGIN SELECT RAISE(ABORT, 'owner memory versions are immutable'); END"""
        )
        connection.execute("INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)", ("schema_version", "20"))
        connection.execute("PRAGMA user_version = 20")
    @staticmethod
    def _migrate_v20_to_v21(connection: sqlite3.Connection) -> None:
        """Persist cooperative cancellation intent without widening legacy task CHECK constraints."""
        task_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(tasks)")
        }
        if "cancel_requested_at" not in task_columns:
            connection.execute("ALTER TABLE tasks ADD COLUMN cancel_requested_at TEXT")
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "21"),
        )
        connection.execute("PRAGMA user_version = 21")

    @staticmethod
    def _migrate_v21_to_v22(connection: sqlite3.Connection) -> None:
        """Bind pending operation records to a local Core Lite policy revision."""
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(operation_log)")
        }
        if "policy_revision" not in columns:
            connection.execute(
                "ALTER TABLE operation_log ADD COLUMN policy_revision INTEGER NOT NULL DEFAULT 0 CHECK (policy_revision >= 0)"
            )
        # Pending operations admitted before revision binding cannot be
        # grandfathered into the new policy epoch. Force a fresh admission.
        connection.execute(
            """UPDATE operation_log
               SET status='quarantined', failure_code='policy_version_mismatch'
               WHERE status='pending'"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS policy_revision_state (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                revision INTEGER NOT NULL CHECK (revision >= 1),
                ruleset_revision INTEGER NOT NULL CHECK (ruleset_revision >= 1)
            )"""
        )
        connection.execute(
            "INSERT OR IGNORE INTO policy_revision_state(singleton_id, revision, ruleset_revision) VALUES (1, 1, ?)",
            (POLICY_RULESET_REVISION,),
        )
        trigger_sql = (
            """CREATE TRIGGER IF NOT EXISTS policy_revision_owner_credentials_insert
               AFTER INSERT ON owner_credentials
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_owner_credentials_update
               AFTER UPDATE OF password_hash, locked_until ON owner_credentials
               WHEN OLD.password_hash IS NOT NEW.password_hash OR OLD.locked_until IS NOT NEW.locked_until
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_trusted_devices_insert
               AFTER INSERT ON trusted_devices
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_trusted_devices_update
               AFTER UPDATE OF status, public_key, key_fingerprint, revoked_at ON trusted_devices
               WHEN OLD.status IS NOT NEW.status OR OLD.public_key IS NOT NEW.public_key
                 OR OLD.key_fingerprint IS NOT NEW.key_fingerprint OR OLD.revoked_at IS NOT NEW.revoked_at
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_operation_grant_insert
               AFTER INSERT ON device_operation_grants
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_operation_grant_update
               AFTER UPDATE OF granted_at, revoked_at ON device_operation_grants
               WHEN OLD.granted_at IS NOT NEW.granted_at OR OLD.revoked_at IS NOT NEW.revoked_at
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_shared_read_grant_insert
               AFTER INSERT ON device_shared_read_grants
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
            """CREATE TRIGGER IF NOT EXISTS policy_revision_shared_read_grant_update
               AFTER UPDATE OF granted_at, revoked_at ON device_shared_read_grants
               WHEN OLD.granted_at IS NOT NEW.granted_at OR OLD.revoked_at IS NOT NEW.revoked_at
               BEGIN UPDATE policy_revision_state SET revision=revision+1 WHERE singleton_id=1; END""",
        )
        for statement in trigger_sql:
            connection.execute(statement)
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "22"),
        )
        connection.execute("PRAGMA user_version = 22")

    @staticmethod
    def _migrate_v22_to_v23(connection: sqlite3.Connection) -> None:
        """Persist the immutable seven-day absolute expiry for each session family."""
        for table in ("auth_sessions", "device_sessions"):
            columns = {
                row["name"] for row in connection.execute(f"PRAGMA table_info({table})")
            }
            if "absolute_expires_at" not in columns:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN absolute_expires_at TEXT"
                )
            rows = connection.execute(
                f"SELECT session_id, created_at, absolute_expires_at FROM {table}"
            ).fetchall()
            for row in rows:
                existing = row["absolute_expires_at"]
                if isinstance(existing, str) and existing:
                    continue
                created_at = row["created_at"]
                if table == "device_sessions":
                    # A v22 replacement row has a newer created_at than its
                    # original session family. Walk the reverse replacement
                    # chain so migration does not grant a fresh seven days.
                    current_id = str(row["session_id"])
                    seen_ids = {current_id}
                    while True:
                        parents = connection.execute(
                            """SELECT session_id, created_at FROM device_sessions
                               WHERE replaced_by_session_id=?""",
                            (current_id,),
                        ).fetchall()
                        if not parents:
                            break
                        if len(parents) != 1:
                            raise RuntimeError(
                                "Device session replacement lineage is ambiguous"
                            )
                        parent = parents[0]
                        parent_id = str(parent["session_id"])
                        if parent_id in seen_ids:
                            raise RuntimeError(
                                "Device session replacement lineage contains a cycle"
                            )
                        seen_ids.add(parent_id)
                        current_id = parent_id
                        created_at = parent["created_at"]
                if not isinstance(created_at, str) or not created_at:
                    raise RuntimeError(
                        f"Cannot backfill absolute expiry for {table} session"
                    )
                try:
                    created = datetime.fromisoformat(
                        created_at.replace("Z", "+00:00")
                    )
                except ValueError as error:
                    raise RuntimeError(
                        f"Cannot parse created_at for {table} session absolute expiry"
                    ) from error
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                absolute_expires_at = (
                    created + timedelta(days=7)
                ).isoformat(timespec="microseconds").replace("+00:00", "Z")
                connection.execute(
                    f"UPDATE {table} SET absolute_expires_at=? WHERE session_id=?",
                    (absolute_expires_at, row["session_id"]),
                )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_auth_sessions_absolute_expiry "
            "ON auth_sessions(absolute_expires_at, revoked_at)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_device_sessions_absolute_expiry "
            "ON device_sessions(absolute_expires_at, revoked_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "23"),
        )
        connection.execute("PRAGMA user_version = 23")


    @staticmethod
    def _migrate_v23_to_v24(connection: sqlite3.Connection) -> None:
        """Persist bounded, owner-session-bound planned Device key rotations."""
        connection.execute(
            """CREATE TABLE IF NOT EXISTS device_key_rotations (
                rotation_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                old_key_fingerprint TEXT NOT NULL,
                new_public_key TEXT NOT NULL,
                new_key_fingerprint TEXT NOT NULL,
                owner_session_token_hash TEXT NOT NULL,
                policy_revision INTEGER NOT NULL CHECK (policy_revision >= 1),
                nonce TEXT NOT NULL,
                signing_message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN
                    ('pending', 'proofed', 'committed', 'cancelled', 'expired')),
                proofed_at TEXT,
                committed_at TEXT,
                cancelled_at TEXT
            )"""
        )
        connection.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_device_key_rotations_active_device
               ON device_key_rotations(device_id)
               WHERE status IN ('pending', 'proofed')"""
        )
        connection.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_device_key_rotations_active_fingerprint
               ON device_key_rotations(new_key_fingerprint)
               WHERE status IN ('pending', 'proofed')"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_device_key_rotations_expiry ON device_key_rotations(status, expires_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "24"),
        )
        connection.execute("PRAGMA user_version = 24")

    @staticmethod
    def _migrate_v24_to_v25(connection: sqlite3.Connection) -> None:
        """Persist bounded one-use Owner Step-up proofs for the two R2 Device grants."""
        connection.execute(
            """CREATE TABLE IF NOT EXISTS device_grant_step_up_proofs (
                proof_hash TEXT PRIMARY KEY CHECK (length(proof_hash) = 64),
                owner_session_token_hash TEXT NOT NULL CHECK (length(owner_session_token_hash) = 64),
                action TEXT NOT NULL CHECK (action IN
                    ('device.operations_write', 'device.shared_read')),
                device_id TEXT NOT NULL REFERENCES trusted_devices(device_id) ON DELETE RESTRICT,
                policy_revision INTEGER NOT NULL CHECK (policy_revision >= 1),
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                monotonic_created_at REAL NOT NULL DEFAULT 0.0,
                monotonic_expires_at REAL NOT NULL DEFAULT 0.0,
                consumed_at TEXT,
                CHECK (expires_at > created_at),
                CHECK (consumed_at IS NULL OR consumed_at >= created_at)
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_device_grant_step_up_expiry "
            "ON device_grant_step_up_proofs(expires_at, consumed_at)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_device_grant_step_up_scope "
            "ON device_grant_step_up_proofs(owner_session_token_hash, action, device_id, consumed_at)"
        )
        connection.execute(
            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
            ("schema_version", "25"),
        )
        connection.execute("PRAGMA user_version = 25")

    @staticmethod
    def _ensure_policy_revision_state(connection: sqlite3.Connection) -> None:
        """Advance the local policy epoch when the code-owned ruleset version changes."""
        row = connection.execute(
            "SELECT revision, ruleset_revision FROM policy_revision_state WHERE singleton_id=1"
        ).fetchone()
        if row is None:
            raise RuntimeError("Core Lite policy revision state is unavailable")
        try:
            revision = int(row["revision"])
            stored_ruleset = int(row["ruleset_revision"])
        except (TypeError, ValueError, OverflowError) as error:
            raise RuntimeError("Core Lite policy revision state is invalid") from error
        if revision < 1 or stored_ruleset < 1:
            raise RuntimeError("Core Lite policy revision state is invalid")
        if stored_ruleset > POLICY_RULESET_REVISION:
            raise RuntimeError("Core Lite policy ruleset is older than stored database state")
        if stored_ruleset < POLICY_RULESET_REVISION:
            connection.execute(
                """UPDATE policy_revision_state
                   SET revision=revision+?, ruleset_revision=?
                   WHERE singleton_id=1""",
                (POLICY_RULESET_REVISION - stored_ruleset, POLICY_RULESET_REVISION),
            )

    @staticmethod
    def _ensure_task_chronology_index(connection: sqlite3.Connection) -> None:
        """Create the task-list performance index without changing data schema version."""
        task_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(tasks)")
        }
        # The index is an idempotent performance optimization, not a data-format
        # migration. Minimal legacy fixtures may not yet have created_at.
        if {"created_at", "task_id"}.issubset(task_columns):
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_created_task "
                "ON tasks(created_at DESC, task_id DESC)"
            )

    def initialize(self) -> None:
        deadline = time.monotonic() + INITIALIZATION_TIMEOUT_SECONDS
        while True:
            try:
                with self.connection(timeout=0.0) as connection:
                    def apply_remaining_busy_timeout() -> None:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError(
                                "SQLite initialization exceeded its startup deadline"
                            )
                        timeout_ms = max(1, int(remaining * 1000))
                        connection.execute(f"PRAGMA busy_timeout = {timeout_ms}")

                    current_version = int(
                        connection.execute("PRAGMA user_version").fetchone()[0]
                    )
                    if current_version < 0:
                        raise RuntimeError("Database schema version is invalid")
                    if current_version > SCHEMA_VERSION:
                        raise RuntimeError("Database schema is newer than this Core version")

                    apply_remaining_busy_timeout()
                    mode = connection.execute("PRAGMA journal_mode = WAL").fetchone()[0]
                    if str(mode).lower() != "wal":
                        raise RuntimeError("SQLite WAL mode could not be enabled")

                    # Acquire the writer lock before re-reading the schema version.
                    # This serializes concurrent first starts across processes.
                    apply_remaining_busy_timeout()
                    connection.execute("BEGIN IMMEDIATE")
                    current_version = int(
                        connection.execute("PRAGMA user_version").fetchone()[0]
                    )
                    if current_version < 0:
                        raise RuntimeError("Database schema version is invalid")
                    if current_version > SCHEMA_VERSION:
                        raise RuntimeError("Database schema is newer than this Core version")

                    if current_version == 0:
                        connection.execute(
                            """
                            CREATE TABLE IF NOT EXISTS core_metadata (
                                key TEXT PRIMARY KEY,
                                value TEXT NOT NULL
                            )
                            """
                        )
                        connection.execute(
                            "INSERT OR REPLACE INTO core_metadata(key, value) VALUES (?, ?)",
                            ("schema_version", "1"),
                        )
                        connection.execute("PRAGMA user_version = 1")
                        current_version = 1

                    if current_version == 1:
                        self._migrate_v1_to_v2(connection)
                        current_version = 2
                    if current_version == 2:
                        self._migrate_v2_to_v3(connection)
                        current_version = 3
                    if current_version == 3:
                        self._migrate_v3_to_v4(connection)
                        current_version = 4
                    if current_version == 4:
                        self._migrate_v4_to_v5(connection)
                        current_version = 5
                    if current_version == 5:
                        self._migrate_v5_to_v6(connection)
                        current_version = 6
                    if current_version == 6:
                        self._migrate_v6_to_v7(connection)
                        current_version = 7
                    if current_version == 7:
                        self._migrate_v7_to_v8(connection)
                        current_version = 8
                    if current_version == 8:
                        self._migrate_v8_to_v9(connection)
                        current_version = 9
                    if current_version == 9:
                        self._migrate_v9_to_v10(connection)
                        current_version = 10
                    if current_version == 10:
                        self._migrate_v10_to_v11(connection)
                        current_version = 11
                    if current_version == 11:
                        self._migrate_v11_to_v12(connection)
                        current_version = 12
                    if current_version == 12:
                        self._migrate_v12_to_v13(connection)
                        current_version = 13
                    if current_version == 13:
                        self._migrate_v13_to_v14(connection)
                        current_version = 14
                    if current_version == 14:
                        self._migrate_v14_to_v15(connection)
                        current_version = 15
                    if current_version == 15:
                        self._migrate_v15_to_v16(connection)
                        current_version = 16
                    if current_version == 16:
                        self._migrate_v16_to_v17(connection)
                        current_version = 17
                    if current_version == 17:
                        self._migrate_v17_to_v18(connection)
                        current_version = 18
                    if current_version == 18:
                        self._migrate_v18_to_v19(connection)
                        current_version = 19
                    if current_version == 19:
                        self._migrate_v19_to_v20(connection)
                        current_version = 20
                    if current_version == 20:
                        self._migrate_v20_to_v21(connection)
                        current_version = 21
                    if current_version == 21:
                        self._migrate_v21_to_v22(connection)
                        current_version = 22
                    if current_version == 22:
                        self._migrate_v22_to_v23(connection)
                        current_version = 23
                    if current_version == 23:
                        self._migrate_v23_to_v24(connection)
                        current_version = 24
                    if current_version == 24:
                        self._migrate_v24_to_v25(connection)
                        current_version = 25

                    self._ensure_policy_revision_state(connection)

                    # This index is safe to ensure on every startup and does not
                    # invalidate existing v20 backup/restore compatibility.
                    self._ensure_task_chronology_index(connection)
                return
            except sqlite3.OperationalError as error:
                message = str(error).lower()
                if not any(token in message for token in ("locked", "busy")):
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "SQLite initialization remained busy past its startup deadline"
                    ) from error
                time.sleep(0.1)

    def check_ready(self) -> bool:
        try:
            if not self.path.is_file():
                return False
            connection = self._connect(readonly=True)
            try:
                version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if version != SCHEMA_VERSION:
                    return False
                row = connection.execute(
                    "SELECT value FROM core_metadata WHERE key = ?",
                    ("schema_version",),
                ).fetchone()
                if row is None or row["value"] != str(SCHEMA_VERSION):
                    return False
                policy_state = connection.execute(
                    "SELECT revision, ruleset_revision FROM policy_revision_state WHERE singleton_id=1"
                ).fetchone()
                if (
                    policy_state is None
                    or int(policy_state["revision"]) < 1
                    or int(policy_state["ruleset_revision"]) != POLICY_RULESET_REVISION
                ):
                    return False
                for table in ("auth_sessions", "device_sessions"):
                    columns = {
                        row["name"]
                        for row in connection.execute(f"PRAGMA table_info({table})")
                    }
                    if "absolute_expires_at" not in columns:
                        return False
                    incomplete_expiry = connection.execute(
                        f"""SELECT 1 FROM {table}
                            WHERE absolute_expires_at IS NULL
                               OR absolute_expires_at='' LIMIT 1"""
                    ).fetchone()
                    if incomplete_expiry is not None:
                        return False
                proof_store = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='device_grant_step_up_proofs'"
                ).fetchone()
                if proof_store is None:
                    return False
                memory_integrity = connection.execute(
                    """SELECT 1
                       FROM owner_memory_entries AS entry
                       LEFT JOIN (
                           SELECT memory_id, COUNT(*) AS version_count,
                                  MIN(version) AS min_version, MAX(version) AS max_version
                           FROM owner_memory_versions GROUP BY memory_id
                       ) AS history ON history.memory_id = entry.memory_id
                       LEFT JOIN owner_memory_versions AS latest
                         ON latest.memory_id = entry.memory_id AND latest.version = entry.version
                       LEFT JOIN owner_memory_versions AS first
                         ON first.memory_id = entry.memory_id AND first.version = 1
                       WHERE history.memory_id IS NULL
                          OR history.version_count != entry.version
                          OR history.min_version != 1
                          OR history.max_version != entry.version
                          OR latest.memory_id IS NULL
                          OR first.memory_id IS NULL
                          OR first.change_type != 'created'
                          OR entry.title IS NOT latest.title
                          OR entry.content IS NOT latest.content
                          OR entry.source_label IS NOT latest.source_label
                          OR entry.source_reference IS NOT latest.source_reference
                          OR entry.created_at IS NOT first.created_at
                          OR entry.updated_at IS NOT latest.created_at
                          OR (entry.deleted_at IS NULL AND latest.change_type = 'deleted')
                          OR (entry.deleted_at IS NOT NULL AND latest.change_type != 'deleted')
                       LIMIT 1"""
                ).fetchone()
                if memory_integrity is not None:
                    return False
                orphaned_history = connection.execute(
                    """SELECT 1 FROM owner_memory_versions AS history
                       LEFT JOIN owner_memory_entries AS entry
                         ON entry.memory_id = history.memory_id
                       WHERE entry.memory_id IS NULL LIMIT 1"""
                ).fetchone()
                return orphaned_history is None
            finally:
                connection.close()
        except (OSError, sqlite3.Error, RuntimeError, ValueError):
            return False
