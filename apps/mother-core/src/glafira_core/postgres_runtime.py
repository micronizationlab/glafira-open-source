"""PostgreSQL runtime foundation for the server-hosted Mother Core.

This module is deliberately separate from database.py, which remains the
SQLite-only Core Lite development/test harness.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import asyncpg


@dataclass(frozen=True, slots=True)
class PostgresSettings:
    host: str
    port: int
    database: str
    user: str
    password: str
    min_pool_size: int = 1
    max_pool_size: int = 10
    command_timeout_seconds: int = 10

    @classmethod
    def from_env(cls) -> "PostgresSettings":
        host = os.getenv("GLAFIRA_POSTGRES_HOST", "127.0.0.1").strip().lower()
        if host not in {"127.0.0.1", "::1", "localhost"}:
            raise ValueError("GLAFIRA_POSTGRES_HOST must resolve to a loopback endpoint")
        try:
            port = int(os.getenv("GLAFIRA_POSTGRES_PORT", "5432"))
        except ValueError as error:
            raise ValueError("GLAFIRA_POSTGRES_PORT must be an integer") from error
        if not 1 <= port <= 65535:
            raise ValueError("GLAFIRA_POSTGRES_PORT must be between 1 and 65535")

        database = os.getenv("GLAFIRA_POSTGRES_DATABASE", "").strip()
        user = os.getenv("GLAFIRA_POSTGRES_USER", "").strip()
        password = os.getenv("GLAFIRA_POSTGRES_PASSWORD", "")
        for name, value in (("DATABASE", database), ("USER", user), ("PASSWORD", password)):
            if not value or len(value) > 256 or "\x00" in value:
                raise ValueError(f"GLAFIRA_POSTGRES_{name} must be set and bounded")
        return cls(host=host, port=port, database=database, user=user, password=password)


class PostgresRuntime:
    """Bounded loopback PostgreSQL pool with checksum-verified SQL migrations."""

    def __init__(
        self,
        settings: PostgresSettings,
        *,
        migration_dir: Path | None = None,
        pool_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.settings = settings
        self.migration_dir = (
            migration_dir
            if migration_dir is not None
            else Path(__file__).resolve().parent / "migrations" / "postgresql"
        )
        self._pool_factory = pool_factory or asyncpg.create_pool
        self._pool: Any | None = None

    @property
    def is_started(self) -> bool:
        return self._pool is not None

    async def start(self) -> None:
        if self._pool is not None:
            return
        settings = self.settings
        pool = await self._pool_factory(
            host=settings.host,
            port=settings.port,
            database=settings.database,
            user=settings.user,
            password=settings.password,
            min_size=settings.min_pool_size,
            max_size=settings.max_pool_size,
            command_timeout=settings.command_timeout_seconds,
            server_settings={"application_name": "GLAFIRA-Mother-Core"},
        )
        try:
            async with pool.acquire() as connection:
                await connection.fetchval("SELECT 1")
        except Exception:
            await pool.close()
            raise RuntimeError("PostgreSQL connection or readiness probe failed") from None
        self._pool = pool

    async def close(self) -> None:
        pool, self._pool = self._pool, None
        if pool is not None:
            await pool.close()

    async def health_check(self) -> bool:
        pool = self._pool
        if pool is None:
            return False
        try:
            async with pool.acquire() as connection:
                return await connection.fetchval("SELECT 1") == 1
        except Exception:
            return False

    async def apply_migrations(self) -> None:
        pool = self._pool
        if pool is None:
            raise RuntimeError("PostgreSQL runtime is not started")
        migration_files = sorted(self.migration_dir.glob("[0-9]*.sql"))
        if not migration_files:
            raise RuntimeError("No PostgreSQL migration files were found")
        async with pool.acquire() as connection:
            await connection.execute("CREATE SCHEMA IF NOT EXISTS glafira")
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS glafira.schema_migrations (
                    version text PRIMARY KEY,
                    checksum_sha256 char(64) NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            for migration_file in migration_files:
                version = migration_file.stem
                raw = migration_file.read_bytes()
                checksum = hashlib.sha256(raw).hexdigest()
                existing = await connection.fetchrow(
                    "SELECT checksum_sha256 FROM glafira.schema_migrations WHERE version = $1",
                    version,
                )
                if existing is not None:
                    if str(existing["checksum_sha256"]).strip() != checksum:
                        raise RuntimeError(
                            f"PostgreSQL migration checksum mismatch for {version}"
                        )
                    continue
                sql = raw.decode("utf-8")
                async with connection.transaction():
                    await connection.execute(sql)
                    await connection.execute(
                        """
                        INSERT INTO glafira.schema_migrations (version, checksum_sha256)
                        VALUES ($1, $2)
                        """,
                        version,
                        checksum,
                    )
