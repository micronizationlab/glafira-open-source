from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


@unittest.skipUnless(sys.platform == "win32", "Windows process smoke test")
class WindowsProcessSmokeTests(unittest.TestCase):
    def test_sidecar_starts_on_loopback_and_serves_health(self) -> None:
        package_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            environment = os.environ.copy()
            environment["GLAFIRA_CORE_HOST"] = "127.0.0.1"
            environment["GLAFIRA_CORE_PORT"] = "0"
            environment["GLAFIRA_DATA_DIR"] = directory
            environment.pop("GLAFIRA_ALLOWED_ORIGINS", None)

            process = subprocess.Popen(
                [sys.executable, "-m", "glafira_core"],
                cwd=package_root,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                self.assertIsNotNone(process.stdout)
                startup_result: queue.Queue[str | OSError] = queue.Queue(maxsize=1)

                def read_startup_line() -> None:
                    try:
                        startup_result.put(process.stdout.readline())
                    except OSError as error:
                        startup_result.put(error)

                # Windows anonymous pipes cannot be waited on with selectors.
                # Keep the blocking read on a daemon thread and bound the wait.
                reader = threading.Thread(target=read_startup_line, daemon=True)
                reader.start()
                try:
                    startup_line = startup_result.get(timeout=10)
                except queue.Empty:
                    self.fail("Core did not publish its startup endpoint within 10 seconds")

                if isinstance(startup_line, OSError):
                    raise startup_line
                self.assertTrue(startup_line, "Core exited before publishing its bound endpoint")
                startup = json.loads(startup_line)
                self.assertEqual(startup["event"], "mother_core_socket_bound")
                self.assertEqual(startup["host"], "127.0.0.1")
                port = int(startup["port"])
                self.assertGreater(port, 0)

                deadline = time.monotonic() + 10
                response = None
                last_error = None
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        with urlopen(f"http://127.0.0.1:{port}/health/ready", timeout=1) as result:
                            response = json.loads(result.read().decode("utf-8"))
                            break
                    except (OSError, URLError, TimeoutError) as error:
                        last_error = error
                        time.sleep(0.1)

                self.assertIsNone(process.poll(), "Core process exited during startup")
                self.assertIsNotNone(response, f"Core did not become ready: {last_error}")
                self.assertEqual(response, {"status": "ready", "storage": "sqlite"})
                self.assertTrue((Path(directory) / "mother-core.sqlite3").is_file())
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                if process.stdout is not None:
                    process.stdout.close()


if __name__ == "__main__":
    unittest.main()
