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
                "deferred_output_allowlist": [],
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


    def _deferred_entry(self, paths=None, artifact=None):
        return {
            "task_id": "desktop-lockfile-baseline-513",
            "idempotency_key": "desktop-lockfile-baseline-513-v1",
            "paths": paths or [
                "apps/mother-desktop/package-lock.json",
                "apps/mother-desktop/src-tauri/Cargo.lock",
            ],
            "artifact": artifact or {
                "source_run_id": "49458677017",
                "source_sha": "0678c17a35dd1b8cd4861c89b30048c6322c0fee",
                "source_branch": "fix/desktop-workflow-input-context-2026-12-15",
                "artifact_id": "16841801290",
                "artifact_name": "GLAFIRA-Desktop-Dependency-Lock-Baseline",
                "artifact_digest": "sha256:d21c84612b7d1f6cc24c1fe2f8789095ad9ea2312ec0ccc3f1cbcbc07ed8061c",
                "target_branch": "maintenance/desktop-lockfiles-513",
                "promotion_workflow": ".github/workflows/desktop-lockfile-baseline.yml",
            },
            "reason": "Trusted exact-artifact promotion only.",
        }

    def _set_base_deferred_policy(self, entries):
        policy = json.loads((self.repo / POLICY_PATH).read_text(encoding="utf-8"))
        policy["deferred_output_allowlist"] = entries
        self._write(POLICY_PATH, policy)
        self.base = self._commit("base policy with deferred-output allowlist")

    def _desktop_task(self, outputs=None, allowed=None, forbidden=None, idempotency_key="desktop-lockfile-baseline-513-v1"):
        outputs = outputs or [
            TASK_PATH,
            "apps/mother-desktop/package-lock.json",
            "apps/mother-desktop/src-tauri/Cargo.lock",
        ]
        return {
            "schema_version": "1.3.0",
            "task_id": "desktop-lockfile-baseline-513",
            "idempotency_key": idempotency_key,
            "required_output_paths": outputs,
            "allowed_paths": allowed if allowed is not None else [
                TASK_PATH,
                "apps/mother-desktop/package-lock.json",
                "apps/mother-desktop/src-tauri/Cargo.lock",
            ],
            "forbidden_paths": forbidden or [],
        }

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


    def test_exact_base_allowlist_defers_only_two_desktop_lockfiles(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task())
        self._commit("add desktop lockfile task with exact deferred outputs")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("deferred exactly 2 output(s)", result.stdout)

    def test_pr_head_cannot_self_authorize_deferred_outputs(self):
        self._add_task(self._desktop_task())
        policy = json.loads((self.repo / POLICY_PATH).read_text(encoding="utf-8"))
        policy["deferred_output_allowlist"] = [self._deferred_entry()]
        self._write(POLICY_PATH, policy)
        self._commit("attempt to self-authorize deferred outputs in PR head")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing from PR head tree", result.stderr)

    def test_wrong_idempotency_key_fails_closed(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task(idempotency_key="wrong-key"))
        self._commit("add task with wrong deferred-output idempotency key")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("idempotency_key does not match", result.stderr)

    def test_deferred_outputs_must_remain_in_required_output_paths(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task(outputs=[TASK_PATH]))
        self._commit("omit deferred outputs from task declaration")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("remain in required_output_paths", result.stderr)

    def test_deferred_outputs_must_be_allowed_and_not_forbidden(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task(allowed=[TASK_PATH]))
        self._commit("defer output outside allowed paths")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside task allowed_paths", result.stderr)

    def test_deferred_outputs_cannot_be_manually_added_to_pr_diff(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task())
        self._write("apps/mother-desktop/package-lock.json", "manual\n")
        self._commit("attempt to manually add deferred output")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("must not be manually present", result.stderr)

    def test_deferred_outputs_must_be_absent_from_base(self):
        self._write("apps/mother-desktop/package-lock.json", "pre-existing\n")
        self._set_base_deferred_policy([self._deferred_entry()])
        self._add_task(self._desktop_task())
        self._commit("defer output already present in base")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("must be absent from both base and PR head", result.stderr)

    def test_duplicate_deferred_allowlist_entries_fail(self):
        entry = self._deferred_entry()
        self._set_base_deferred_policy([entry, entry])
        self._add_task(self._desktop_task())
        self._commit("add duplicate deferred-output policy entries")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate deferred-output entries", result.stderr)

    def test_deferred_artifact_identity_is_pinned(self):
        artifact = dict(self._deferred_entry()["artifact"])
        artifact["artifact_digest"] = "sha256:" + "0" * 64
        entry = self._deferred_entry(artifact=artifact)
        self._set_base_deferred_policy([entry])
        self._add_task(self._desktop_task())
        self._commit("add deferred-output entry with wrong artifact digest")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("artifact field artifact_digest", result.stderr)

    def test_non_deferred_outputs_remain_strict(self):
        self._set_base_deferred_policy([self._deferred_entry()])
        outputs = [
            TASK_PATH,
            "apps/mother-desktop/package-lock.json",
            "apps/mother-desktop/src-tauri/Cargo.lock",
            "apps/core/ordinary.py",
        ]
        self._add_task(self._desktop_task(outputs=outputs, allowed=outputs))
        self._commit("leave ordinary task output missing")
        result = self._validate()
        self.assertEqual(result.returncode, 1)
        self.assertIn("apps/core/ordinary.py", result.stderr)

    def test_unrelated_pr_without_task_record_change_skips(self):
        self._write("apps/core/ordinary.py", "VALUE = 1\n")
        self._commit("add ordinary source file")
        result = self._validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No active task records changed", result.stdout)


if __name__ == "__main__":
    unittest.main()
