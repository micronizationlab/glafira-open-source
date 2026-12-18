"""Bounded one-shot subprocess worker protocol."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 16_384
MAX_OUTPUT_BYTES = 65_536
WORKER_TIMEOUT_SECONDS = 5.0

_HAS_WAITID_WNOWAIT = os.name == "posix" and all(
    hasattr(os, name) for name in ("waitid", "P_PID", "WEXITED", "WNOHANG", "WNOWAIT")
)
_ACTIVE_WORKERS: dict[int, subprocess.Popen[bytes]] = {}
_ACTIVE_WINDOWS_JOBS: dict[int, Any] = {}
_ACTIVE_WORKERS_LOCK = threading.RLock()
_SHUTDOWN_REQUESTED = threading.Event()
_LAUNCH_CONDITION = threading.Condition()
_LAUNCHES_IN_PROGRESS = 0


class WorkerError(RuntimeError):
    """Worker failed, timed out or violated the protocol."""


class _WindowsJob:
    """Owns a kill-on-close Windows Job Object handle."""

    def __init__(self, handle: Any, kernel32: Any) -> None:
        self.handle = handle
        self.kernel32 = kernel32

    def terminate(self) -> None:
        if self.handle:
            self.kernel32.TerminateJobObject(self.handle, 1)

    def close(self) -> None:
        handle, self.handle = self.handle, None
        if handle:
            self.kernel32.CloseHandle(handle)


def _create_windows_job() -> _WindowsJob:
    import ctypes
    from ctypes import wintypes

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, wintypes.INT, wintypes.LPVOID, wintypes.DWORD
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.CreateJobObjectW(None, None)
    if not handle:
        raise WorkerError("Windows worker Job Object could not be created")
    job = _WindowsJob(handle, kernel32)
    info = ExtendedLimitInformation()
    info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(
        handle,
        9,  # JobObjectExtendedLimitInformation
        ctypes.byref(info),
        ctypes.sizeof(info),
    ):
        job.close()
        raise WorkerError("Windows worker Job Object limits could not be configured")
    return job


def _assign_suspended_windows_worker(job: _WindowsJob, process: subprocess.Popen[bytes]) -> None:
    import ctypes
    from ctypes import wintypes

    class ThreadEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ThreadID", wintypes.DWORD),
            ("th32OwnerProcessID", wintypes.DWORD),
            ("tpBasePri", wintypes.LONG),
            ("tpDeltaPri", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
        ]

    kernel32 = job.kernel32
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Thread32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry32)]
    kernel32.Thread32First.restype = wintypes.BOOL
    kernel32.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry32)]
    kernel32.Thread32Next.restype = wintypes.BOOL
    kernel32.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenThread.restype = wintypes.HANDLE
    kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
    kernel32.ResumeThread.restype = wintypes.DWORD

    process_handle = kernel32.OpenProcess(
        0x0001 | 0x0100 | 0x1000,  # PROCESS_TERMINATE | PROCESS_SET_QUOTA | PROCESS_QUERY_LIMITED_INFORMATION
        False,
        process.pid,
    )
    if not process_handle:
        raise WorkerError("Windows worker process handle could not be opened")
    try:
        if not kernel32.AssignProcessToJobObject(job.handle, process_handle):
            raise WorkerError("Windows worker could not be assigned to its Job Object")
    finally:
        kernel32.CloseHandle(process_handle)

    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000004, 0)  # TH32CS_SNAPTHREAD
    invalid_handle = ctypes.c_void_p(-1).value
    if not snapshot or snapshot == invalid_handle:
        raise WorkerError("Windows worker primary thread could not be enumerated")
    thread_ids: list[int] = []
    try:
        entry = ThreadEntry32()
        entry.dwSize = ctypes.sizeof(ThreadEntry32)
        has_entry = kernel32.Thread32First(snapshot, ctypes.byref(entry))
        while has_entry:
            if entry.th32OwnerProcessID == process.pid:
                thread_ids.append(int(entry.th32ThreadID))
            entry.dwSize = ctypes.sizeof(ThreadEntry32)
            has_entry = kernel32.Thread32Next(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)

    if len(thread_ids) != 1:
        raise WorkerError("Windows worker primary thread identity is ambiguous")
    thread_handle = kernel32.OpenThread(0x0002, False, thread_ids[0])  # THREAD_SUSPEND_RESUME
    if not thread_handle:
        raise WorkerError("Windows worker primary thread could not be opened")
    try:
        previous_suspend_count = kernel32.ResumeThread(thread_handle)
        if previous_suspend_count != 1:
            raise WorkerError("Windows worker primary thread could not be resumed safely")
    finally:
        kernel32.CloseHandle(thread_handle)


def _spawn_windows_worker(
    command: list[str],
    *,
    cwd: str,
    env: dict[str, str],
) -> tuple[subprocess.Popen[bytes], _WindowsJob]:
    job = _create_windows_job()
    process: subprocess.Popen[bytes] | None = None
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=cwd,
            env=env,
            close_fds=True,
            creationflags=0x00000004,  # CREATE_SUSPENDED
        )
        _assign_suspended_windows_worker(job, process)
        return process, job
    except Exception:
        if process is not None:
            try:
                process.kill()
                process.wait(timeout=1.0)
            except (OSError, subprocess.TimeoutExpired):
                pass
        job.terminate()
        job.close()
        raise


def _kill_worker_tree(process: subprocess.Popen[bytes]) -> None:
    """Kill the worker and descendants where the platform primitive permits.

    POSIX workers are started in a fresh session. On waitid/WNOWAIT platforms,
    callers signal the process group before Popen.wait() reaps its leader PID.
    Windows workers are assigned to a kill-on-close Job Object before their
    primary thread resumes; closing the job terminates remaining descendants.
    """
    if os.name == "posix":
        # On POSIX systems without waitid/WNOWAIT, process.wait() may already
        # have reaped the leader. Never signal a potentially reused process ID.
        if _HAS_WAITID_WNOWAIT or process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    elif os.name == "nt":
        job = _ACTIVE_WINDOWS_JOBS.get(process.pid)
        if job is not None:
            job.terminate()
        elif process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass


def _begin_worker_launch() -> None:
    global _LAUNCHES_IN_PROGRESS
    with _LAUNCH_CONDITION:
        _LAUNCHES_IN_PROGRESS += 1


def _end_worker_launch() -> None:
    global _LAUNCHES_IN_PROGRESS
    with _LAUNCH_CONDITION:
        _LAUNCHES_IN_PROGRESS -= 1
        _LAUNCH_CONDITION.notify_all()


def _register_worker(process: subprocess.Popen[bytes], job: _WindowsJob | None = None) -> None:
    with _ACTIVE_WORKERS_LOCK:
        _ACTIVE_WORKERS[process.pid] = process
        if job is not None:
            _ACTIVE_WINDOWS_JOBS[process.pid] = job
        if _SHUTDOWN_REQUESTED.is_set():
            _kill_worker_tree(process)


def _kill_registered_worker(pid: int) -> None:
    with _ACTIVE_WORKERS_LOCK:
        process = _ACTIVE_WORKERS.get(pid)
        if process is not None:
            _kill_worker_tree(process)


def _cleanup_worker(process: subprocess.Popen[bytes]) -> None:
    # Signal while the active entry is protected, then remove it before wait()
    # releases the leader PID. A concurrent SIGTERM handler cannot signal a
    # stale PID after it has been reaped.
    with _ACTIVE_WORKERS_LOCK:
        _kill_worker_tree(process)
        _ACTIVE_WORKERS.pop(process.pid, None)
        job = _ACTIVE_WINDOWS_JOBS.pop(process.pid, None)
    # Closing a kill-on-close Job Object is the final containment guarantee;
    # do it before wait() so a failed TerminateJobObject cannot hang cleanup.
    if job is not None:
        job.close()
    process.wait()


def terminate_active_workers() -> None:
    """Terminate every registered worker before the host shuts down."""
    with _ACTIVE_WORKERS_LOCK:
        for process in tuple(_ACTIVE_WORKERS.values()):
            _kill_worker_tree(process)


def _resignal_after_launches(signum: int) -> None:
    # A signal received while another thread is inside Popen must not let the
    # host exit before that process is registered and killed.
    with _LAUNCH_CONDITION:
        while _LAUNCHES_IN_PROGRESS:
            _LAUNCH_CONDITION.wait()
    os.kill(os.getpid(), signum)


def _handle_shutdown_signal(signum: int, _frame: Any) -> None:
    _SHUTDOWN_REQUESTED.set()
    terminate_active_workers()
    with _LAUNCH_CONDITION:
        launches_in_progress = _LAUNCHES_IN_PROGRESS
    if launches_in_progress:
        threading.Thread(
            target=_resignal_after_launches,
            args=(signum,),
            name="glafira-plugin-shutdown",
            daemon=True,
        ).start()
        return
    raise SystemExit(128 + signum)


def install_worker_shutdown_handlers() -> None:
    """Install host-level termination handling before serving plugin calls."""
    signal.signal(signal.SIGTERM, _handle_shutdown_signal)


def _wait_for_worker_exit(
    process: subprocess.Popen[bytes],
    overflow: threading.Event,
) -> None:
    deadline = time.monotonic() + WORKER_TIMEOUT_SECONDS
    if _HAS_WAITID_WNOWAIT:
        # WNOWAIT observes exit without reaping. This keeps the process-group
        # ID reserved until _cleanup_worker has killed remaining descendants.
        while True:
            if overflow.is_set():
                raise WorkerError("plugin worker response exceeds the size limit")
            info = os.waitid(
                os.P_PID,
                process.pid,
                os.WEXITED | os.WNOHANG | os.WNOWAIT,
            )
            if info is not None and info.si_pid == process.pid:
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, WORKER_TIMEOUT_SECONDS)
            time.sleep(min(0.01, remaining))
        return

    # POSIX implementations without waitid/WNOWAIT and Windows use the
    # direct-child wait path. Timeout/overflow still kill the group before
    # reaping where POSIX permits it; normal-exit descendant cleanup is not
    # guaranteed on these fallback platforms.
    while True:
        if overflow.is_set():
            _kill_worker_tree(process)
            raise WorkerError("plugin worker response exceeds the size limit")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, WORKER_TIMEOUT_SECONDS)
        try:
            process.wait(timeout=min(remaining, 0.05))
            return
        except subprocess.TimeoutExpired:
            continue


def invoke_worker(entrypoint: Path, plugin_dir: Path, tool_name: str, arguments: dict[str, Any]) -> Any:
    payload = json.dumps({"tool": tool_name, "arguments": arguments}, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_INPUT_BYTES:
        raise WorkerError("worker request exceeds the size limit")
    stdout_chunks: list[bytes] = []
    output_size = 0
    overflow = threading.Event()

    with tempfile.TemporaryDirectory(prefix="glafira-plugin-") as working_dir:
        # Deliberately do not inherit PATH, HOME, tokens, proxy variables or any
        # other ambient environment. The interpreter is invoked by absolute path.
        env = {"LANG": "C.UTF-8", "GLAFIRA_PLUGIN_ID": plugin_dir.name}
        process: subprocess.Popen[bytes] | None = None
        reader: threading.Thread | None = None

        def drain_stdout(stream) -> None:
            nonlocal output_size
            while True:
                chunk = os.read(stream.fileno(), 8192)
                if not chunk:
                    return
                output_size += len(chunk)
                if output_size > MAX_OUTPUT_BYTES:
                    overflow.set()
                    # Kill immediately: the host may be blocked writing the
                    # request while the worker refuses to read stdin.
                    if process is not None:
                        _kill_registered_worker(process.pid)
                    return
                stdout_chunks.append(chunk)

        try:
            _begin_worker_launch()
            try:
                command = [sys.executable, "-I", str(entrypoint)]
                if os.name == "nt":
                    process, windows_job = _spawn_windows_worker(
                        command,
                        cwd=working_dir,
                        env=env,
                    )
                    _register_worker(process, windows_job)
                else:
                    process = subprocess.Popen(
                        command,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        cwd=working_dir,
                        env=env,
                        close_fds=True,
                        start_new_session=True,
                    )
                    _register_worker(process)
            except OSError as error:
                raise WorkerError("plugin worker could not be started") from error
            finally:
                _end_worker_launch()

            if _SHUTDOWN_REQUESTED.is_set():
                raise SystemExit(128 + signal.SIGTERM)

            reader = threading.Thread(target=drain_stdout, args=(process.stdout,), daemon=True)
            reader.start()
            try:
                process.stdin.write(payload + b"\n")
                process.stdin.close()
                _wait_for_worker_exit(process, overflow)
            except (BrokenPipeError, OSError) as error:
                if overflow.is_set():
                    raise WorkerError("plugin worker response exceeds the size limit") from error
                raise WorkerError("plugin worker input channel failed") from error
            except subprocess.TimeoutExpired as error:
                raise WorkerError("plugin worker timed out") from error
        finally:
            if process is not None:
                _cleanup_worker(process)
            if reader is not None:
                reader.join(timeout=1.0)

        if overflow.is_set():
            raise WorkerError("plugin worker response exceeds the size limit")
        if reader is not None and reader.is_alive():
            raise WorkerError("plugin worker output did not close")
    if process is None or process.returncode != 0:
        raise WorkerError("plugin worker exited unsuccessfully")
    try:
        response = json.loads(b"".join(stdout_chunks))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkerError("plugin worker returned invalid JSON") from error
    if not isinstance(response, dict) or set(response) != {"result"}:
        raise WorkerError("plugin worker response shape is invalid")
    return response["result"]
