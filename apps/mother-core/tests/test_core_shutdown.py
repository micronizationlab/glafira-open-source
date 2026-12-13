from __future__ import annotations

import asyncio
import hashlib
import hmac
import http.client
import json
import os
import queue
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from glafira_core.app import _stop_backup_scheduler, create_app
from glafira_core.config import Settings


class CoreProcessShutdownTests(unittest.TestCase):
    def test_backup_scheduler_waits_for_active_backup_to_finish(self):
        backup_finished = threading.Event()
        stop_started = threading.Event()

        class ActiveBackupScheduler:
            def stop(self, timeout):
                stop_started.set()
                return backup_finished.wait(timeout=timeout)

        application = SimpleNamespace(
            state=SimpleNamespace(backup_scheduler=ActiveBackupScheduler())
        )
        release = threading.Thread(
            target=lambda: (stop_started.wait(timeout=1), time.sleep(0.05), backup_finished.set()),
            daemon=True,
        )
        release.start()
        _stop_backup_scheduler(application)
        release.join(timeout=1)
        self.assertTrue(backup_finished.is_set())
        self.assertEqual(application.state.backup_readiness["status"], "stopped")


    def test_backup_scheduler_shutdown_does_not_block_bridge_event_loop(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                profile="local",
                host="127.0.0.1",
                port=0,
                data_dir=Path(directory),
                allowed_origins=("http://tauri.localhost",),
            )
            app = create_app(settings=settings)
            stop_started = threading.Event()
            release_stop = threading.Event()
            stop_completed = threading.Event()

            def blocking_stop(_application):
                stop_started.set()
                completed = release_stop.wait(timeout=1.0)
                stop_completed.set()
                return completed

            async def exercise_lifespan():
                with (
                    patch("glafira_core.app._start_backup_scheduler"),
                    patch("glafira_core.app._stop_backup_scheduler", side_effect=blocking_stop),
                ):
                    async with app.router.lifespan_context(app):
                        async def release_from_event_loop():
                            await asyncio.to_thread(stop_started.wait, 1.0)
                            await asyncio.sleep(0.05)
                            release_stop.set()

                        release_task = asyncio.create_task(release_from_event_loop())
                    await release_task

            asyncio.run(exercise_lifespan())
            self.assertTrue(stop_completed.is_set())
            self.assertTrue(release_stop.is_set())

    def test_backup_scheduler_shutdown_outcome_is_logged_without_exception_details(self):
        class IncompleteScheduler:
            def stop(self, timeout):
                self.timeout = timeout
                return False

        scheduler = IncompleteScheduler()
        application = SimpleNamespace(
            state=SimpleNamespace(backup_scheduler=scheduler)
        )
        with self.assertLogs("glafira_core.app", level="WARNING") as captured:
            _stop_backup_scheduler(application)
        self.assertEqual(scheduler.timeout, 60.0)
        self.assertEqual(
            application.state.backup_readiness["status"], "shutdown_incomplete"
        )
        self.assertTrue(any("shutdown incomplete" in line for line in captured.output))

    def test_backup_scheduler_shutdown_error_logs_only_error_type(self):
        class BrokenScheduler:
            def stop(self, timeout):
                raise RuntimeError("secret-bearing internal detail")

        application = SimpleNamespace(
            state=SimpleNamespace(backup_scheduler=BrokenScheduler())
        )
        with self.assertLogs("glafira_core.app", level="WARNING") as captured:
            _stop_backup_scheduler(application)
        self.assertEqual(
            application.state.backup_readiness["status"], "shutdown_error"
        )
        self.assertTrue(any("RuntimeError" in line for line in captured.output))
        self.assertFalse(any("secret-bearing" in line for line in captured.output))

    def test_supervisor_shutdown_challenge_stops_real_core_process(self):
        with tempfile.TemporaryDirectory() as data_dir:
            environment = os.environ.copy()
            source_root = Path(__file__).resolve().parents[1] / "src"
            environment.update(
                {
                    "GLAFIRA_CORE_PROFILE": "local",
                    "GLAFIRA_CORE_HOST": "127.0.0.1",
                    "GLAFIRA_CORE_PORT": "0",
                    "GLAFIRA_DATA_DIR": str(Path(data_dir).resolve()),
                    "GLAFIRA_CORE_BOOTSTRAP_STDIN": "1",
                    "GLAFIRA_ALLOWED_ORIGINS": "http://tauri.localhost",
                    "PYTHONPATH": os.pathsep.join(
                        [str(source_root), environment.get("PYTHONPATH", "")]
                    ),
                }
            )
            setup_token = secrets.token_hex(32).encode("ascii")
            bridge_secret = secrets.token_hex(32).encode("ascii")
            process = subprocess.Popen(
                [sys.executable, "-m", "glafira_core"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=environment,
                bufsize=0,
            )
            line_queue: queue.Queue[bytes] = queue.Queue(maxsize=1)
            reader = threading.Thread(
                target=lambda: line_queue.put(process.stdout.readline()),
                name="core-startup-record-reader",
                daemon=True,
            )
            connection = None
            reader.start()
            try:
                process.stdin.write(setup_token + b"\n" + bridge_secret + b"\n")
                process.stdin.flush()
                process.stdin.close()
                try:
                    startup_line = line_queue.get(timeout=30)
                except queue.Empty:
                    self.fail("Core did not publish its bound loopback socket")
                startup = json.loads(startup_line.decode("utf-8"))
                self.assertEqual(startup.get("event"), "mother_core_socket_bound")
                port = int(startup["port"])
                host_header = f"127.0.0.1:{port}"
                connection = http.client.HTTPConnection(
                    "127.0.0.1", port, timeout=5
                )

                ready = False
                for _ in range(100):
                    try:
                        connection.request(
                            "GET", "/health/ready", headers={"Host": host_header}
                        )
                        response = connection.getresponse()
                        response.read()
                        if response.status == 200:
                            ready = True
                            break
                    except OSError:
                        connection.close()
                        connection = http.client.HTTPConnection(
                            "127.0.0.1", port, timeout=5
                        )
                    time.sleep(0.1)
                self.assertTrue(ready, "Core did not become ready")

                nonce = secrets.token_hex(32)
                connection.request(
                    "GET",
                    f"/internal/bridge/shutdown/challenge?nonce={nonce}",
                    headers={
                        "Host": host_header,
                        "X-GLAFIRA-Bridge-Shutdown-Request": hmac.new(
                            bridge_secret,
                            b"GET\n/internal/bridge/shutdown/challenge\n" + bytes.fromhex(nonce),
                            hashlib.sha256,
                        ).hexdigest(),
                    },
                )
                challenge_response = connection.getresponse()
                self.assertEqual(challenge_response.status, 200)
                challenge = json.loads(challenge_response.read().decode("utf-8"))
                expected_server_proof = hmac.new(
                    bridge_secret, bytes.fromhex(nonce), hashlib.sha256
                ).hexdigest()
                self.assertEqual(challenge["proof"], expected_server_proof)

                shutdown_proof = hmac.new(
                    bridge_secret,
                    b"POST\n/internal/bridge/shutdown\n" + bytes.fromhex(nonce),
                    hashlib.sha256,
                ).hexdigest()
                connection.request(
                    "POST",
                    "/internal/bridge/shutdown",
                    body=b"",
                    headers={
                        "Host": host_header,
                        "Content-Length": "0",
                        "X-GLAFIRA-Bridge-Shutdown-Nonce": nonce,
                        "X-GLAFIRA-Bridge-Shutdown-Proof": shutdown_proof,
                    },
                )
                shutdown_response = connection.getresponse()
                self.assertEqual(shutdown_response.status, 202)
                self.assertEqual(
                    json.loads(shutdown_response.read().decode("utf-8"))["status"],
                    "shutting_down",
                )
                self.assertEqual(process.wait(timeout=15), 0)
            finally:
                if connection is not None:
                    connection.close()
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                reader.join(timeout=1)


if __name__ == "__main__":
    unittest.main()
