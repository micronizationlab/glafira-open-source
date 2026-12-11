from __future__ import annotations

import hashlib
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from glafira_core.backup import create_sqlite_backup, restore_sqlite_backup


class SQLiteSnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.source = self.root / "core.sqlite3"
        connection = sqlite3.connect(self.source)
        try:
            connection.execute("CREATE TABLE records (record_id TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO records VALUES ('one', 'preserve me')")
            connection.execute("PRAGMA user_version = 13")
            connection.commit()
        finally:
            connection.close()

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_backup_is_verified_and_preserves_data_and_schema_version(self) -> None:
        destination = self.root / "snapshots" / "daily.sqlite3"
        destination.parent.mkdir()
        snapshot = create_sqlite_backup(self.source, destination)

        self.assertEqual(snapshot.path, destination.resolve())
        self.assertEqual(snapshot.schema_version, 13)
        self.assertGreater(snapshot.size_bytes, 0)
        self.assertEqual(len(snapshot.sha256), 64)
        self.assertEqual(hashlib.sha256(destination.read_bytes()).hexdigest(), snapshot.sha256)
        with closing(sqlite3.connect(destination)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("SELECT value FROM records WHERE record_id='one'").fetchone()[0], "preserve me")
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 13)

    def test_backup_includes_committed_wal_content(self) -> None:
        connection = sqlite3.connect(self.source)
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA wal_autocheckpoint = 0")
            connection.execute("INSERT INTO records VALUES ('wal', 'committed in WAL')")
            connection.commit()

            destination = self.root / "wal-snapshot.sqlite3"
            create_sqlite_backup(self.source, destination)

            with closing(sqlite3.connect(destination)) as snapshot:
                rows = snapshot.execute(
                    "SELECT record_id, value FROM records ORDER BY record_id"
                ).fetchall()
            self.assertEqual(
                rows,
                [("one", "preserve me"), ("wal", "committed in WAL")],
            )
        finally:
            connection.close()

    def test_restore_copies_backup_to_a_new_target_without_overwriting_source(self) -> None:
        backup = self.root / "verified-backup.sqlite3"
        restored = self.root / "restored" / "core.sqlite3"
        restored.parent.mkdir()
        create_sqlite_backup(self.source, backup)

        result = restore_sqlite_backup(backup, restored)

        self.assertEqual(result.schema_version, 13)
        with closing(sqlite3.connect(restored)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("SELECT value FROM records").fetchone()[0], "preserve me")
        with closing(sqlite3.connect(backup)) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)

    def test_existing_destination_is_never_overwritten(self) -> None:
        destination = self.root / "existing.sqlite3"
        destination.write_bytes(b"keep this file")

        with self.assertRaises(FileExistsError):
            create_sqlite_backup(self.source, destination)

        self.assertEqual(destination.read_bytes(), b"keep this file")

    def test_corrupt_source_is_rejected_and_no_destination_is_published(self) -> None:
        corrupt = self.root / "corrupt.sqlite3"
        corrupt.write_bytes(b"not a SQLite database")
        destination = self.root / "should-not-exist.sqlite3"

        with self.assertRaises(sqlite3.DatabaseError):
            create_sqlite_backup(corrupt, destination)

        self.assertFalse(destination.exists())
        self.assertEqual(
            [item.name for item in self.root.iterdir()],
            ["core.sqlite3", "corrupt.sqlite3"],
        )

    def test_source_and_destination_must_be_different(self) -> None:
        with self.assertRaisesRegex(ValueError, "different files"):
            create_sqlite_backup(self.source, self.source)

    def test_destination_directory_must_already_exist(self) -> None:
        with self.assertRaises(FileNotFoundError):
            create_sqlite_backup(self.source, self.root / "missing" / "backup.sqlite3")

    def test_missing_source_is_rejected(self) -> None:
        with self.assertRaises(FileNotFoundError):
            create_sqlite_backup(self.root / "missing.sqlite3", self.root / "backup.sqlite3")


if __name__ == "__main__":
    unittest.main()



class EncryptedSQLiteSnapshotTests(SQLiteSnapshotTests):
    def setUp(self) -> None:
        super().setUp()
        from glafira_core.backup import generate_recovery_key
        self.recovery_key = generate_recovery_key()

    def test_encrypted_backup_contains_no_plaintext_and_restores_exact_data(self) -> None:
        from glafira_core.backup import create_encrypted_sqlite_backup, restore_encrypted_sqlite_backup

        backup = self.root / "encrypted" / "daily.glbackup"
        backup.parent.mkdir()
        result = create_encrypted_sqlite_backup(self.source, backup, self.recovery_key)

        self.assertEqual(result.schema_version, 13)
        self.assertEqual(result.size_bytes, backup.stat().st_size)
        self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), result.sha256)
        self.assertNotIn(b"preserve me", backup.read_bytes())

        restored_dir = self.root / "restored"
        restored_dir.mkdir()
        restored = restored_dir / "core.sqlite3"
        restored_result = restore_encrypted_sqlite_backup(backup, restored, self.recovery_key)
        self.assertEqual(restored_result.schema_version, 13)
        with closing(sqlite3.connect(restored)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE record_id='one'").fetchone()[0],
                "preserve me",
            )

    def test_wrong_recovery_key_fails_without_publishing_restore(self) -> None:
        from glafira_core.backup import create_encrypted_sqlite_backup, generate_recovery_key, restore_encrypted_sqlite_backup

        backup = self.root / "backup.glbackup"
        create_encrypted_sqlite_backup(self.source, backup, self.recovery_key)
        destination = self.root / "wrong-key.sqlite3"
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            restore_encrypted_sqlite_backup(backup, destination, generate_recovery_key())
        self.assertFalse(destination.exists())

    def test_tampered_archive_fails_authentication_without_partial_restore(self) -> None:
        from glafira_core.backup import create_encrypted_sqlite_backup, restore_encrypted_sqlite_backup

        backup = self.root / "tampered.glbackup"
        create_encrypted_sqlite_backup(self.source, backup, self.recovery_key)
        data = bytearray(backup.read_bytes())
        data[-1] ^= 0x01
        backup.write_bytes(data)
        destination = self.root / "tampered-restore.sqlite3"
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            restore_encrypted_sqlite_backup(backup, destination, self.recovery_key)
        self.assertFalse(destination.exists())

    def test_encrypted_backup_refuses_existing_destination(self) -> None:
        from glafira_core.backup import create_encrypted_sqlite_backup

        destination = self.root / "existing.glbackup"
        destination.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            create_encrypted_sqlite_backup(self.source, destination, self.recovery_key)
        self.assertEqual(destination.read_bytes(), b"keep")

    def test_recovery_key_is_random_and_has_expected_encoded_length(self) -> None:
        from glafira_core.backup import generate_recovery_key

        first = generate_recovery_key()
        second = generate_recovery_key()
        self.assertEqual(len(first), 43)
        self.assertNotEqual(first, second)
