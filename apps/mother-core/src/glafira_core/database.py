"""SQLite bootstrap and health checks for Mother Local."""

from __future__ import annotations

import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA_VERSION = 1
INITIALIZATION_TIMEOUT_SECONDS = 10.0


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(self, *, readonly: bool = False) -> sqlite3.Connection:
        if str(self.path) == ":memory:":
            raise ValueError("A file-backed SQLite database is required for the local Core")
        if readonly:
            database_uri = f"{self.path.resolve().as_uri()}?mode=ro"
            connection = sqlite3.connect(
                database_uri,
                uri=True,
                timeout=1.0,
            )
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=5.0)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            if readonly:
                connection.execute("PRAGMA busy_timeout = 1000")
            else:
                connection.execute("PRAGMA busy_timeout = 5000")
            return connection
        except BaseException:
            connection.close()
            raise

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        deadline = time.monotonic() + INITIALIZATION_TIMEOUT_SECONDS
        while True:
            try:
                with self.connection() as connection:
                    current_version = int(
                        connection.execute("PRAGMA user_version").fetchone()[0]
                    )
                    if current_version < 0:
                        raise RuntimeError("Database schema version is invalid")
                    if current_version > SCHEMA_VERSION:
                        raise RuntimeError("Database schema is newer than this Core version")

                    mode = connection.execute("PRAGMA journal_mode = WAL").fetchone()[0]
                    if str(mode).lower() != "wal":
                        raise RuntimeError("SQLite WAL mode could not be enabled")

                    # Acquire the writer lock before re-reading the schema version.
                    # This serializes concurrent first starts across processes.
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
                            CREATE TABLE core_metadata (
                                key TEXT PRIMARY KEY,
                                value TEXT NOT NULL
                            )
                            """
                        )
                        connection.execute(
                            "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                            ("schema_version", str(SCHEMA_VERSION)),
                        )
                        # SQLite PRAGMA user_version does not accept bound parameters.
                        connection.execute("PRAGMA user_version = 1")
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
                return row is not None and row["value"] == str(SCHEMA_VERSION)
            finally:
                connection.close()
        except (OSError, sqlite3.Error, RuntimeError, ValueError):
            return False
