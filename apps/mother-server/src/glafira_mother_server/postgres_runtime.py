"""PostgreSQL runtime and checksum-verified migrations for Mother Server."""
from __future__ import annotations

import hashlib
import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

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

    def __post_init__(self) -> None:
        try:
            host_ip = ipaddress.ip_address(self.host.strip())
        except (AttributeError, ValueError) as error:
            raise ValueError("PostgreSQL host must be a literal loopback IP address") from error
        if not host_ip.is_loopback:
            raise ValueError("PostgreSQL host must be loopback")
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 1 <= self.port <= 65535:
            raise ValueError("PostgreSQL port must be between 1 and 65535")
        for name, value in (("database", self.database), ("user", self.user), ("password", self.password)):
            if not isinstance(value, str) or not value or len(value) > 256 or "\x00" in value:
                raise ValueError(f"PostgreSQL {name} must be set and bounded")
        if (
            isinstance(self.min_pool_size, bool) or not isinstance(self.min_pool_size, int)
            or isinstance(self.max_pool_size, bool) or not isinstance(self.max_pool_size, int)
            or not 1 <= self.min_pool_size <= self.max_pool_size <= 20
        ):
            raise ValueError("PostgreSQL pool bounds must satisfy 1 <= min <= max <= 20")
        if (
            isinstance(self.command_timeout_seconds, bool)
            or not isinstance(self.command_timeout_seconds, int)
            or not 1 <= self.command_timeout_seconds <= 60
        ):
            raise ValueError("PostgreSQL command timeout must be between 1 and 60 seconds")

    @classmethod
    def from_dsn(cls, dsn: str) -> "PostgresSettings":
        if not isinstance(dsn, str) or not dsn or len(dsn) > 2048:
            raise ValueError("DATABASE_URL must be a non-empty bounded PostgreSQL URL")
        try:
            parsed = urlsplit(dsn)
            port = parsed.port if parsed.port is not None else 5432
        except ValueError as error:
            raise ValueError("DATABASE_URL is invalid") from error
        if parsed.scheme not in {"postgres", "postgresql"} or parsed.query or parsed.fragment:
            raise ValueError("DATABASE_URL must be a PostgreSQL URL without query or fragment")
        if not parsed.hostname or not parsed.username or not parsed.password:
            raise ValueError("DATABASE_URL must include explicit host, database, user and password")
        database = unquote(parsed.path[1:]) if parsed.path.startswith("/") else ""
        if not database or "/" in database:
            raise ValueError("DATABASE_URL must include one database name")
        return cls(
            host=parsed.hostname,
            port=port,
            database=database,
            user=unquote(parsed.username),
            password=unquote(parsed.password),
        )

    @classmethod
    def from_env(cls) -> "PostgresSettings":
        dsn = os.getenv("DATABASE_URL")
        if dsn:
            return cls.from_dsn(dsn)
        host = os.getenv("GLAFIRA_POSTGRES_HOST", "127.0.0.1").strip()
        try:
            port = int(os.getenv("GLAFIRA_POSTGRES_PORT", "5432"))
        except ValueError as error:
            raise ValueError("GLAFIRA_POSTGRES_PORT must be an integer") from error
        return cls(
            host=host,
            port=port,
            database=os.getenv("GLAFIRA_POSTGRES_DATABASE", "").strip(),
            user=os.getenv("GLAFIRA_POSTGRES_USER", "").strip(),
            password=os.getenv("GLAFIRA_POSTGRES_PASSWORD", ""),
        )


class PostgresRuntime:
    """Bounded loopback PostgreSQL pool with checksum-verified SQL migrations."""

    ADVISORY_LOCK_ID = 0x474C4146495241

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

    @property
    def pool(self) -> Any | None:
        return self._pool

    async def start(self) -> None:
        if self._pool is not None:
            return
        settings = self.settings
        try:
            pool = await self._pool_factory(
                host=settings.host,
                port=settings.port,
                database=settings.database,
                user=settings.user,
                password=settings.password,
                min_size=settings.min_pool_size,
                max_size=settings.max_pool_size,
                command_timeout=settings.command_timeout_seconds,
                server_settings={"application_name": "GLAFIRA-Mother-Server"},
            )
        except Exception:
            raise RuntimeError("PostgreSQL pool startup failed") from None
        try:
            async with pool.acquire() as connection:
                if await connection.fetchval("SELECT 1") != 1:
                    raise RuntimeError("PostgreSQL readiness probe returned an unexpected result")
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
            await connection.execute("SELECT pg_advisory_lock($1)", self.ADVISORY_LOCK_ID)
            try:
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
                            raise RuntimeError(f"PostgreSQL migration checksum mismatch for {version}")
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
            finally:
                await connection.execute("SELECT pg_advisory_unlock($1)", self.ADVISORY_LOCK_ID)
