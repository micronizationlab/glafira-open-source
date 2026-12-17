import json
from pathlib import Path

import pytest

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
    worker.write_text("print('x' * 70000)\\n")
    with pytest.raises(WorkerError):
        invoke_worker(worker, tmp_path, "large", {})
