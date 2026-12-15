from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_task_outputs.py"
TASK_PATH = ".autonomy/tasks/active/output-task.json"
POLICY_PATH = "docs/dependencies/task-output-presence-policy.json"
AFTER_CUTOFF = "2026-12-14T16:05:00Z"


class TaskOutputPresenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self._git("init")
        self._git("config", "user.name", "Test")
        self._git("config", "user.email", "test@example.invalid")
        self._write(
            POLICY_PATH,
            {
                "policy_version": "1.0.0",
                "enforce_after": "2026-12-14T16:00:00Z",
                "grandfather_preexisting_prs": True,
                "new_task_schema_version": "1.3.0",
                "legacy_schema_versions": ["1.0.0", "1.1.0", "1.2.0"],
                "explicit_output_paths_field": "required_output_paths",
                "legacy_output_inference": True,
            },
        )
        self.base = self._commit("base")

    def tearDown(self):
        self.temp.cleanup()

    def _git(self, *args):
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            self.fail(result.stderr or result.stdout)
        return result.stdout.strip()

    def _write(self, path: str, value):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, dict):
            target.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        else:
            target.write_text(str(value), encoding="utf-8")

    def _task(self, outputs=None, allowed=None, forbidden=None, schema="1.3.0"):
        task = {
            "schema_version": schema,
            "task_id": "output-task",
            "outputs": outputs or [],
            "allowed_paths": allowed if allowed is not None else ["apps/**"],
            "forbidden_paths": forbidden or [],
        }
        if schema == "1.3.0":
            task["required_output_paths"] = outputs if outputs is not None else []
        return task

    def _commit(self, message, committer_date=None):
        self._git("add", "-A")
        env = None
        if committer_date is not None:
            env = os.environ.copy()
            env["GIT_COMMITTER_DATE"] = committer_date
        result = subprocess.run(
            ["git", "commit", "-m", message],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        if result.returncode != 0:
            self.fail(result.stderr or result.stdout)
        return self._git("rev-parse", "HEAD")

    def _validate(self, pr_created_at=AFTER_CUTOFF):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--root",
                str(self.repo),
                "--base",
                self.base,
                "--head",
                self._git("rev-parse", "HEAD"),
                "--pr-created-at",
                pr_created_at,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def _add_task(self, task):
        self._write(TASK_PATH, task)

    def test_missing_explicit_output_fails(self):
        self._add_task(self._task(outputs=["apps/core/chat_api.py"]))
        self._commit("add task with missing output")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing from PR head tree", result.stderr)

    def test_schema_1_3_requires_explicit_output_paths(self):
        task = self._task(outputs=[])
        task.pop("required_output_paths")
        self._add_task(task)
        self._commit("add schema 1.3 task without output paths")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("requires required_output_paths array", result.stderr)

    def test_added_output_in_allowed_path_passes(self):
        self._add_task(self._task(outputs=["apps/core/chat_api.py"]))
        self._write("apps/core/chat_api.py", "ROUTE = True\n")
        self._commit("add task and declared output")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Verified 1 declared", result.stdout)

    def test_preexisting_base_output_may_remain_unchanged(self):
        self._write("apps/core/existing.py", "VALUE = 1\n")
        self.base = self._commit("add existing base output")
        self._add_task(self._task(outputs=["apps/core/existing.py"]))
        self._commit("declare existing output")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_legacy_path_shaped_output_requires_schema_migration(self):
        self._add_task(
            self._task(
                outputs=["Add apps/core/legacy_output.py to the runtime"],
                schema="1.2.0",
            )
        )
        self._commit("add legacy task with path-shaped output")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("must migrate to schema 1.3.0", result.stderr)

    def test_legacy_descriptive_output_without_path_fails_closed(self):
        self._add_task(self._task(outputs=["Implement a bounded persistence repository"], schema="1.2.0"))
        self._commit("add legacy descriptive task")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("must migrate to schema 1.3.0", result.stderr)

    def test_empty_required_paths_rejects_nonempty_task_outputs(self):
        task = self._task(outputs=["Implement the encrypted persistence repository"])
        task["required_output_paths"] = []
        self._add_task(task)
        self._commit("add task with undeclared repository outputs")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("outputs is also an empty array", result.stderr)

    def test_explicit_empty_output_list_is_valid(self):
        self._add_task(self._task(outputs=[]))
        self._commit("add task that produces no repository files")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("explicitly declares no repository file outputs", result.stdout)

    def test_unsafe_parent_traversal_path_fails(self):
        self._add_task(self._task(outputs=["../outside.py"]))
        self._commit("add unsafe output declaration")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsafe repository-relative", result.stderr)

    def test_duplicate_output_paths_fail(self):
        self._add_task(self._task(outputs=["apps/core/a.py", "apps/core/a.py"]))
        self._write("apps/core/a.py", "VALUE = 1\n")
        self._commit("add duplicate output declaration")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate paths", result.stderr)

    def test_directory_output_is_rejected(self):
        self._add_task(self._task(outputs=["apps/core/output.py"]))
        self._write("apps/core/output.py/README.md", "not a file at the declared path\n")
        self._commit("add directory at output path")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("regular file", result.stderr)

    def test_symlink_output_is_rejected(self):
        self._add_task(self._task(outputs=["apps/core/output.py"]))
        target = self.repo / "apps/core/output.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to("real.py")
        self._write("apps/core/real.py", "VALUE = 1\n")
        self._commit("add symlink output")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("regular file", result.stderr)

    def test_output_outside_allowed_paths_fails(self):
        self._add_task(self._task(outputs=["apps/other/output.py"], allowed=["apps/allowed/**"]))
        self._write("apps/other/output.py", "VALUE = 1\\n")
        self._commit("add output outside allowed paths")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside task allowed_paths", result.stderr)

    def test_multiple_changed_task_records_fail(self):
        self._add_task(self._task(outputs=[]))
        second = dict(self._task(outputs=[]))
        second["task_id"] = "second-output-task"
        self._write(".autonomy/tasks/active/second-output-task.json", second)
        self._commit("add two active task records")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly one changed active task record", result.stderr)

    def test_backdated_git_commit_does_not_grandfather_post_cutoff_pr(self):
        self._add_task(self._task(outputs=["apps/core/missing.py"]))
        self._commit("backdated task commit", committer_date="2000-01-01T00:00:00Z")
        result = self._validate(AFTER_CUTOFF)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing from PR head tree", result.stderr)

    def test_forbidden_output_fails_even_when_allowed(self):
        self._add_task(
            self._task(
                outputs=["apps/core/output.py"],
                allowed=["apps/**"],
                forbidden=["apps/**"],
            )
        )
        self._write("apps/core/output.py", "VALUE = 1\n")
        self._commit("add forbidden output")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("forbidden_paths", result.stderr)

    def test_old_pr_creation_time_does_not_bypass_missing_output(self):
        self._add_task(self._task(outputs=["apps/core/missing.py"]))
        self._commit("add task with missing output")
        result = self._validate("2026-12-14T09:00:00Z")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing from PR head tree", result.stderr)

    def test_unrelated_pr_without_task_record_change_skips(self):
        self._write("apps/core/ordinary.py", "VALUE = 1\n")
        self._commit("add ordinary source file")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No active task records changed", result.stdout)


if __name__ == "__main__":
    unittest.main()
