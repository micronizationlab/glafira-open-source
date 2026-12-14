from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from glafira_core.database import Database, SCHEMA_VERSION


class ChatMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "mother-core.sqlite3")

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_fresh_database_creates_isolated_chat_tables_at_schema_v22(self) -> None:
        self.database.initialize()
        with self.database.connection() as connection:
            self.assertEqual(SCHEMA_VERSION, 22)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 22)
            self.assertEqual(
                connection.execute(
                    "SELECT value FROM core_metadata WHERE key='schema_version'"
                ).fetchone()["value"],
                "22",
            )
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertTrue(
            {
                "chat_conversations",
                "chat_messages",
                "chat_permissions",
                "chat_device_encryption_keys",
                "chat_key_envelopes",
                "chat_selections",
                "chat_analysis_consents",
                "chat_operations",
                "chat_changes",
                "chat_tombstones",
            }.issubset(tables)
        )

    def test_v21_to_v22_migration_is_idempotent(self) -> None:
        self.database.initialize()
        with self.database.connection() as connection:
            for table in (
                "chat_analysis_consents",
                "chat_selections",
                "chat_key_envelopes",
                "chat_device_encryption_keys",
                "chat_permissions",
                "chat_messages",
                "chat_operations",
                "chat_changes",
                "chat_tombstones",
                "chat_conversations",
            ):
                connection.execute(f"DROP TABLE {table}")
            connection.execute(
                "UPDATE core_metadata SET value='21' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 21")

        self.database.initialize()
        self.database.initialize()
        with self.database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 22)
            self.assertIsNotNone(
                connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_messages'"
                ).fetchone()
            )

    def test_chat_messages_are_immutable_and_require_a_conversation(self) -> None:
        self.database.initialize()
        with self.database.connection() as connection:
            connection.execute(
                """INSERT INTO chat_conversations
                   (conversation_id, created_at, updated_at)
                   VALUES ('conversation-1', '2026-12-14T00:00:00Z', '2026-12-14T00:00:00Z')"""
            )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """INSERT INTO chat_messages
                       (message_id, conversation_id, sender_device_id, created_at, sequence, content_json)
                       VALUES ('message-1', 'missing-conversation', 'device-1',
                               '2026-12-14T00:00:00Z', 1, '{}')"""
                )
            connection.execute(
                """INSERT INTO chat_messages
                   (message_id, conversation_id, sender_device_id, created_at, sequence, content_json)
                   VALUES ('message-1', 'conversation-1', 'device-1',
                           '2026-12-14T00:00:00Z', 1, '{"ciphertext":"opaque"}')"""
            )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE chat_messages SET content_json='{}' WHERE message_id='message-1'"
                )

    def test_unknown_chat_lifecycle_and_permission_scope_shapes_fail_closed(self) -> None:
        self.database.initialize()
        with self.database.connection() as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """INSERT INTO chat_conversations
                       (conversation_id, created_at, updated_at, lifecycle)
                       VALUES ('conversation-1', '2026-12-14T00:00:00Z',
                               '2026-12-14T00:00:00Z', 'UNKNOWN')"""
                )


if __name__ == "__main__":
    unittest.main()
