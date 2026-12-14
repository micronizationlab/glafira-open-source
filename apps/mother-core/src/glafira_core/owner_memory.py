"""Explicit owner-managed persistent memory for the Stage 1 Core Lite host.

Memory is a separate SQLite domain. This module never calls a model, reads chat
history, exports data, or performs external I/O.
"""
from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

from .database import Database


MAX_TITLE_CHARS = 160
MAX_CONTENT_CHARS = 16_384
MAX_SOURCE_LABEL_CHARS = 80
MAX_SOURCE_REFERENCE_CHARS = 512
MAX_SEARCH_CHARS = 128
MAX_PAGE_SIZE = 100
MAX_PAGE_OFFSET = 1_000


class MemoryNotFound(LookupError):
    """A memory entry or requested version does not exist."""


class MemoryConflict(RuntimeError):
    """An expected version is stale or a requested transition is invalid."""


@dataclass(frozen=True, slots=True, repr=False)
class MemoryEntry:
    memory_id: str
    title: str
    content: str
    source_label: str | None
    source_reference: str | None
    version: int
    created_at: str
    updated_at: str
    deleted_at: str | None

    def __repr__(self) -> str:
        return f"MemoryEntry(memory_id={self.memory_id!r}, version={self.version!r}, content=<redacted>)"


@dataclass(frozen=True, slots=True, repr=False)
class MemoryVersion:
    memory_id: str
    version: int
    title: str
    content: str
    source_label: str | None
    source_reference: str | None
    change_type: str
    created_at: str

    def __repr__(self) -> str:
        return f"MemoryVersion(memory_id={self.memory_id!r}, version={self.version!r}, content=<redacted>)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _bounded_text(value: str, field: str, maximum: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError(f"{field} must be a string of at most {maximum} characters")
    if not allow_empty and not value.strip():
        raise ValueError(f"{field} must not be empty")
    if "\x00" in value:
        raise ValueError(f"{field} contains an invalid character")
    return value


def _optional_text(value: str | None, field: str, maximum: int) -> str | None:
    if value is None:
        return None
    return _bounded_text(value, field, maximum, allow_empty=True)


def _entry(row: sqlite3.Row) -> MemoryEntry:
    return MemoryEntry(
        memory_id=row["memory_id"], title=row["title"], content=row["content"],
        source_label=row["source_label"], source_reference=row["source_reference"],
        version=int(row["version"]), created_at=row["created_at"],
        updated_at=row["updated_at"], deleted_at=row["deleted_at"],
    )


def _version(row: sqlite3.Row) -> MemoryVersion:
    return MemoryVersion(
        memory_id=row["memory_id"], version=int(row["version"]),
        title=row["title"], content=row["content"],
        source_label=row["source_label"], source_reference=row["source_reference"],
        change_type=row["change_type"], created_at=row["created_at"],
    )


