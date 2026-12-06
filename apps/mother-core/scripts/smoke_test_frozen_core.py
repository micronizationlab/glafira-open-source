from __future__ import annotations

import json
import queue
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


class RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        raise urllib.error.HTTPError(
            request.full_url, code, "redirects are not allowed", headers, file_pointer
        )


def _stop_process(
    process: subprocess.Popen[str],
    stdout_reader: threading.Thread,
    stderr_reader: threading.Thread,
    stderr_lines: list[str],
) -> str:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)

    stdout_reader.join(timeout=2)
    stderr_reader.join(timeout=2)
    if stdout_reader.is_alive() and process.stdout is not None:
        process.stdout.close()
        stdout_reader.join(timeout=1)
    if stderr_reader.is_alive() and process.stderr is not None:
        process.stderr.close()
        stderr_reader.join(timeout=1)

    if process.stdout is not None and not process.stdout.closed:
        process.stdout.close()
    if process.stderr is not None and not process.stderr.closed:
        process.stderr.close()
    return "".join(stderr_lines[-30:])


def main() -> int:
    core_root = Path(__file__).resolve().parents[1]
    executable = core_root / "dist" / "GLAFIRA-Core-Lite" / "GLAFIRA-Core-Lite.exe"
    if not executable.is_file():
        raise SystemExit(f"frozen Core Lite executable does not exist: {executable}")

    with tempfile.TemporaryDirectory(prefix="glafira-core-smoke-") as data_dir:
        # Deliberately do not inherit GitHub runner credentials or arbitrary caller
        # environment variables into the child process.
        child_env = {
            "SystemRoot": r"C:\Windows",
            "WINDIR": r"C:\Windows",
            "TEMP": data_dir,
            "TMP": data_dir,
            "GLAFIRA_CORE_PROFILE": "local",
            "GLAFIRA_CORE_HOST": "127.0.0.1",
            "GLAFIRA_CORE_PORT": "0",
            "GLAFIRA_DATA_DIR": str(Path(data_dir).resolve()),
        }
        process = subprocess.Popen(
            [r"dist\GLAFIRA-Core-Lite\GLAFIRA-Core-Lite.exe"],
            cwd=str(core_root),
            env=child_env,
            shell=False,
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
            first_line = True
            try:
                # Capture the startup record, then keep draining stdout until EOF.
                # Otherwise a verbose child can fill the pipe and block before readiness.
                for line in process.stdout:
                    if first_line:
                        output.put(line)
                        first_line = False
                if first_line:
                    output.put(None)
            except (OSError, ValueError):
                if first_line:
                    output.put(None)

        def read_stderr() -> None:
            assert process.stderr is not None
            try:
                stderr_lines.extend(process.stderr.readlines())
            except (OSError, ValueError):
                return

        stdout_reader = threading.Thread(target=read_startup_line, daemon=True)
        stderr_reader = threading.Thread(target=read_stderr, daemon=True)
        stdout_reader.start()
        stderr_reader.start()

        try:
            startup_deadline = time.monotonic() + 20
            startup_line: str | None = None
            while time.monotonic() < startup_deadline:
                if process.poll() is not None:
                    diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                    raise RuntimeError(
                        f"Core Lite exited before startup (code {process.returncode}); stderr={diagnostic}"
                    )
                try:
                    startup_line = output.get(timeout=0.2)
                    break
                except queue.Empty:
                    continue

            if not startup_line:
                diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                raise TimeoutError(
                    "Core Lite did not emit its bound-socket startup record; "
                    f"exit={process.returncode}; stderr={diagnostic}"
                )

            try:
                startup = json.loads(startup_line)
            except json.JSONDecodeError as exc:
                diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                raise RuntimeError(f"invalid Core Lite startup JSON: {exc}; stderr={diagnostic}") from exc
            if startup.get("event") != "mother_core_socket_bound":
                diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                raise RuntimeError(f"unexpected Core Lite startup event; stderr={diagnostic}")
            if startup.get("host") != "127.0.0.1":
                diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                raise RuntimeError(f"Core Lite attempted to bind outside loopback; stderr={diagnostic}")
            port = startup.get("port")
            if type(port) is not int or not 1 <= port <= 65535:
                diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                raise RuntimeError(f"Core Lite emitted an invalid port; stderr={diagnostic}")

            url = f"http://127.0.0.1:{port}/health/ready"
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), RejectRedirects())
            ready_deadline = time.monotonic() + 20
            last_error: Exception | None = None
            while time.monotonic() < ready_deadline:
                if process.poll() is not None:
                    diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
                    raise RuntimeError(
                        f"Core Lite exited before readiness (code {process.returncode}); "
                        f"last_error={last_error}; stderr={diagnostic}"
                    )
                try:
                    request = urllib.request.Request(
                        url,
                        headers={"Host": f"127.0.0.1:{port}", "Connection": "close"},
                    )
                    with opener.open(request, timeout=1) as response:
                        body = json.loads(response.read().decode("utf-8"))
                        if response.geturl() == url and response.status == 200 and body.get("status") == "ready":
                            print("FROZEN_CORE_READY")
                            return 0
                        last_error = RuntimeError(
                            f"unexpected readiness response: URL={response.geturl()}, "
                            f"HTTP={response.status}, body={body!r}"
                        )
                except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                    last_error = exc
                time.sleep(0.1)

            diagnostic = _stop_process(process, stdout_reader, stderr_reader, stderr_lines)
            raise TimeoutError(
                f"Core Lite did not become ready: {last_error}; stderr={diagnostic}"
            )
        finally:
            _stop_process(process, stdout_reader, stderr_reader, stderr_lines)


if __name__ == "__main__":
    raise SystemExit(main())
