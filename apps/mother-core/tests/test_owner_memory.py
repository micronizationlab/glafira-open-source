from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.encrypted_backup import create_encrypted_backup, generate_recovery_key, restore_encrypted_backup
from glafira_core.owner_memory import MemoryConflict, MemoryNotFound, OwnerMemoryRepository


class OwnerMemoryRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.database = Database(self.root / "core.sqlite3")
        self.database.initialize()
        self.repository = OwnerMemoryRepository(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_v19_database_migrates_to_v20_without_touching_existing_rows(self) -> None:
        with self.database.connection() as connection:
            connection.execute("DROP TABLE owner_memory_versions")
            connection.execute("DROP TABLE owner_memory_entries")
            connection.execute("UPDATE core_metadata SET value='19' WHERE key='schema_version'")
            connection.execute("PRAGMA user_version=19")
        self.database.initialize()
        self.assertTrue(self.database.check_ready())
        self.assertEqual(SCHEMA_VERSION, 22)
        with self.database.connection() as connection:
            self.assertIsNotNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_memory_entries'"
            ).fetchone())
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 22)

    def test_create_update_version_history_and_rollback_are_transactional(self) -> None:
        created = self.repository.create(
            title="Deployment notes",
            content="Keep the previous generation until explicit confirmation.",
            source_label="owner note",
            source_reference="issue:303",
        )
        self.assertEqual(created.version, 1)
        updated = self.repository.update(
            created.memory_id,
            expected_version=1,
            title="Deployment notes",
            content="Keep the previous generation and verify health first.",
            source_label="owner note",
            source_reference="issue:303",
        )
        self.assertEqual(updated.version, 2)
        restored = self.repository.rollback(
            created.memory_id, expected_version=2, target_version=1
        )
        self.assertEqual(restored.version, 3)
        self.assertIn("explicit confirmation", restored.content)
        versions = self.repository.versions(created.memory_id)
        self.assertEqual([item.version for item in versions], [3, 2, 1])
        self.assertEqual(versions[0].change_type, "restored")
        self.assertEqual(versions[2].change_type, "created")
        with self.database.connection() as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE owner_memory_versions SET content='rewritten' WHERE memory_id=? AND version=1",
                    (created.memory_id,),
                )

    def test_stale_update_and_missing_version_fail_without_mutation(self) -> None:
        created = self.repository.create(title="A", content="first")
        self.repository.update(
            created.memory_id, expected_version=1, title="A", content="second"
        )
        with self.assertRaises(MemoryConflict):
            self.repository.update(
                created.memory_id, expected_version=1, title="A", content="stale"
            )
        with self.assertRaises(MemoryNotFound):
            self.repository.rollback(
                created.memory_id, expected_version=2, target_version=99
            )
        self.assertEqual(self.repository.get(created.memory_id).content, "second")
        self.assertEqual(len(self.repository.versions(created.memory_id)), 2)

    def test_soft_delete_is_recoverable_and_purge_requires_distinct_confirmation(self) -> None:
        created = self.repository.create(title="Private", content="retained until purge")
        with self.assertRaises(MemoryConflict):
            self.repository.purge(
                created.memory_id, expected_version=1,
                confirmation="PERMANENTLY PURGE",
            )
        deleted = self.repository.delete(created.memory_id, expected_version=1)
        self.assertEqual(deleted.version, 2)
        self.assertIsNotNone(deleted.deleted_at)
        self.assertEqual(self.repository.list(), ())
        with self.assertRaises(MemoryNotFound):
            self.repository.get(created.memory_id)
        with self.assertRaises(ValueError):
            self.repository.purge(
                created.memory_id, expected_version=2, confirmation="yes"
            )
        restored = self.repository.rollback(
            created.memory_id, expected_version=2, target_version=1
        )
        self.assertIsNone(restored.deleted_at)
        deleted_again = self.repository.delete(
            created.memory_id, expected_version=3
        )
        self.repository.purge(
            created.memory_id, expected_version=deleted_again.version,
            confirmation="PERMANENTLY PURGE",
        )
        with self.assertRaises(MemoryNotFound):
            self.repository.get(created.memory_id, include_deleted=True)
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM owner_memory_versions WHERE memory_id=?",
                (created.memory_id,),
            ).fetchone()[0], 0)

    def test_literal_search_and_bounds(self) -> None:
        backslash = chr(92)
        self.repository.create(
            title="Percent % marker", content=f"literal _ and backslash {backslash}"
        )
        self.repository.create(title="Another", content="unrelated")
        self.assertEqual(len(self.repository.list(query="%")), 1)
        self.assertEqual(len(self.repository.list(query="_")), 1)
        self.assertEqual(len(self.repository.list(query=backslash)), 1)
        with self.assertRaises(ValueError):
            self.repository.list(query="x" * 129)
        with self.assertRaises(ValueError):
            self.repository.list(limit=101)
        with self.assertRaises(ValueError):
            self.repository.create(title="x" * 161, content="body")
        with self.assertRaises(ValueError):
            self.repository.create(title="valid", content="x" * 16_385)

    def test_core_readiness_fails_closed_on_inconsistent_memory_history(self) -> None:
        created = self.repository.create(title="Integrity", content="version one")
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE owner_memory_entries SET content='unversioned mutation' WHERE memory_id=?",
                (created.memory_id,),
            )
        self.assertFalse(self.database.check_ready())

    def test_encrypted_backup_restore_round_trips_memory_and_all_versions(self) -> None:
        created = self.repository.create(title="Restore record", content="version one")
        self.repository.update(
            created.memory_id, expected_version=1,
            title="Restore record", content="version two",
        )
        archive = self.root / "backup.glafira"
        key = generate_recovery_key()
        create_encrypted_backup(self.database.path, archive, key)
        restored_path = self.root / "restore" / "core.sqlite3"
        restored_path.parent.mkdir()
        restore_encrypted_backup(archive, restored_path, key)
        restored_database = Database(restored_path)
        self.assertTrue(restored_database.check_ready())
        restored_repository = OwnerMemoryRepository(restored_database)
        restored = restored_repository.get(created.memory_id)
        self.assertEqual(restored.version, 2)
        self.assertEqual(restored.content, "version two")
        versions = restored_repository.versions(created.memory_id)
        self.assertEqual([v.content for v in versions], ["version two", "version one"])
        with restored_database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
