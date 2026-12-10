"""Safe, consistent SQLite snapshots for the local Core Lite database.

This module creates verified copies only. It never replaces a live database,
manages encryption keys, schedules retention, or starts/stops the Core process.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path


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
