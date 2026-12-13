import asyncio
import threading
import unittest

from fastapi import HTTPException

from glafira_core.tasks_api import TaskApiRuntime, _run_bounded


class TaskApiRuntimeLifecycleTests(unittest.TestCase):
    def test_normal_shutdown_closes_admission_then_drains_worker(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()

        def operation():
            started.set()
            release.wait()
            return "completed"

        async def exercise():
            worker = asyncio.create_task(_run_bounded(runtime, operation))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            shutdown = asyncio.create_task(runtime.shutdown(timeout=1))
            await asyncio.sleep(0.02)
            self.assertFalse(runtime.accepting)
            release.set()
            self.assertEqual(await worker, "completed")
            result = await shutdown
            self.assertEqual(result, {"status": "drained", "in_flight": 0})
            self.assertEqual(await runtime.shutdown(timeout=0), result)

        try:
            asyncio.run(exercise())
        finally:
            release.set()

    def test_shutdown_deadline_returns_incomplete_without_abandoning_running_thread(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()

        def operation():
            started.set()
            release.wait()
            return "finished-after-deadline"

        async def exercise():
            worker = asyncio.create_task(_run_bounded(runtime, operation))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            result = await runtime.shutdown(timeout=0.02)
            self.assertEqual(result["status"], "incomplete")
            self.assertEqual(result["in_flight"], 1)
            with self.assertRaises(HTTPException) as raised:
                await _run_bounded(runtime, lambda: "must not start")
            self.assertEqual(raised.exception.status_code, 503)
            release.set()
            self.assertEqual(await worker, "finished-after-deadline")

        try:
            asyncio.run(exercise())
        finally:
            release.set()

    def test_queued_work_is_cancelled_after_deadline_but_running_work_finishes(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()

        def blocked():
            started.set()
            release.wait()
            return "running-finished"

        async def exercise():
            running = asyncio.create_task(_run_bounded(runtime, blocked))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            queued = asyncio.create_task(_run_bounded(runtime, lambda: "queued-ran"))
            await asyncio.sleep(0)
            result = await runtime.shutdown(timeout=0.02)
            self.assertEqual(result["status"], "incomplete")
            release.set()
            self.assertEqual(await running, "running-finished")
            with self.assertRaises(HTTPException) as raised:
                await queued
            self.assertEqual(raised.exception.status_code, 503)

        try:
            asyncio.run(exercise())
        finally:
            release.set()

    def test_operation_capacity_still_returns_429(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)
        started = threading.Event()
        release = threading.Event()

        def blocked():
            started.set()
            release.wait()
            return "finished"

        async def exercise():
            worker = asyncio.create_task(_run_bounded(runtime, blocked))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            with self.assertRaises(HTTPException) as raised:
                await _run_bounded(runtime, lambda: "must not start")
            self.assertEqual(raised.exception.status_code, 429)
            release.set()
            self.assertEqual(await worker, "finished")
            self.assertEqual((await runtime.shutdown(timeout=1))["status"], "drained")

        try:
            asyncio.run(exercise())
        finally:
            release.set()

    def test_body_read_capacity_still_returns_429(self):
        runtime = TaskApiRuntime(max_body_reads=1)

        class ImmediateRequest:
            headers = {}

            async def stream(self):
                yield b"{}"

        async def exercise():
            self.assertEqual(runtime.acquire_body_slot(), "acquired")
            try:
                from glafira_core.tasks_api import _read_bounded_body
                with self.assertRaises(HTTPException) as raised:
                    await _read_bounded_body(ImmediateRequest(), runtime)
                self.assertEqual(raised.exception.status_code, 429)
            finally:
                runtime.release_body_slot()
            self.assertEqual((await runtime.shutdown(timeout=1))["status"], "drained")

        asyncio.run(exercise())

    def test_worker_exception_releases_capacity(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)

        def fail():
            raise RuntimeError("worker failure")

        async def exercise():
            with self.assertRaisesRegex(RuntimeError, "worker failure"):
                await _run_bounded(runtime, fail)
            self.assertEqual(runtime.in_flight, 0)
            self.assertEqual(await _run_bounded(runtime, lambda: "recovered"), "recovered")
            result = await runtime.shutdown(timeout=1)
            self.assertEqual(result["status"], "drained")

        asyncio.run(exercise())

    def test_request_cancellation_does_not_cancel_running_thread(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)
        started = threading.Event()
        release = threading.Event()

        def operation():
            started.set()
            release.wait()
            return "completed"

        async def exercise():
            worker = asyncio.create_task(_run_bounded(runtime, operation))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            worker.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await worker
            self.assertEqual(runtime.in_flight, 1)
            release.set()
            result = await runtime.shutdown(timeout=1)
            self.assertEqual(result["status"], "drained")
            self.assertEqual(result["in_flight"], 0)

        try:
            asyncio.run(exercise())
        finally:
            release.set()


if __name__ == "__main__":
    unittest.main()
