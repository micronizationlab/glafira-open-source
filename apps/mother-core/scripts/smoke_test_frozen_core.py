from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable", required=True, type=Path)
    args = parser.parse_args()
    executable = args.executable.resolve()
    if not executable.is_file():
        raise SystemExit(f"executable does not exist: {executable}")

    with tempfile.TemporaryDirectory(prefix="glafira-core-smoke-") as data_dir:
        env = os.environ.copy()
        env.update(
            GLAFIRA_CORE_PROFILE="local",
            GLAFIRA_CORE_HOST="127.0.0.1",
            GLAFIRA_CORE_PORT="0",
            GLAFIRA_DATA_DIR=str(Path(data_dir).resolve()),
        )
        env.pop("GLAFIRA_ALLOWED_ORIGINS", None)
        process = subprocess.Popen(
            [str(executable)],
            cwd=str(executable.parent),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        output: queue.Queue[str | None] = queue.Queue()
        stderr_lines: list[str] = []

        def read_startup_line() -> None:
            assert process.stdout is not None
            try:
                output.put(process.stdout.readline())
            except (OSError, ValueError):
                output.put(None)

        def read_stderr() -> None:
            assert process.stderr is not None
            stderr_lines.extend(process.stderr.readlines())

        reader = threading.Thread(target=read_startup_line, daemon=True)
        stderr_reader = threading.Thread(target=read_stderr, daemon=True)
        reader.start()
        stderr_reader.start()
        try:
            deadline = time.monotonic() + 20
            startup_line: str | None = None
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"Core Lite exited before startup (code {process.returncode})")
                try:
                    startup_line = output.get(timeout=0.2)
                    break
                except queue.Empty:
                    continue
            if not startup_line:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                reader.join(timeout=2)
                stderr_reader.join(timeout=2)
                diagnostic = "".join(stderr_lines[-30:])
                raise TimeoutError(
                    "Core Lite did not emit its bound-socket startup record; "
                    f"exit={process.returncode}; stderr={diagnostic}"
                )
            startup = json.loads(startup_line)
            if startup.get("event") != "mother_core_socket_bound":
                raise RuntimeError("Core Lite emitted an unexpected startup event")
            if startup.get("host") != "127.0.0.1":
                raise RuntimeError("Core Lite attempted to bind outside loopback")
            port = startup.get("port")
            if not isinstance(port, int) or not 1 <= port <= 65535:
                raise RuntimeError("Core Lite emitted an invalid bound port")

            url = f"http://127.0.0.1:{port}/health/ready"
            ready_deadline = time.monotonic() + 20
            last_error: Exception | None = None
            while time.monotonic() < ready_deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"Core Lite exited before readiness (code {process.returncode})")
                try:
                    request = urllib.request.Request(
                        url,
                        headers={"Host": f"127.0.0.1:{port}", "Connection": "close"},
                    )
                    with urllib.request.urlopen(request, timeout=1) as response:
                        body = json.loads(response.read().decode("utf-8"))
                        if response.status == 200 and body.get("status") == "ready":
                            print("FROZEN_CORE_READY")
                            return 0
                        last_error = RuntimeError(
                            f"unexpected readiness response: HTTP {response.status}, body={body!r}"
                        )
                        time.sleep(0.1)
                except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                    last_error = exc
                    time.sleep(0.1)
            raise TimeoutError(f"Core Lite did not become ready: {last_error}")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            reader.join(timeout=2)
            stderr_reader.join(timeout=2)
            if reader.is_alive() and process.stdout is not None:
                process.stdout.close()
                reader.join(timeout=1)
            if stderr_reader.is_alive() and process.stderr is not None:
                process.stderr.close()
                stderr_reader.join(timeout=1)
            if process.stdout is not None and not process.stdout.closed:
                process.stdout.close()
            if process.stderr is not None and not process.stderr.closed:
                process.stderr.close()


if __name__ == "__main__":
    raise SystemExit(main())