class OwnerMemoryRepository:
    """Transactional repository for explicitly owner-confirmed memory records."""

    def __init__(self, database: Database) -> None:
        self._database = database

    @staticmethod
    def _validate_fields(
        title: str, content: str, source_label: str | None, source_reference: str | None
    ) -> tuple[str, str, str | None, str | None]:
        return (
            _bounded_text(title, "title", MAX_TITLE_CHARS),
            _bounded_text(content, "content", MAX_CONTENT_CHARS),
            _optional_text(source_label, "source_label", MAX_SOURCE_LABEL_CHARS),
            _optional_text(source_reference, "source_reference", MAX_SOURCE_REFERENCE_CHARS),
        )

    def create(
        self, *, title: str, content: str, source_label: str | None = None,
        source_reference: str | None = None, connection: sqlite3.Connection | None = None,
    ) -> MemoryEntry:
        title, content, source_label, source_reference = self._validate_fields(
            title, content, source_label, source_reference
        )
        memory_id, now = uuid.uuid4().hex, _now()
        with self._scope(connection, write=True) as db:
            db.execute(
                """INSERT INTO owner_memory_entries(
                    memory_id,title,content,source_label,source_reference,
                    version,created_at,updated_at,deleted_at
                ) VALUES(?,?,?,?,?,1,?,?,NULL)""",
                (memory_id,title,content,source_label,source_reference,now,now),
            )
            db.execute(
                """INSERT INTO owner_memory_versions(
                    memory_id,version,title,content,source_label,source_reference,
                    change_type,created_at
                ) VALUES(?,1,?,?,?,?, 'created',?)""",
                (memory_id,title,content,source_label,source_reference,now),
            )
            return self.get(memory_id, connection=db)

    def list(
        self, *, query: str | None = None, limit: int = 50, offset: int = 0,
        connection: sqlite3.Connection | None = None,
    ) -> tuple[MemoryEntry, ...]:
        if type(limit) is not int or not 1 <= limit <= MAX_PAGE_SIZE:
            raise ValueError("limit must be between 1 and 100")
        if type(offset) is not int or not 0 <= offset <= MAX_PAGE_OFFSET:
            raise ValueError("offset must be between 0 and 1000")
        if query is not None:
            query = _bounded_text(query, "query", MAX_SEARCH_CHARS)
        with self._scope(connection) as db:
            if query is None:
                rows = db.execute(
                    """SELECT * FROM owner_memory_entries WHERE deleted_at IS NULL
                       ORDER BY updated_at DESC,memory_id LIMIT ? OFFSET ?""",
                    (limit,offset),
                ).fetchall()
            else:
                # instr() treats %, _ and backslashes as ordinary literal characters.
                rows = db.execute(
                    """SELECT * FROM owner_memory_entries
                       WHERE deleted_at IS NULL
                         AND instr(lower(title || char(10) || content),lower(?)) > 0
                       ORDER BY updated_at DESC,memory_id LIMIT ? OFFSET ?""",
                    (query,limit,offset),
                ).fetchall()
            return tuple(_entry(row) for row in rows)

    def get(
        self, memory_id: str, *, include_deleted: bool = False,
        connection: sqlite3.Connection | None = None,
    ) -> MemoryEntry:
        _bounded_text(memory_id, "memory_id", 64)
        with self._scope(connection) as db:
            row = db.execute(
                "SELECT * FROM owner_memory_entries WHERE memory_id=?",
                (memory_id,),
            ).fetchone()
            if row is None or (row["deleted_at"] is not None and not include_deleted):
                raise MemoryNotFound(memory_id)
            return _entry(row)

    def versions(
        self, memory_id: str, *, limit: int = 100, offset: int = 0,
        connection: sqlite3.Connection | None = None,
    ) -> tuple[MemoryVersion, ...]:
        if type(limit) is not int or not 1 <= limit <= MAX_PAGE_SIZE:
            raise ValueError("limit must be between 1 and 100")
        if type(offset) is not int or not 0 <= offset <= MAX_PAGE_OFFSET:
            raise ValueError("offset must be between 0 and 1000")
        with self._scope(connection) as db:
            self.get(memory_id, include_deleted=True, connection=db)
            rows = db.execute(
                """SELECT * FROM owner_memory_versions WHERE memory_id=?
                   ORDER BY version DESC LIMIT ? OFFSET ?""",
                (memory_id,limit,offset),
            ).fetchall()
            return tuple(_version(row) for row in rows)

    def update(
        self, memory_id: str, *, expected_version: int, title: str, content: str,
        source_label: str | None = None, source_reference: str | None = None,
        connection: sqlite3.Connection | None = None,
    ) -> MemoryEntry:
        title, content, source_label, source_reference = self._validate_fields(
            title, content, source_label, source_reference
        )
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("expected_version must be a positive integer")
        now = _now()
        with self._scope(connection, write=True) as db:
            current = self.get(memory_id, connection=db)
            if current.version != expected_version:
                raise MemoryConflict("memory version changed")
            next_version = current.version + 1
            cursor = db.execute(
                """UPDATE owner_memory_entries SET title=?,content=?,source_label=?,
                   source_reference=?,version=?,updated_at=?
                   WHERE memory_id=? AND version=? AND deleted_at IS NULL""",
                (title,content,source_label,source_reference,next_version,now,memory_id,expected_version),
            )
            if cursor.rowcount != 1:
                raise MemoryConflict("memory version changed")
            db.execute(
                """INSERT INTO owner_memory_versions(
                    memory_id,version,title,content,source_label,source_reference,
                    change_type,created_at
                ) VALUES(?,?,?,?,?,?, 'updated',?)""",
                (memory_id,next_version,title,content,source_label,source_reference,now),
            )
            return self.get(memory_id, connection=db)

    def rollback(
        self, memory_id: str, *, expected_version: int, target_version: int,
        connection: sqlite3.Connection | None = None,
    ) -> MemoryEntry:
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("expected_version must be a positive integer")
        if type(target_version) is not int or target_version < 1:
            raise ValueError("target_version must be a positive integer")
        now = _now()
        with self._scope(connection, write=True) as db:
            current = self.get(memory_id, include_deleted=True, connection=db)
            if current.version != expected_version:
                raise MemoryConflict("memory version changed")
            target = db.execute(
                "SELECT * FROM owner_memory_versions WHERE memory_id=? AND version=?",
                (memory_id,target_version),
            ).fetchone()
            if target is None:
                raise MemoryNotFound("memory version not found")
            next_version = current.version + 1
            db.execute(
                """UPDATE owner_memory_entries SET title=?,content=?,source_label=?,
                   source_reference=?,version=?,updated_at=?,deleted_at=NULL
                   WHERE memory_id=? AND version=?""",
                (target["title"],target["content"],target["source_label"],
                 target["source_reference"],next_version,now,memory_id,expected_version),
            )
            db.execute(
                """INSERT INTO owner_memory_versions(
                    memory_id,version,title,content,source_label,source_reference,
                    change_type,created_at
                ) VALUES(?,?,?,?,?,?, 'restored',?)""",
                (memory_id,next_version,target["title"],target["content"],
                 target["source_label"],target["source_reference"],now),
            )
            return self.get(memory_id, connection=db)

    def delete(
        self, memory_id: str, *, expected_version: int,
        connection: sqlite3.Connection | None = None,
    ) -> MemoryEntry:
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("expected_version must be a positive integer")
        now = _now()
        with self._scope(connection, write=True) as db:
            current = self.get(memory_id, connection=db)
            if current.version != expected_version:
                raise MemoryConflict("memory version changed")
            next_version = current.version + 1
            db.execute(
                """UPDATE owner_memory_entries SET version=?,updated_at=?,deleted_at=?
                   WHERE memory_id=? AND version=? AND deleted_at IS NULL""",
                (next_version,now,now,memory_id,expected_version),
            )
            db.execute(
                """INSERT INTO owner_memory_versions(
                    memory_id,version,title,content,source_label,source_reference,
                    change_type,created_at
                ) VALUES(?,?,?,?,?,?, 'deleted',?)""",
                (memory_id,next_version,current.title,current.content,
                 current.source_label,current.source_reference,now),
            )
            return self.get(memory_id, include_deleted=True, connection=db)

    def purge(
        self, memory_id: str, *, expected_version: int, confirmation: str,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("expected_version must be a positive integer")
        if confirmation != "PERMANENTLY PURGE":
            raise ValueError("explicit permanent-purge confirmation is required")
        with self._scope(connection, write=True) as db:
            current = self.get(memory_id, include_deleted=True, connection=db)
            if current.version != expected_version:
                raise MemoryConflict("memory version changed")
            if current.deleted_at is None:
                raise MemoryConflict("memory must be soft-deleted before permanent purge")
            cursor = db.execute(
                "DELETE FROM owner_memory_entries WHERE memory_id=? AND version=? AND deleted_at IS NOT NULL",
                (memory_id, expected_version),
            )
            if cursor.rowcount != 1:
                raise MemoryConflict("memory version changed")

    def _scope(self, connection: sqlite3.Connection | None, *, write: bool = False):
        if connection is not None:
            return _ExistingConnection(connection)

        @contextmanager
        def owned():
            with self._database.connection() as db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db

        return owned()


class _ExistingConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def __enter__(self) -> sqlite3.Connection:
        return self.connection

    def __exit__(self, *_args) -> None:
        return None
