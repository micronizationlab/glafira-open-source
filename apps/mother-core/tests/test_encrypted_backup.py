from __future__ import annotations

import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path

from glafira_core.encrypted_backup import (
    create_encrypted_backup,
    generate_recovery_key,
    restore_encrypted_backup,
    rotate_recovery_key,
)


class EncryptedBackupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.source = self.root / "core.sqlite3"
        with closing(sqlite3.connect(self.source)) as connection:
            connection.execute("CREATE TABLE records (record_id TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT INTO records VALUES ('one', 'sensitive backup payload marker')")
            connection.execute("PRAGMA user_version = 14")
            connection.commit()
        self.key = generate_recovery_key()

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_key_is_random_256_bit_urlsafe_material(self) -> None:
        first = generate_recovery_key()
        second = generate_recovery_key()
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), 43)

    def test_archive_is_encrypted_authenticated_and_restorable(self) -> None:
        archive = self.root / "backups" / "daily.glafira"
        archive.parent.mkdir()
        result = create_encrypted_backup(self.source, archive, self.key)
        self.assertEqual(result.cipher, "AES-256-GCM")
        self.assertEqual(result.schema_version, 14)
        self.assertTrue(archive.is_file())
        self.assertNotIn(b"sensitive backup payload marker", archive.read_bytes())

        restored = self.root / "restore" / "core.sqlite3"
        restored.parent.mkdir()
        metadata = restore_encrypted_backup(archive, restored, self.key)
        self.assertEqual(metadata.schema_version, 14)
        with closing(sqlite3.connect(restored)) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                connection.execute("SELECT value FROM records WHERE record_id='one'").fetchone()[0],
                "sensitive backup payload marker",
            )

    def test_wrong_key_fails_without_publishing_restore(self) -> None:
        archive = self.root / "backup.glafira"
        create_encrypted_backup(self.source, archive, self.key)
        destination = self.root / "wrong-key-restore.sqlite3"
        with self.assertRaisesRegex(ValueError, "authentication"):
            restore_encrypted_backup(archive, destination, generate_recovery_key())
        self.assertFalse(destination.exists())

    def test_tampered_ciphertext_and_truncated_archive_fail_closed(self) -> None:
        archive = self.root / "backup.glafira"
        create_encrypted_backup(self.source, archive, self.key)
        original = archive.read_bytes()
        tampered = bytearray(original)
        tampered[-1] ^= 0x01
        archive.write_bytes(tampered)
        with self.assertRaises(ValueError):
            restore_encrypted_backup(archive, self.root / "tampered.sqlite3", self.key)
        archive.write_bytes(original[:-8])
        with self.assertRaises(ValueError):
            restore_encrypted_backup(archive, self.root / "truncated.sqlite3", self.key)
        self.assertFalse((self.root / "tampered.sqlite3").exists())
        self.assertFalse((self.root / "truncated.sqlite3").exists())

    def test_existing_restore_target_is_never_overwritten(self) -> None:
        archive = self.root / "backup.glafira"
        create_encrypted_backup(self.source, archive, self.key)
        destination = self.root / "existing.sqlite3"
        destination.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            restore_encrypted_backup(archive, destination, self.key)
        self.assertEqual(destination.read_bytes(), b"keep")

    def test_key_rotation_reencrypts_without_reusing_old_key(self) -> None:
        archive = self.root / "backup-old.glafira"
        rotated = self.root / "backup-new.glafira"
        create_encrypted_backup(self.source, archive, self.key)
        new_key = generate_recovery_key()
        result = rotate_recovery_key(archive, self.key, rotated, new_key)
        self.assertTrue(rotated.is_file())
        restored = self.root / "rotated-restore.sqlite3"
        restore_encrypted_backup(rotated, restored, new_key)
        with self.assertRaises(ValueError):
            restore_encrypted_backup(rotated, self.root / "old-key-restore.sqlite3", self.key)
        self.assertEqual(result.schema_version, 14)

    def test_invalid_recovery_key_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            create_encrypted_backup(self.source, self.root / "backup.glafira", "short")


if __name__ == "__main__":
    unittest.main()
