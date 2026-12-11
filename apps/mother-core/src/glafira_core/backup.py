"""Safe, consistent SQLite snapshots for the local Core Lite database.

This module creates verified copies only. It never replaces a live database,
manages encryption keys, schedules retention, or starts/stops the Core process.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import os
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass(frozen=True, slots=True)
class SQLiteSnapshot:
    """Metadata for a completed, integrity-checked SQLite snapshot."""

    path: Path
    schema_version: int
    size_bytes: int
    sha256: str


def create_sqlite_backup(source_path: str | Path, backup_path: str | Path) -> SQLiteSnapshot:
    """Create a consistent SQLite backup without copying live database files.

    The destination directory must already exist and the destination must not
    exist. SQLite's backup API includes committed WAL content in a consistent
    snapshot. A verified temporary file is linked into place atomically so an
    existing destination can never be overwritten.
    """
    return _create_verified_copy(source_path, backup_path)


def restore_sqlite_backup(backup_path: str | Path, destination_path: str | Path) -> SQLiteSnapshot:
    """Restore a verified backup into a new database path.

    This deliberately refuses to overwrite an existing database. The caller
    must stop Core Lite and perform any live-database replacement as a separate,
    explicitly supervised operation.
    """
    return _create_verified_copy(backup_path, destination_path)


def _create_verified_copy(source_path: str | Path, destination_path: str | Path) -> SQLiteSnapshot:
    source = Path(source_path).expanduser().resolve(strict=True)
    destination = Path(destination_path).expanduser().resolve(strict=False)

    if not source.is_file():
        raise ValueError("SQLite source must be a regular file")
    if source == destination:
        raise ValueError("SQLite source and destination must be different files")
    if not destination.parent.is_dir():
        raise FileNotFoundError("SQLite destination directory does not exist")
    if destination.exists():
        raise FileExistsError("SQLite destination already exists")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".snapshot-tmp",
        dir=destination.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)

    try:
        source_connection = sqlite3.connect(str(source), timeout=5.0)
        try:
            source_connection.execute("PRAGMA query_only = ON")
            target_connection = sqlite3.connect(str(temporary), timeout=5.0)
            try:
                source_connection.backup(target_connection, pages=256, sleep=0.01)
                target_connection.commit()
            finally:
                target_connection.close()
        finally:
            source_connection.close()

        verification = sqlite3.connect(str(temporary), timeout=5.0)
        try:
            verification.execute("PRAGMA query_only = ON")
            integrity = verification.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise sqlite3.DatabaseError("SQLite snapshot failed integrity_check")
            schema_version = int(verification.execute("PRAGMA user_version").fetchone()[0])
        finally:
            verification.close()

        with temporary.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            size_bytes = temporary.stat().st_size

        # Flush the completed file before publishing its final name.
        with temporary.open("r+b") as stream:
            stream.flush()
            os.fsync(stream.fileno())

        # A hard link is atomic and fails rather than replacing a destination
        # created concurrently. Both paths are in the same directory/filesystem.
        os.link(temporary, destination)
        temporary.unlink()

        return SQLiteSnapshot(
            path=destination,
            schema_version=schema_version,
            size_bytes=size_bytes,
            sha256=digest.hexdigest(),
        )
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


_ENCRYPTED_BACKUP_MAGIC = b"GLAFIRA-CORE-LITE-BACKUP\\x00\\x01"
_RECOVERY_KEY_BYTES = 32
_BACKUP_NONCE_BYTES = 12
_MAX_ENCRYPTED_BACKUP_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class EncryptedSQLiteBackup:
    """Metadata for an authenticated encrypted SQLite backup."""

    path: Path
    schema_version: int
    size_bytes: int
    sha256: str


def generate_recovery_key() -> str:
    """Generate a 256-bit owner-held recovery key; never persist it here."""
    return base64.urlsafe_b64encode(secrets.token_bytes(_RECOVERY_KEY_BYTES)).decode("ascii").rstrip("=")


def _decode_recovery_key(recovery_key: str) -> bytes:
    if not isinstance(recovery_key, str) or len(recovery_key) != 43:
        raise ValueError("recovery key is invalid")
    try:
        key = base64.urlsafe_b64decode(recovery_key + "=")
    except (ValueError, UnicodeEncodeError) as error:
        raise ValueError("recovery key is invalid") from error
    if len(key) != _RECOVERY_KEY_BYTES:
        raise ValueError("recovery key is invalid")
    return key


def create_encrypted_sqlite_backup(
    source_path: str | Path,
    backup_path: str | Path,
    recovery_key: str,
) -> EncryptedSQLiteBackup:
    """Create an AES-256-GCM encrypted snapshot; plaintext exists only in memory."""
    source = Path(source_path).expanduser().resolve(strict=True)
    destination = Path(backup_path).expanduser().resolve(strict=False)
    key = _decode_recovery_key(recovery_key)
    if not source.is_file():
        raise ValueError("SQLite source must be a regular file")
    if source == destination:
        raise ValueError("SQLite source and destination must be different files")
    if not destination.parent.is_dir():
        raise FileNotFoundError("backup destination directory does not exist")
    if destination.exists():
        raise FileExistsError("backup destination already exists")

    memory = sqlite3.connect(":memory:")
    try:
        with sqlite3.connect(str(source), timeout=5.0) as source_connection:
            source_connection.execute("PRAGMA query_only = ON")
            source_connection.backup(memory, pages=256, sleep=0.01)
        integrity = memory.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise sqlite3.DatabaseError("SQLite snapshot failed integrity_check")
        schema_version = int(memory.execute("PRAGMA user_version").fetchone()[0])
        plaintext = memory.serialize()
    finally:
        memory.close()

    if len(plaintext) > _MAX_ENCRYPTED_BACKUP_BYTES:
        raise ValueError("SQLite backup exceeds the 512 MiB encrypted backup limit")
    nonce = secrets.token_bytes(_BACKUP_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _ENCRYPTED_BACKUP_MAGIC)
    archive = _ENCRYPTED_BACKUP_MAGIC + nonce + ciphertext
    return _publish_encrypted_archive(destination, archive, schema_version)


def restore_encrypted_sqlite_backup(
    backup_path: str | Path,
    destination_path: str | Path,
    recovery_key: str,
) -> SQLiteSnapshot:
    """Authenticate/decrypt a backup and restore it to a new, verified DB path."""
    source = Path(backup_path).expanduser().resolve(strict=True)
    destination = Path(destination_path).expanduser().resolve(strict=False)
    key = _decode_recovery_key(recovery_key)
    if not source.is_file():
        raise ValueError("encrypted backup must be a regular file")
    if source == destination:
        raise ValueError("backup and restore destination must be different files")
    if not destination.parent.is_dir():
        raise FileNotFoundError("restore destination directory does not exist")
    if destination.exists():
        raise FileExistsError("restore destination already exists")

    archive_size = source.stat().st_size
    minimum_size = len(_ENCRYPTED_BACKUP_MAGIC) + _BACKUP_NONCE_BYTES + 16
    if archive_size < minimum_size or archive_size > _MAX_ENCRYPTED_BACKUP_BYTES + minimum_size:
        raise ValueError("encrypted backup size is invalid")
    archive = source.read_bytes()
    if not archive.startswith(_ENCRYPTED_BACKUP_MAGIC):
        raise ValueError("encrypted backup format is unsupported")
    offset = len(_ENCRYPTED_BACKUP_MAGIC)
    nonce = archive[offset:offset + _BACKUP_NONCE_BYTES]
    ciphertext = archive[offset + _BACKUP_NONCE_BYTES:]
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, _ENCRYPTED_BACKUP_MAGIC)
    except InvalidTag as error:
        raise ValueError("backup authentication failed") from error

    memory = sqlite3.connect(":memory:")
    try:
        memory.deserialize(plaintext)
        integrity = memory.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise sqlite3.DatabaseError("restored SQLite image failed integrity_check")
        schema_version = int(memory.execute("PRAGMA user_version").fetchone()[0])
    except sqlite3.DatabaseError:
        raise
    finally:
        memory.close()

    return _publish_verified_plaintext_restore(destination, plaintext, schema_version)


def _publish_encrypted_archive(
    destination: Path, archive: bytes, schema_version: int
) -> EncryptedSQLiteBackup:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".backup-tmp", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with temporary.open("wb") as stream:
            stream.write(archive)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination)
        temporary.unlink()
        digest = hashlib.sha256(archive).hexdigest()
        return EncryptedSQLiteBackup(destination, schema_version, len(archive), digest)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _publish_verified_plaintext_restore(
    destination: Path, plaintext: bytes, schema_version: int
) -> SQLiteSnapshot:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".restore-tmp", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with temporary.open("wb") as stream:
            stream.write(plaintext)
            stream.flush()
            os.fsync(stream.fileno())
        verification = sqlite3.connect(str(temporary), timeout=5.0)
        try:
            verification.execute("PRAGMA query_only = ON")
            integrity = verification.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise sqlite3.DatabaseError("restored SQLite image failed integrity_check")
            verified_version = int(verification.execute("PRAGMA user_version").fetchone()[0])
            if verified_version != schema_version:
                raise sqlite3.DatabaseError("restored SQLite schema version changed")
        finally:
            verification.close()
        digest = hashlib.sha256(plaintext).hexdigest()
        os.link(temporary, destination)
        temporary.unlink()
        return SQLiteSnapshot(destination, schema_version, len(plaintext), digest)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
