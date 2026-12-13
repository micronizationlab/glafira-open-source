from __future__ import annotations

import asyncio
from concurrent.futures import CancelledError
import threading
import time
import unittest
from unittest.mock import patch

import uvicorn
from fastapi import FastAPI

from glafira_core.__main__ import CoreUvicornServer
from glafira_core.task_api_runtime import TaskApiRuntime, TaskApiShuttingDown


class TaskApiRuntimeTests(unittest.TestCase):
    def test_uvicorn_closes_task_admission_before_waiting_for_requests(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)
        app = FastAPI()
        app.state.task_api_runtime = runtime
        server = CoreUvicornServer(uvicorn.Config(app, lifespan="off"), app)

        async def base_shutdown(server_instance, sockets=None):
            self.assertTrue(runtime.is_closed)

        with patch.object(uvicorn.Server, "shutdown", new=base_shutdown):
            asyncio.run(server.shutdown())
        self.assertTrue(runtime.is_closed)
        self.assertTrue(runtime.shutdown(timeout=1))

    def test_shutdown_closes_admission_before_draining_running_work(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()
        result = []

        def operation():
            started.set()
            release.wait(2)
            return "finished"

        future = runtime.submit(operation)
        self.assertTrue(started.wait(1))
        shutdown_thread = threading.Thread(
            target=lambda: result.append(runtime.shutdown(timeout=2))
        )
        shutdown_thread.start()
        deadline = time.monotonic() + 1
        while not runtime.is_closed and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(runtime.is_closed)
        with self.assertRaises(TaskApiShuttingDown):
            runtime.submit(lambda: None)
        self.assertTrue(shutdown_thread.is_alive())
        release.set()
        shutdown_thread.join(1)
        self.assertFalse(shutdown_thread.is_alive())
        self.assertEqual([True], result)
        self.assertEqual("finished", future.result(timeout=1))

    def test_shutdown_deadline_reports_incomplete_drain(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)
        started = threading.Event()
        release = threading.Event()

        def operation():
            started.set()
            release.wait(2)

        future = runtime.submit(operation)
        self.assertTrue(started.wait(1))
        started_at = time.monotonic()
        self.assertFalse(runtime.shutdown(timeout=0.05))
        self.assertLess(time.monotonic() - started_at, 0.5)
        self.assertTrue(runtime.is_closed)
        with self.assertRaises(TaskApiShuttingDown):
            runtime.submit(lambda: None)
        release.set()
        future.result(timeout=1)

    def test_queued_work_cannot_start_after_admission_closes(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()
        queued_started = threading.Event()

        running = runtime.submit(lambda: (started.set(), release.wait(2)))
        self.assertTrue(started.wait(1))
        queued = runtime.submit(queued_started.set)
        runtime.close_admission()
        release.set()
        self.assertTrue(queued.cancelled())
        with self.assertRaises(CancelledError):
            queued.result(timeout=1)
        self.assertFalse(queued_started.is_set())
        self.assertTrue(running.result(timeout=1)[1])
        self.assertTrue(runtime.shutdown(timeout=1))
        self.assertTrue(runtime.is_drained)

    def test_queued_work_is_cancelled_during_shutdown(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()

        def operation():
            started.set()
            release.wait(2)

        running = runtime.submit(operation)
        self.assertTrue(started.wait(1))
        queued = runtime.submit(lambda: "must not start")
        shutdown_result = []
        shutdown_thread = threading.Thread(
            target=lambda: shutdown_result.append(runtime.shutdown(timeout=2))
        )
        shutdown_thread.start()
        deadline = time.monotonic() + 1
        while not runtime.is_closed and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(runtime.is_closed)
        self.assertTrue(queued.cancelled())
        release.set()
        shutdown_thread.join(1)
        self.assertEqual([True], shutdown_result)
        running.result(timeout=1)

    def test_close_admission_cancels_queued_work_before_uvicorn_wait(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=2)
        started = threading.Event()
        release = threading.Event()
        running = runtime.submit(lambda: (started.set(), release.wait(2)))
        self.assertTrue(started.wait(1))
        queued = runtime.submit(lambda: self.fail("queued work must not execute"))
        runtime.close_admission(timeout=1)
        self.assertTrue(queued.cancelled())
        release.set()
        self.assertTrue(runtime.shutdown(timeout=1))
        running.result(timeout=1)

    def test_shutdown_reuses_deadline_started_by_uvicorn(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)
        started = threading.Event()
        release = threading.Event()
        future = runtime.submit(lambda: (started.set(), release.wait(2)))
        self.assertTrue(started.wait(1))
        runtime.close_admission(timeout=0.05)
        time.sleep(0.08)
        started_shutdown = time.monotonic()
        self.assertFalse(runtime.shutdown(timeout=1))
        self.assertLess(time.monotonic() - started_shutdown, 0.2)
        release.set()
        future.result(timeout=1)

    def test_worker_exception_does_not_prevent_clean_shutdown(self):
        runtime = TaskApiRuntime(max_workers=1, max_in_flight=1)

        def fail():
            raise ValueError("expected worker failure")

        future = runtime.submit(fail)
        with self.assertRaisesRegex(ValueError, "expected worker failure"):
            future.result(timeout=1)
        self.assertTrue(runtime.shutdown(timeout=1))
        self.assertTrue(runtime.shutdown(timeout=1))


if __name__ == "__main__":
    unittest.main()
