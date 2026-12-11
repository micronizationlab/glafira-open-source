from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from glafira_core import backup_key_store
from glafira_core.backup_key_store import (
    BackupRecoveryKeyStore,
    RecoveryKeyStoreError,
    _dpapi_protect,
    _dpapi_unprotect,
)
from glafira_core.encrypted_backup import generate_recovery_key


def _test_protect(value: bytes) -> bytes:
    return b"TEST-DPAPI:" + bytes(byte ^ 0xA5 for byte in value)


def _test_unprotect(value: bytes) -> bytes:
    prefix = b"TEST-DPAPI:"
    if not value.startswith(prefix):
        raise OSError("test unprotect failed")
    return bytes(byte ^ 0xA5 for byte in value[len(prefix):])


@unittest.skipUnless(os.name == "nt", "Windows DPAPI-backed store")
class BackupRecoveryKeyStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.store = BackupRecoveryKeyStore(self.root)
        self.protect = patch(
            "glafira_core.backup_key_store._dpapi_protect", side_effect=_test_protect
        )
        self.unprotect = patch(
            "glafira_core.backup_key_store._dpapi_unprotect", side_effect=_test_unprotect
        )
        self.protect.start()
        self.unprotect.start()
        self.addCleanup(self.protect.stop)
        self.addCleanup(self.unprotect.stop)
        self.addCleanup(self.directory.cleanup)

    def test_create_returns_key_once_and_stores_only_protected_blob(self) -> None:
        key = self.store.create()
        self.assertEqual(self.store.load_current_key(), key)
        self.assertEqual(self.store.status(), {"configured": True, "rotation_pending": False})
        self.assertNotIn(key.encode("ascii"), self.store.path.read_bytes())
        self.assertNotEqual(self.store.path.parent, self.root / "backups")
        with self.assertRaises(FileExistsError):
            self.store.create()

    def test_rotation_prepare_commit_and_abort_preserve_current_key(self) -> None:
        current = self.store.create()
        pending = generate_recovery_key()
        self.store.begin_rotation(pending)
        self.assertEqual(self.store.load_rotation_keys(), (current, pending))
        self.assertEqual(self.store.status()["rotation_pending"], True)
        with self.assertRaises(ValueError):
            self.store.commit_rotation(pending, [])
        self.store.commit_rotation(pending, ["daily-2026-12-11"])
        self.assertEqual(self.store.load_current_key(), pending)
        self.assertEqual(self.store.status()["rotation_pending"], False)

        next_key = generate_recovery_key()
        self.store.begin_rotation(next_key)
        self.store.abort_rotation(next_key)
        self.assertEqual(self.store.load_current_key(), pending)
        self.assertEqual(self.store.status()["rotation_pending"], False)

    def test_interrupted_rotation_write_preserves_existing_store(self) -> None:
        current = self.store.create()
        pending = generate_recovery_key()
        with patch("glafira_core.backup_key_store.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(RecoveryKeyStoreError):
                self.store.begin_rotation(pending)
        self.assertEqual(self.store.load_current_key(), current)
        self.assertEqual(self.store.status()["rotation_pending"], False)
        self.assertEqual(
            [path.name for path in self.store.security_dir.iterdir()],
            [self.store.path.name],
        )

    def test_wrong_pending_key_does_not_change_current_key(self) -> None:
        current = self.store.create()
        pending = generate_recovery_key()
        self.store.begin_rotation(pending)
        with self.assertRaises(RecoveryKeyStoreError):
            self.store.commit_rotation(generate_recovery_key(), ["archive-1"])
        self.assertEqual(self.store.load_current_key(), current)
        self.assertEqual(self.store.load_rotation_keys(), (current, pending))

    def test_interrupted_atomic_rotation_write_preserves_current_key_and_cleans_temp(self) -> None:
        current = self.store.create()
        pending = generate_recovery_key()
        with patch.object(
            backup_key_store.os, "replace", side_effect=OSError("simulated interrupted write")
        ):
            with self.assertRaises(RecoveryKeyStoreError):
                self.store.begin_rotation(pending)
        self.assertEqual(self.store.load_current_key(), current)
        self.assertEqual(self.store.load_rotation_keys(), (current, None))
        self.assertEqual(list(self.store.security_dir.glob(".backup-key-*.tmp")), [])

    def test_corrupt_or_unknown_store_fails_closed(self) -> None:
        self.store.security_dir.mkdir(parents=True)
        self.store.path.write_bytes(b"bad")
        with self.assertRaises(RecoveryKeyStoreError):
            self.store.load_current_key()
        self.store.path.write_bytes(b"GLAFIRA-KEYSTORE\x00" + bytes([99]) + b"\x00\x00\x00\x01x")
        with self.assertRaises(RecoveryKeyStoreError):
            self.store.load_current_key()

    def test_unprotect_failure_does_not_regenerate_key(self) -> None:
        key = self.store.create()
        self.unprotect.stop()
        with patch("glafira_core.backup_key_store._dpapi_unprotect", side_effect=OSError("wrong profile")):
            with self.assertRaises(RecoveryKeyStoreError):
                self.store.load_current_key()
        self.assertTrue(self.store.path.exists())
        self.assertNotIn(key.encode("ascii"), self.store.path.read_bytes())

    def test_security_directory_symlink_is_rejected(self) -> None:
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks are unavailable")
        external = self.root / "external"
        external.mkdir()
        link = self.root / "security"
        try:
            os.symlink(external, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is not permitted")
        with self.assertRaises(RecoveryKeyStoreError):
            self.store.create()

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI integration test")
    def test_current_user_dpapi_round_trip(self) -> None:
        secret = b"GLAFIRA DPAPI round-trip test payload"
        protected = _dpapi_protect(secret)
        self.assertNotEqual(protected, secret)
        self.assertEqual(_dpapi_unprotect(protected), secret)


@unittest.skipIf(os.name == "nt", "Windows DPAPI is available")
class NonWindowsRecoveryKeyStoreTests(unittest.TestCase):
    def test_persistence_fails_closed_without_plaintext_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = BackupRecoveryKeyStore(directory)
            with self.assertRaises(OSError):
                store.create()
            self.assertFalse((Path(directory) / "security").exists())


if __name__ == "__main__":
    unittest.main()
