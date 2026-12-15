from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = ROOT / "scripts" / "validate_reuse_first.py"
TASK_PATH = ".autonomy/tasks/active/test-task.json"
POLICY_PATH = "docs/dependencies/reuse-first-policy.json"


class ReuseFirstPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self._git("init", "-q")
        self._git("config", "user.name", "Reuse Gate Test")
        self._git("config", "user.email", "reuse-gate@example.invalid")
        self._write(
            POLICY_PATH,
            {
                "policy_version": "test",
                "enforce_after": "2000-01-01T00:00:00Z",
                "required_task_schema_version": "1.2.0",
                "task_file_glob": ".autonomy/tasks/active/*.json",
                "preflight_globs": [
                    ".autonomy/tasks/active/*.json",
                    "AGENTS.md",
                    "docs/dependencies/reuse-first-policy.json",
                    "docs/dependencies/GLUE_PACK_MVP.md",
                ],
                "task_required": {
                    "application_code_roots": ["apps/", "src/", "lib/", "packages/"],
                    "application_code_extensions": [".py", ".kt", ".java", ".ts", ".tsx", ".rs"],
                    "contract_roots": ["contracts/", "schemas/", "api/"],
                    "dependency_globs": ["**/package.json", "**/Cargo.toml", "**/Cargo.lock", "**/requirements*.txt", "**/requirements*.lock", "**/gradle.lockfile"],
                    "runtime_config_globs": ["config/**", "configs/**", "deploy/**", "infra/**", "**/AndroidManifest.xml"],
                    "excluded_from_application_source": ["docs/", "scripts/", "tests/", ".github/workflows/"],
                    "documentation_extensions": [".md", ".rst"]
                },
                "preflight_required": {
                    "application_code_roots": ["apps/", "src/", "lib/", "packages/"],
                    "application_code_extensions": [".py", ".kt", ".java", ".ts", ".tsx", ".rs"],
                    "contract_roots": ["contracts/", "schemas/", "api/"],
                    "dependency_globs": ["**/package.json", "**/Cargo.toml", "**/Cargo.lock", "**/requirements*.txt", "**/gradle.lockfile"],
                    "excluded_from_application_source": ["docs/", "scripts/", "tests/", ".github/workflows/"],
                    "documentation_extensions": [".md", ".rst"]
                },
            },
        )
        self._git("add", ".")
        self._git("commit", "-m", "base policy")
        self.base = self._git("rev-parse", "HEAD")
        self.pr_created_at = "2026-12-14T14:30:00Z"

    def tearDown(self):
        self.temp.cleanup()

    def _git(self, *args: str, env=None) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        if result.returncode:
            self.fail(f"git {' '.join(args)} failed: {result.stderr}")
        return result.stdout.strip()

    def _write(self, relative: str, value) -> None:
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, (dict, list)):
            path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        else:
            path.write_text(str(value), encoding="utf-8")

    def _task(self, *, decision="adapt", candidates=None, allowed=None):
        if candidates is None:
            candidates = [
                {
                    "name": "Existing repository component",
                    "upstream": "internal:apps/core/existing.py",
                    "version": "main@base",
                    "evidence": "Existing implementation and tests are present in the repository.",
                    "fit": "fit",
                    "disposition": "selected",
                    "license_provenance": "Project-owned source.",
                    "maintenance_security": "Maintained in the same repository.",
                    "platform_compatibility": "Runs on the existing supported platform.",
                    "resource_impact": "No new runtime dependency.",
                    "architecture_data_boundary_fit": "No external egress or authority change.",
                    "integration_effort": "Small adapter change.",
                    "migration_exit": "Can be replaced behind the existing interface.",
                }
            ]
        return {
            "schema_version": "1.2.0",
            "task_id": "test-task",
            "title": "Test task",
            "module": "test",
            "goal": "Test preflight validation.",
            "inputs": ["Issue #test"],
            "outputs": ["Test output"],
            "acceptance_criteria": ["Preflight precedes implementation."],
            "allowed_paths": allowed or [TASK_PATH, "apps/**"],
            "forbidden_paths": ["secrets/**"],
            "risk_level": "low",
            "requires_human_approval": False,
            "owner": "@test",
            "priority": "P2",
            "dependencies": [],
            "spec_refs": ["Issue #test"],
            "required_checks": ["reuse-first"],
            "data_classification": "public",
            "external_egress": "denied",
            "idempotency_key": "test-task-v1",
            "reuse_assessment": {
                "status": "evaluated",
                "reviewed_before_implementation": True,
                "repository_review": ["Inspected the existing repository implementation."],
                "platform_api_review": ["No additional platform API is required."],
                "approved_dependency_review": ["No new dependency is required."],
                "external_candidates": candidates,
                "decision": decision,
                "selected_component": "Existing repository component" if decision != "custom" else "Custom implementation after candidate rejection",
                "integration_boundary": "apps/core",
                "rationale": "Reuse the existing component rather than duplicate it.",
                "reviewed_at": "2000-01-01T00:00:00Z",
            },
        }

    def _preflight(self, task=None, glue_entry=None):
        self._write(TASK_PATH, task or self._task())
        paths = [TASK_PATH]
        if glue_entry is not None:
            self._write("docs/dependencies/GLUE_PACK_MVP.md", glue_entry)
            paths.append("docs/dependencies/GLUE_PACK_MVP.md")
        self._git("add", *paths)
        self._git("commit", "-m", "chore(task): record reuse-first preflight")

    def _implementation(self, committer_date=None):
        self._write("apps/core/implementation.py", "VALUE = 'implemented'\n")
        self._git("add", "apps/core/implementation.py")
        env = None
        if committer_date is not None:
            env = os.environ.copy()
            env["GIT_COMMITTER_DATE"] = committer_date
        self._git("commit", "-m", "feat(core): implement task", env=env)

    def _run_validator(self):
        return subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                "--root",
                str(self.repo),
                "--base",
                self.base,
                "--head",
                "HEAD",
                "--pr-created-at",
                self.pr_created_at,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_preflight_commit_precedes_implementation(self):
        self._preflight()
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("Reuse-first preflight passed", result.stdout)

    def test_task_added_after_implementation_is_rejected(self):
        self._implementation()
        self._preflight()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("preflight-only commit before implementation", result.stderr)

    def test_reuse_assessment_cannot_be_changed_after_implementation(self):
        self._preflight()
        self._implementation()
        task = json.loads((self.repo / TASK_PATH).read_text(encoding="utf-8"))
        task["reuse_assessment"]["rationale"] = "Changed after implementation started."
        self._write(TASK_PATH, task)
        self._git("add", TASK_PATH)
        self._git("commit", "-m", "docs(task): edit assessment after implementation")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("reuse_assessment changed", result.stderr)

    def test_adapt_decision_without_selected_candidate_is_rejected(self):
        self._preflight(self._task(decision="adapt", candidates=[]))
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("require a selected suitable candidate", result.stderr)

    def test_new_external_candidate_requires_preflight_component_register_entry(self):
        task = self._task()
        candidate = task["reuse_assessment"]["external_candidates"][0]
        candidate["name"] = "Vendor encryption SDK"
        candidate["upstream"] = "https://github.com/vendor/encryption-sdk"
        task["reuse_assessment"]["selected_component"] = "Vendor encryption SDK"
        self._preflight(task)
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("must be entered in GLUE_PACK_MVP.md during preflight", result.stderr)

    def test_new_external_candidate_passes_when_registered_in_preflight(self):
        task = self._task(allowed=[TASK_PATH, "apps/**", "docs/dependencies/GLUE_PACK_MVP.md"])
        candidate = task["reuse_assessment"]["external_candidates"][0]
        candidate["name"] = "Vendor encryption SDK"
        candidate["upstream"] = "https://github.com/vendor/encryption-sdk"
        task["reuse_assessment"]["selected_component"] = "Vendor encryption SDK"
        self._preflight(task, glue_entry="Vendor encryption SDK | https://github.com/vendor/encryption-sdk\n")
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_custom_decision_requires_rejected_candidates(self):
        rejected = self._task()["reuse_assessment"]["external_candidates"][0]
        rejected["disposition"] = "rejected"
        rejected["fit"] = "unfit"
        self._preflight(self._task(decision="custom", candidates=[rejected]))
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_multiple_active_task_records_are_rejected(self):
        self._write(TASK_PATH, self._task())
        second = ".autonomy/tasks/active/another-task.json"
        another = self._task()
        another["task_id"] = "another-task"
        self._write(second, another)
        self._git("add", ".autonomy/tasks/active")
        self._git("commit", "-m", "chore(task): add multiple preflight records")
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly one active task JSON", result.stderr)

    def test_implementation_path_must_be_covered_by_allowed_paths(self):
        self._preflight(self._task(allowed=[TASK_PATH]))
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside allowed_paths", result.stderr)

    def test_newer_task_schema_version_satisfies_minimum_policy(self):
        task = self._task()
        task["schema_version"] = "1.3.0"
        self._preflight(task)
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_older_task_schema_version_does_not_satisfy_minimum_policy(self):
        task = self._task()
        task["schema_version"] = "1.1.0"
        self._preflight(task)
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("or newer", result.stderr)

    def test_forged_pre_cutoff_committer_date_does_not_grandfather_new_pr(self):
        self._implementation(committer_date="2000-01-01T00:00:00Z")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly one active task JSON", result.stderr)

    def _workflow_implementation(self, extra_paths=()):
        workflow_path = ".github/workflows/reuse-first-regression.yml"
        self._write(workflow_path, "name: regression\n")
        paths = [workflow_path]
        for path in extra_paths:
            self._write(path, "mixed change\n")
            paths.append(path)
        self._git("add", *paths)
        self._git("commit", "-m", "ci(test): exercise workflow-only classification")

    def test_pure_workflow_only_pr_does_not_require_task_or_preflight(self):
        self._workflow_implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("No task-required paths changed", result.stdout)

    def test_legacy_base_policy_remains_enforced_during_migration(self):
        policy = json.loads((self.repo / POLICY_PATH).read_text(encoding="utf-8"))
        policy.pop("task_required")
        policy.pop("preflight_required")
        policy["implementation_globs"] = ["scripts/**", ".github/workflows/**"]
        self._write(POLICY_PATH, policy)
        self._git("add", POLICY_PATH)
        self._git("commit", "-m", "test(policy): prepare legacy v1 base")
        self.base = self._git("rev-parse", "HEAD")
        self._write("scripts/validate_reuse_first.py", "VALUE = True\\n")
        self._git("add", "scripts/validate_reuse_first.py")
        self._git("commit", "-m", "ci(test): change script under legacy policy")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_workflow_plus_documentation_does_not_require_task_or_preflight(self):
        self._workflow_implementation(["docs/workflow-note.md"])
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("No task-required paths changed", result.stdout)

    def test_ci_validator_scripts_and_tests_do_not_require_task_or_preflight(self):
        self._workflow_implementation([
            "scripts/validate_reuse_first.py",
            "scripts/tests/test_validate_reuse_first.py",
            "tests/test_contract.py",
        ])
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("No task-required paths changed", result.stdout)

    def test_workflow_plus_application_source_still_requires_task(self):
        self._workflow_implementation(["apps/core/workflow-adjacent.py"])
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_src_lib_and_package_application_code_require_task(self):
        paths = ["src/core.py", "lib/storage.rs", "packages/client/index.ts"]
        for path in paths:
            self._write(path, "VALUE = 1\\n")
        self._git("add", *paths)
        self._git("commit", "-m", "feat(core): change shared application source")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_app_documentation_and_test_paths_do_not_require_task(self):
        paths = [
            "apps/android/README.md",
            "apps/android/app/src/test/java/ExampleTest.kt",
            "apps/mother-core/tests/test_example.py",
        ]
        for path in paths:
            self._write(path, "documentation or test fixture\\n")
        self._git("add", *paths)
        self._git("commit", "-m", "test(ci): change app documentation and tests")
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("No task-required paths changed", result.stdout)

    def test_contract_changes_require_task_and_preflight(self):
        self._write("contracts/v1/event.schema.json", "{}\n")
        self._git("add", "contracts/v1/event.schema.json")
        self._git("commit", "-m", "feat(contracts): add event contract")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_dependency_lockfiles_require_task_and_preflight(self):
        self._write("apps/core/requirements.lock", "example==1.0.0\n")
        self._git("add", "apps/core/requirements.lock")
        self._git("commit", "-m", "build(deps): update lockfile")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_runtime_configuration_requires_task_but_not_preflight(self):
        task = self._task(allowed=[TASK_PATH, "config/**"])
        self._write(TASK_PATH, task)
        self._write("config/server.yaml", "mode: server\n")
        self._git("add", TASK_PATH, "config/server.yaml")
        self._git("commit", "-m", "chore(config): update server runtime configuration")
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("runtime-configuration-only", result.stdout)
        self.assertIn("Separate reuse-first preflight commit is not required", result.stdout)

    def test_dependency_manifest_under_scripts_still_requires_task(self):
        self._write("scripts/tool/package.json", '{"dependencies": {}}\n')
        self._git("add", "scripts/tool/package.json")
        self._git("commit", "-m", "build(deps): add script tool manifest")
        result = self._run_validator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("risk-bearing PR must change exactly one active task JSON", result.stderr)

    def test_legacy_pr_before_enforcement_is_grandfathered(self):
        policy = json.loads((self.repo / POLICY_PATH).read_text(encoding="utf-8"))
        policy["enforce_after"] = "2999-01-01T00:00:00Z"
        self._write(POLICY_PATH, policy)
        self._git("add", POLICY_PATH)
        self._git("commit", "-m", "test(policy): set future rollout time")
        self.base = self._git("rev-parse", "HEAD")
        self._implementation()
        result = self._run_validator()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("grandfathered", result.stdout)


if __name__ == "__main__":
    unittest.main()
