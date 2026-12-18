import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import glafira_plugin_host.worker as worker_module
from glafira_plugin_host.worker import WorkerError, invoke_worker


def test_worker_runs_out_of_process_with_bounded_protocol(tmp_path):
    worker = tmp_path / "worker.py"
    worker.write_text("import json,sys\nrequest=json.loads(sys.stdin.readline())\nprint(json.dumps({'result': {'echo': request['tool']}}))\n")
    result = invoke_worker(worker, tmp_path, "ping", {})
    assert result == {"echo": "ping"}


def test_worker_timeout_is_enforced(tmp_path):
    worker = tmp_path / "slow.py"
    worker.write_text("import time\ntime.sleep(10)\n")
    with pytest.raises(WorkerError):
        invoke_worker(worker, tmp_path, "slow", {})


def test_worker_output_limit_is_enforced(tmp_path):
    worker = tmp_path / "large.py"
    worker.write_text("print('x' * 70000)\n")
    with pytest.raises(WorkerError):
        invoke_worker(worker, tmp_path, "large", {})


@pytest.mark.skipif(os.name != "posix", reason="POSIX process groups are not available on Windows")
def test_timeout_kills_worker_descendants(tmp_path, monkeypatch):
    marker = tmp_path / "descendant-survived"
    child_code = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('survived')"
    )
    worker = tmp_path / "spawner.py"
    worker.write_text(
        "import subprocess,sys,time\n"
        f"subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "time.sleep(30)\n"
    )
    monkeypatch.setattr(worker_module, "WORKER_TIMEOUT_SECONDS", 0.2)

    with pytest.raises(WorkerError, match="timed out"):
        invoke_worker(worker, tmp_path, "spawn", {})

    time.sleep(1.0)
    assert not marker.exists()

@pytest.mark.skipif(not worker_module._HAS_WAITID_WNOWAIT, reason="normal-exit descendant cleanup requires waitid(WNOWAIT)")
def test_worker_exit_kills_detached_lifetime_descendants(tmp_path):
    marker = tmp_path / "descendant-survived"
    child_code = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('survived')"
    )
    worker = tmp_path / "exiting-spawner.py"
    worker.write_text(
        "import json,subprocess,sys\n"
        f"subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "print(json.dumps({'result': True}))\n"
    )

    assert invoke_worker(worker, tmp_path, "spawn", {}) is True
    time.sleep(1.0)
    assert not marker.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process groups are not available on Windows")
def test_host_sigterm_kills_active_worker_descendants(tmp_path):
    marker = tmp_path / "descendant-survived"
    started = tmp_path / "worker-started"
    child_code = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('survived')"
    )
    worker = tmp_path / "sigterm-spawner.py"
    worker.write_text(
        "import subprocess,sys,time; from pathlib import Path\n"
        f"subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        f"Path({str(started)!r}).write_text('started')\n"
        "time.sleep(30)\n"
    )
    harness = tmp_path / "host.py"
    harness.write_text(
        "import sys; from pathlib import Path\n"
        "from glafira_plugin_host.worker import install_worker_shutdown_handlers, invoke_worker\n"
        "install_worker_shutdown_handlers()\n"
        "invoke_worker(Path(sys.argv[1]), Path(sys.argv[2]), 'spawn', {})\n"
    )
    host = subprocess.Popen(
        [sys.executable, str(harness), str(worker), str(tmp_path)],
        cwd=Path.cwd(),
        env=os.environ.copy(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 5.0
        while not started.exists() and host.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert started.exists()
        os.kill(host.pid, signal.SIGTERM)
        host.wait(timeout=5.0)
        time.sleep(1.0)
        assert not marker.exists()
    finally:
        if host.poll() is None:
            host.kill()
            host.wait()


def test_output_overflow_interrupts_large_stdin_write(tmp_path):
    worker = tmp_path / "overflow-before-read.py"
    worker.write_text(
        "import os,time\n"
        "os.write(1, b'x' * 70000)\n"
        "time.sleep(30)\n"
    )
    arguments = {"padding": "x" * 15000}

    with pytest.raises(WorkerError, match="response exceeds the size limit"):
        invoke_worker(worker, tmp_path, "overflow", arguments)
