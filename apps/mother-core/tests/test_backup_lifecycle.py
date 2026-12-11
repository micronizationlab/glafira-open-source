from __future__ import annotations

import sys
import tempfile
import types
import uuid
import unittest
from pathlib import Path
from unittest.mock import patch

from glafira_core import app as core_app
from glafira_core.backup_key_store import RecoveryKeyStoreError
from glafira_core.config import Settings


class FakeKeyStore:
    def __init__(self, data_dir: Path, *, configured: bool = True) -> None:
        self.configured = configured
        self.security_dir = data_dir / "security"
        self.security_dir.mkdir(parents=True, exist_ok=True)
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

    def stop(self, timeout: float = 5.0) -> bool:
        self.stop_calls += 1
        self.stop_timeout = timeout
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
                        "status": "ready", "key_configured": True, "rotation_pending": False,
                        "scheduler_running": True
                    })
                    self.assertEqual(len(FakeScheduler.instances), 1)
                    scheduler = FakeScheduler.instances[0]
                    self.assertEqual(scheduler.start_calls, 1)
                    instance_id = scheduler.kwargs["source_instance_id"]
                    self.assertEqual(str(uuid.UUID(instance_id)), instance_id)
                    self.assertNotIn(str(self.data_dir), str(scheduler.kwargs))
                    self.assertEqual(scheduler.kwargs["application_version"], app.version)
                    scheduler.kwargs["event_sink"](
                        types.SimpleNamespace(
                            event_type="backup_succeeded",
                            occurred_at="2026-12-11T00:00:00Z",
                            backup_id="backup-1",
                            destination_id="primary",
                            code=None,
                            message=f"{self.data_dir} recovery-key-secret",
                        )
                    )
                    self.assertEqual(app.state.backup_last_event["backup_id"], "backup-1")
                    self.assertNotIn("message", app.state.backup_last_event)
                    self.assertNotIn(str(self.data_dir), str(app.state.backup_last_event))
                    self.assertNotIn("recovery-key-secret", str(app.state.backup_last_event))
                    self.assertEqual(scheduler.kwargs["key_provider"](), "recovery-key-secret")
                    self.assertEqual(store.load_calls, 1)
                    self.assertEqual(store.create_calls, 0)
                    self.assertTrue(app.state.database.check_ready())
                self.assertEqual(scheduler.stop_calls, 1)
                self.assertEqual(scheduler.stop_timeout, 60.0)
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
                    self.assertFalse((store.security_dir / "core-instance-id").exists())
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

    def test_corrupt_dpapi_store_disables_scheduler_without_blocking_core(self) -> None:
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", side_effect=RecoveryKeyStoreError("corrupt store")),
        ):
            app = self.make_app()
            async def exercise_lifespan():
                async with app.router.lifespan_context(app):
                    self.assertEqual(app.state.backup_readiness["status"], "unavailable")
                    self.assertTrue(app.state.database.check_ready())
                    self.assertEqual(FakeScheduler.instances, [])
            import asyncio
            asyncio.run(exercise_lifespan())

    def test_instance_id_is_random_and_stable_across_application_restarts(self) -> None:
        store = FakeKeyStore(self.data_dir)
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(core_app, "BackupRecoveryKeyStore", return_value=store),
            self.install_fake_scheduler_module(),
        ):
            first_app = self.make_app()
            async def first_lifespan():
                async with first_app.router.lifespan_context(first_app):
                    return FakeScheduler.instances[-1].kwargs["source_instance_id"]
            import asyncio
            first_id = asyncio.run(first_lifespan())

            second_app = self.make_app()
            async def second_lifespan():
                async with second_app.router.lifespan_context(second_app):
                    return FakeScheduler.instances[-1].kwargs["source_instance_id"]
            second_id = asyncio.run(second_lifespan())

        self.assertEqual(first_id, second_id)
        self.assertEqual(str(uuid.UUID(first_id)), first_id)
        self.assertEqual(len(FakeScheduler.instances), 2)

    def test_corrupt_instance_metadata_disables_scheduler_without_regenerating_id(self) -> None:
        store = FakeKeyStore(self.data_dir)
        instance_path = store.security_dir / "core-instance-id"
        instance_path.write_text("not-a-uuid", encoding="ascii")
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
                    self.assertEqual(FakeScheduler.instances, [])
                self.assertEqual(instance_path.read_text(encoding="ascii"), "not-a-uuid")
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
                self.assertIsNotNone(app.state.backup_scheduler)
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
