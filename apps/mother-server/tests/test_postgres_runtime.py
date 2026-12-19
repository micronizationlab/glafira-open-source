from __future__ import annotations

import asyncio
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from glafira_mother_server.main import create_app
from glafira_mother_server.postgres_runtime import PostgresRuntime, PostgresSettings


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class _FakeConnection:
    def __init__(self) -> None:
        self.migrations: dict[str, str] = {}
        self.executed: list[tuple[str, tuple[object, ...]]] = []

    async def fetchval(self, query: str):
        if query == "SELECT 1":
            return 1
        return None

    async def execute(self, query: str, *args: object):
        self.executed.append((query, args))
        if "INSERT INTO glafira.schema_migrations" in query:
            self.migrations[str(args[0])] = str(args[1])
        return "OK"

    async def fetchrow(self, query: str, version: str):
        checksum = self.migrations.get(version)
        return None if checksum is None else {"checksum_sha256": checksum}

    def transaction(self):
        return _FakeTransaction()


class _FakeAcquire:
    def __init__(self, connection: _FakeConnection) -> None:
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class _FakePool:
    def __init__(self) -> None:
        self.connection = _FakeConnection()
        self.closed = False

    def acquire(self):
        return _FakeAcquire(self.connection)

    async def close(self) -> None:
        self.closed = True


class PostgresSettingsTests(unittest.TestCase):
    def test_dsn_requires_literal_loopback_and_explicit_credentials(self) -> None:
        settings = PostgresSettings.from_dsn("postgresql://glafira:secret@127.0.0.1:5432/glafira")
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 5432)
        self.assertEqual(settings.database, "glafira")
        for dsn in (
            "postgresql://glafira:secret@localhost:5432/glafira",
            "postgresql://glafira:secret@192.168.1.10:5432/glafira",
            "postgresql://glafira@127.0.0.1:5432/glafira",
            "postgresql://glafira:secret@127.0.0.1/glafira?sslmode=disable",
            "postgresql://glafira:secret@127.0.0.1:0/glafira",
        ):
            with self.subTest(dsn=dsn), self.assertRaises(ValueError):
                PostgresSettings.from_dsn(dsn)

    def test_env_requires_credentials_and_rejects_remote_host(self) -> None:
        with patch.dict("os.environ", {
            "GLAFIRA_POSTGRES_DATABASE": "glafira",
            "GLAFIRA_POSTGRES_USER": "glafira",
            "GLAFIRA_POSTGRES_PASSWORD": "test-only-secret",
        }, clear=True):
            settings = PostgresSettings.from_env()
        self.assertEqual(settings.host, "127.0.0.1")
        with patch.dict("os.environ", {
            "GLAFIRA_POSTGRES_HOST": "192.168.1.10",
            "GLAFIRA_POSTGRES_DATABASE": "glafira",
            "GLAFIRA_POSTGRES_USER": "glafira",
            "GLAFIRA_POSTGRES_PASSWORD": "test-only-secret",
        }, clear=True), self.assertRaisesRegex(ValueError, "loopback"):
            PostgresSettings.from_env()

    def test_pool_bounds_and_timeouts_are_bounded(self) -> None:
        with self.assertRaisesRegex(ValueError, "pool bounds"):
            PostgresSettings("127.0.0.1", 5432, "glafira", "glafira", "secret", max_pool_size=21)
        with self.assertRaisesRegex(ValueError, "timeout"):
            PostgresSettings("127.0.0.1", 5432, "glafira", "glafira", "secret", command_timeout_seconds=61)


class PostgresRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = PostgresSettings("127.0.0.1", 5432, "glafira", "glafira", "secret-not-logged")

    def test_pool_start_health_and_idempotent_close(self) -> None:
        pool = _FakePool()
        observed: dict[str, object] = {}

        async def factory(**kwargs):
            observed.update(kwargs)
            return pool

        runtime = PostgresRuntime(self.settings, pool_factory=factory)
        asyncio.run(runtime.start())
        self.assertTrue(runtime.is_started)
        self.assertTrue(asyncio.run(runtime.health_check()))
        self.assertEqual(observed["host"], "127.0.0.1")
        self.assertEqual(observed["max_size"], 10)
        self.assertEqual(observed["password"], "secret-not-logged")
        asyncio.run(runtime.close())
        asyncio.run(runtime.close())
        self.assertTrue(pool.closed)
        self.assertFalse(runtime.is_started)
        self.assertFalse(asyncio.run(runtime.health_check()))

    def test_start_failure_closes_pool_and_sanitizes_error(self) -> None:
        pool = _FakePool()

        async def factory(**kwargs):
            del kwargs
            async def fail(query):
                del query
                raise OSError("sensitive connection detail")
            pool.connection.fetchval = fail
            return pool

        runtime = PostgresRuntime(self.settings, pool_factory=factory)
        with self.assertRaisesRegex(RuntimeError, "readiness probe failed") as raised:
            asyncio.run(runtime.start())
        self.assertNotIn(self.settings.password, str(raised.exception))
        self.assertNotIn("sensitive connection detail", str(raised.exception))
        self.assertTrue(pool.closed)
        self.assertFalse(runtime.is_started)

    def test_pool_factory_failure_is_sanitized(self) -> None:
        async def factory(**kwargs):
            del kwargs
            raise OSError("password=must-not-leak")

        runtime = PostgresRuntime(self.settings, pool_factory=factory)
        with self.assertRaisesRegex(RuntimeError, "pool startup failed") as raised:
            asyncio.run(runtime.start())
        self.assertNotIn("must-not-leak", str(raised.exception))
        self.assertFalse(runtime.is_started)

    def test_migrations_are_idempotent_and_reject_checksum_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            migration_dir = Path(directory)
            migration = migration_dir / "0001_test.sql"
            migration.write_text("CREATE TABLE test_table (id integer);", encoding="utf-8")
            pool = _FakePool()

            async def factory(**kwargs):
                del kwargs
                return pool

            runtime = PostgresRuntime(self.settings, migration_dir=migration_dir, pool_factory=factory)
            asyncio.run(runtime.start())
            asyncio.run(runtime.apply_migrations())
            expected = hashlib.sha256(migration.read_bytes()).hexdigest()
            self.assertEqual(pool.connection.migrations["0001_test"], expected)
            insert_count = sum("INSERT INTO glafira.schema_migrations" in q for q, _ in pool.connection.executed)
            asyncio.run(runtime.apply_migrations())
            self.assertEqual(
                sum("INSERT INTO glafira.schema_migrations" in q for q, _ in pool.connection.executed),
                insert_count,
            )
            migration.write_text("DROP TABLE test_table;", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
                asyncio.run(runtime.apply_migrations())
            asyncio.run(runtime.close())


class _FakeRuntime:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy
        self.started = False
        self.migrated = False
        self.closed = False
        self.pool = object()

    @property
    def is_started(self):
        return self.started and not self.closed

    async def start(self):
        self.started = True

    async def apply_migrations(self):
        self.migrated = True

    async def health_check(self):
        return self.healthy

    async def close(self):
        self.closed = True


class MotherServerMigrationReadinessTests(unittest.TestCase):
    def test_readiness_waits_for_postgres_migrations(self) -> None:
        runtime = _FakeRuntime()
        app = create_app(postgres_runtime=runtime)
        routes = {route.path: route.endpoint for route in app.routes if hasattr(route, "endpoint")}

        async def exercise():
            async with app.router.lifespan_context(app):
                self.assertTrue(app.state.db_pool is runtime.pool)
                self.assertTrue(runtime.started)
                self.assertTrue(runtime.migrated)
                return await routes["/health/ready"](type("Request", (), {"app": app})())

        response = asyncio.run(exercise())
        self.assertEqual(response["status"], "ready")
        self.assertTrue(runtime.closed)

    def test_readiness_fails_closed_when_database_unavailable(self) -> None:
        runtime = _FakeRuntime(healthy=False)
        app = create_app(postgres_runtime=runtime)
        routes = {route.path: route.endpoint for route in app.routes if hasattr(route, "endpoint")}

        async def exercise():
            async with app.router.lifespan_context(app):
                return await routes["/health/ready"](type("Request", (), {"app": app})())

        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(exercise())
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
