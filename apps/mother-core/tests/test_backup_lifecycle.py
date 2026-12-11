from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from glafira_core import app as core_app
from glafira_core.config import Settings


class FakeKeyStore:
    def __init__(self, _data_dir: Path, *, configured: bool = True) -> None:
        self.configured = configured
        self.create_calls = 0
        self.load_calls = 0

    def status(self) -> dict[str, bool]:
        return {"configured": self.configured, "rotation_pending": False}

    def load_current_key(self) -> str | None:
        self.load_calls += 1
        return "recovery-key-secret" if self.configured else None

    def create(self) -> str:
        self.create_calls += 1
        raise AssertionError("startup must never create recovery material")


class FakeScheduler:
    instances: list["FakeScheduler"] = []
    start_error: Exception | None = None
    start_result = True
    stop_error: Exception | None = None

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.start_calls = 0
        self.stop_calls = 0
        self.__class__.instances.append(self)

    def start(self) -> bool:
        self.start_calls += 1
        if self.__class__.start_error is not None:
            raise self.__class__.start_error
        return self.__class__.start_result

    def stop(self) -> bool:
        self.stop_calls += 1
        if self.__class__.stop_error is not None:
            raise self.__class__.stop_error
        return True


class BackupLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeScheduler.instances.clear()
        FakeScheduler.start_error = None
        FakeScheduler.start_result = True
        FakeScheduler.stop_error = None
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name)
        self.settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=self.data_dir,
            allowed_origins=("http://tauri.localhost",),
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_app(self):
        return core_app.create_app(settings=self.settings)

    def install_fake_scheduler_module(self):
        return patch.dict(
            sys.modules,
            {"glafira_core.backup_scheduler": types.SimpleNamespace(BackupScheduler=FakeScheduler)},
        )

    def test_configured_key_starts_exactly_one_scheduler_and_stops_on_shutdown(self) -> None:
        store = FakeKeyStore(self.data_dir)
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
            self.install_fake_scheduler_module(),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness, {
                        "status": "ready", "key_configured": True, "scheduler_running": True
                    })
                    self.assertEqual(len(FakeScheduler.instances), 1)
                    scheduler = FakeScheduler.instances[0]
                    self.assertEqual(scheduler.start_calls, 1)
                    self.assertEqual(scheduler.kwargs["key_provider"](), "recovery-key-secret")
                    self.assertRegex(scheduler.kwargs["source_instance_id"], r"^[a-f0-9]{32}$")
                    self.assertNotIn(str(self.data_dir), str(scheduler.kwargs))
                    self.assertEqual(scheduler.kwargs["application_version"], app.version)
                    self.assertEqual(store.load_calls, 1)
                    self.assertEqual(store.create_calls, 0)
                    self.assertTrue(app.state.database.check_ready())
                self.assertEqual(scheduler.stop_calls, 1)
                self.assertIsNone(app.state.backup_scheduler)
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_missing_key_keeps_scheduler_disabled_without_creating_key(self) -> None:
        store = FakeKeyStore(self.data_dir, configured=False)
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness, {
                        "status": "recovery_key_not_configured",
                        "key_configured": False,
                        "scheduler_running": False,
                    })
                    self.assertEqual(FakeScheduler.instances, [])
                    self.assertEqual(store.create_calls, 0)
                self.assertIsNone(app.state.backup_scheduler)
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_unsupported_platform_does_not_initialize_dpapi_store(self) -> None:
        with (
            patch.object(sys, "platform", "linux"),
            patch.object(core_app, "BackupRecoveryKeyStore") as store_factory,
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "unsupported_platform")
                    self.assertTrue(app.state.database.check_ready())
                store_factory.assert_not_called()
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_dpapi_unavailable_does_not_block_core_lite_startup(self) -> None:
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", side_effect=OSError("DPAPI unavailable")),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "unavailable")
                    self.assertTrue(app.state.database.check_ready())
                    self.assertEqual(FakeScheduler.instances, [])
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_scheduler_start_failure_does_not_block_core_lite_startup(self) -> None:
        store = FakeKeyStore(self.data_dir)
        FakeScheduler.start_error = RuntimeError("scheduler failed")
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
            self.install_fake_scheduler_module(),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "unavailable")
                    self.assertTrue(app.state.database.check_ready())
                    self.assertEqual(FakeScheduler.instances[0].start_calls, 1)
                    self.assertEqual(FakeScheduler.instances[0].stop_calls, 1)
                self.assertIsNone(app.state.backup_scheduler)
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_scheduler_stop_failure_does_not_mask_core_shutdown(self) -> None:
        store = FakeKeyStore(self.data_dir)
        FakeScheduler.stop_error = RuntimeError("scheduler stop failed")
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
            self.install_fake_scheduler_module(),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "ready")
                self.assertEqual(app.state.backup_readiness["status"], "shutdown_error")
                self.assertEqual(FakeScheduler.instances[0].stop_calls, 1)
                self.assertIsNone(app.state.backup_scheduler)
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_false_scheduler_start_result_is_reported_without_blocking_core(self) -> None:
        store = FakeKeyStore(self.data_dir)
        FakeScheduler.start_result = False
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
            self.install_fake_scheduler_module(),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "scheduler_start_failed")
                    self.assertTrue(app.state.database.check_ready())
                self.assertIsNone(app.state.backup_scheduler)
            import asyncio
            asyncio.run(exercise_lifespan())


if __name__ == "__main__":
    unittest.main()
