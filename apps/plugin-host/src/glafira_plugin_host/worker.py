"""Bounded one-shot subprocess worker protocol."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 16_384
MAX_OUTPUT_BYTES = 65_536
WORKER_TIMEOUT_SECONDS = 5.0


class WorkerError(RuntimeError):
    """Worker failed, timed out or violated the protocol."""


def _kill_worker_tree(process: subprocess.Popen[bytes]) -> None:
    """Kill the worker and its descendants where the OS primitive permits.

    POSIX workers are started in a fresh session, so the process group can be
    terminated even when the direct child has already exited. Windows still
    needs a Job Object launcher; Popen.kill() only stops the direct process.
    """
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        process.kill()


def invoke_worker(entrypoint: Path, plugin_dir: Path, tool_name: str, arguments: dict[str, Any]) -> Any:
    payload = json.dumps({"tool": tool_name, "arguments": arguments}, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_INPUT_BYTES:
        raise WorkerError("worker request exceeds the size limit")
    stdout_chunks: list[bytes] = []
    output_size = 0
    overflow = threading.Event()

    def drain_stdout(stream) -> None:
        nonlocal output_size
        while True:
            chunk = stream.read(8192)
            if not chunk:
                return
            output_size += len(chunk)
            if output_size > MAX_OUTPUT_BYTES:
                overflow.set()
                _kill_worker_tree(process)
                return
            stdout_chunks.append(chunk)

    with tempfile.TemporaryDirectory(prefix="glafira-plugin-") as working_dir:
        # Deliberately do not inherit PATH, HOME, tokens, proxy variables or any
        # other ambient environment. The interpreter is invoked by absolute path.
        env = {"LANG": "C.UTF-8", "GLAFIRA_PLUGIN_ID": plugin_dir.name}
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", str(entrypoint)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=working_dir,
                env=env,
                close_fds=True,
                start_new_session=(os.name == "posix"),
            )
        except OSError as error:
            raise WorkerError("plugin worker could not be started") from error
        reader = threading.Thread(target=drain_stdout, args=(process.stdout,), daemon=True)
        reader.start()
        try:
            process.stdin.write(payload + b"\n")
            process.stdin.close()
            return_code = process.wait(timeout=WORKER_TIMEOUT_SECONDS)
        except (BrokenPipeError, OSError) as error:
            _kill_worker_tree(process)
            process.wait()
            raise WorkerError("plugin worker input channel failed") from error
        except subprocess.TimeoutExpired as error:
            _kill_worker_tree(process)
            process.wait()
            raise WorkerError("plugin worker timed out") from error
        finally:
            # On POSIX, always kill the process group: the direct worker may
            # have exited successfully while a descendant is still running.
            _kill_worker_tree(process)
            if process.poll() is None:
                process.wait()
            reader.join(timeout=1.0)
        if overflow.is_set():
            raise WorkerError("plugin worker response exceeds the size limit")
        if reader.is_alive():
            raise WorkerError("plugin worker output did not close")
    if return_code != 0:
        raise WorkerError("plugin worker exited unsuccessfully")
    try:
        response = json.loads(b"".join(stdout_chunks))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("plugin worker returned invalid JSON") from error
    if not isinstance(response, dict) or set(response) != {"result"}:
        raise WorkerError("plugin worker response shape is invalid")
    return response["result"]
