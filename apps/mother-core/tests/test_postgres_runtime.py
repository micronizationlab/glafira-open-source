from __future__ import annotations

import asyncio
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


from glafira_core.postgres_runtime import PostgresRuntime, PostgresSettings
from glafira_core.server_app import create_server_app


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
    def test_reads_required_credentials_and_loopback_defaults(self) -> None:
        with patch.dict("os.environ", {
            "GLAFIRA_POSTGRES_DATABASE": "glafira",
            "GLAFIRA_POSTGRES_USER": "glafira",
            "GLAFIRA_POSTGRES_PASSWORD": "test-only-secret",
        }, clear=True):
            settings = PostgresSettings.from_env()
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 5432)
        self.assertEqual(settings.database, "glafira")
        self.assertEqual(settings.max_pool_size, 10)

    def test_rejects_remote_host_and_unbounded_pool(self) -> None:
        with patch.dict("os.environ", {
            "GLAFIRA_POSTGRES_HOST": "192.168.1.10",
            "GLAFIRA_POSTGRES_DATABASE": "glafira",
            "GLAFIRA_POSTGRES_USER": "glafira",
            "GLAFIRA_POSTGRES_PASSWORD": "test-only-secret",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "loopback"):
                PostgresSettings.from_env()
        with self.assertRaisesRegex(ValueError, "pool bounds"):
            PostgresSettings(
                host="127.0.0.1",
                port=5432,
                database="glafira",
                user="glafira",
                password="secret",
                min_pool_size=1,
                max_pool_size=21,
            )
        with self.assertRaisesRegex(ValueError, "literal loopback"):
            PostgresSettings(
                host="localhost",
                port=5432,
                database="glafira",
                user="glafira",
                password="secret",
            )

    def test_password_is_required_and_bounded(self) -> None:
        with patch.dict("os.environ", {
            "GLAFIRA_POSTGRES_DATABASE": "glafira",
            "GLAFIRA_POSTGRES_USER": "glafira",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "PASSWORD"):
                PostgresSettings.from_env()


class PostgresRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = PostgresSettings(
            host="127.0.0.1",
            port=5432,
            database="glafira",
            user="glafira",
            password="secret-not-logged",
        )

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

    def test_start_failure_does_not_leave_pool_open_or_leak_credentials(self) -> None:
        pool = _FakePool()

        async def factory(**kwargs):
            del kwargs
            pool.connection.fetchval = failing_probe
            return pool

        async def failing_probe(query: str):
            del query
            raise OSError("sensitive connection detail")

        runtime = PostgresRuntime(self.settings, pool_factory=factory)
        with self.assertRaisesRegex(RuntimeError, "readiness probe failed") as raised:
            asyncio.run(runtime.start())
        self.assertNotIn(self.settings.password, str(raised.exception))
        self.assertNotIn("sensitive connection detail", str(raised.exception))
        self.assertTrue(pool.closed)
        self.assertFalse(runtime.is_started)

    def test_migrations_are_checksum_tracked_and_refuse_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            migration_dir = Path(directory)
            migration = migration_dir / "0001_test.sql"
            migration.write_text("CREATE TABLE test_table (id integer);", encoding="utf-8")
            pool = _FakePool()
            async def factory(**kwargs):
                del kwargs
                return pool

            runtime = PostgresRuntime(
                self.settings,
                migration_dir=migration_dir,
                pool_factory=factory,
            )
            asyncio.run(runtime.start())
            asyncio.run(runtime.apply_migrations())
            expected = hashlib.sha256(migration.read_bytes()).hexdigest()
            self.assertEqual(pool.connection.migrations["0001_test"], expected)
            executed_before = len(pool.connection.executed)
            asyncio.run(runtime.apply_migrations())
            self.assertEqual(len(pool.connection.executed), executed_before + 4)
            migration.write_text("DROP TABLE test_table;", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
                asyncio.run(runtime.apply_migrations())
            asyncio.run(runtime.close())


class _FakeServerDatabase:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy
        self.started = False
        self.migrated = False
        self.closed = False

    async def start(self) -> None:
        self.started = True

    async def apply_migrations(self) -> None:
        self.migrated = True

    async def health_check(self) -> bool:
        return self.healthy

    async def close(self) -> None:
        self.closed = True


class ServerAppTests(unittest.TestCase):
    def test_server_app_becomes_ready_only_after_postgres_bootstrap(self) -> None:
        database = _FakeServerDatabase()
        app = create_server_app(database=database)
        routes = {route.path: route.endpoint for route in app.routes if hasattr(route, "endpoint")}

        async def exercise_lifespan():
            async with app.router.lifespan_context(app):
                self.assertTrue(app.state.ready)
                return await routes["/health/live"](), await routes["/health/ready"]()

        live, ready = asyncio.run(exercise_lifespan())
        self.assertEqual(live, {"status": "live"})
        self.assertEqual(ready, {"status": "ready", "database": "ready"})
        self.assertTrue(database.started)
        self.assertTrue(database.migrated)
        self.assertTrue(database.closed)
        self.assertFalse(app.state.ready)

    def test_server_app_returns_not_ready_when_postgres_probe_fails(self) -> None:
        database = _FakeServerDatabase(healthy=False)
        app = create_server_app(database=database)
        routes = {route.path: route.endpoint for route in app.routes if hasattr(route, "endpoint")}

        async def exercise_lifespan():
            async with app.router.lifespan_context(app):
                return await routes["/health/ready"]()

        response = asyncio.run(exercise_lifespan())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.body, b'{"status":"not_ready","database":"unavailable"}')


if __name__ == "__main__":
    unittest.main()
