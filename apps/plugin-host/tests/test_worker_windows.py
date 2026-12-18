from __future__ import annotations

import ctypes
import os
import tempfile
import unittest
from pathlib import Path

from glafira_plugin_host.worker import invoke_worker


@unittest.skipUnless(os.name == "nt", "Windows Job Object integration test")
class WindowsJobObjectTests(unittest.TestCase):
    def test_normal_worker_exit_terminates_descendant_process(self) -> None:
        with tempfile.TemporaryDirectory(prefix="glafira-plugin-win-test-") as directory:
            plugin_dir = Path(directory) / "sample-plugin"
            plugin_dir.mkdir()
            entrypoint = plugin_dir / "entry.py"
            entrypoint.write_text(
                "import json, subprocess, sys\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                "print(json.dumps({'result': child.pid}), flush=True)\n",
                encoding="utf-8",
            )

            child_pid = invoke_worker(entrypoint, plugin_dir, "spawn-child", {})
            self.assertIsInstance(child_pid, int)
            self.assertGreater(child_pid, 0)

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            kernel32.OpenProcess.restype = ctypes.c_void_p
            kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel32.WaitForSingleObject.restype = ctypes.c_uint32
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_int

            synchronize = 0x00100000
            wait_object_0 = 0x00000000
            process_handle = kernel32.OpenProcess(synchronize, False, child_pid)
            if not process_handle:
                # ERROR_INVALID_PARAMETER means the process has already exited.
                self.assertEqual(ctypes.get_last_error(), 87)
                return
            try:
                wait_result = kernel32.WaitForSingleObject(process_handle, 5000)
                self.assertEqual(wait_result, wait_object_0, "descendant escaped its Job Object")
            finally:
                kernel32.CloseHandle(process_handle)


if __name__ == "__main__":
    unittest.main()
