import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_active_tasks import validate_active_tasks

SCHEMA = Path(__file__).resolve().parents[2] / ".autonomy" / "tasks" / "schema.json"


def valid_task(task_id="sample-task-001", risk="low", approval=False, schema_version="1.0.0"):
    return {
        "schema_version": schema_version,
        "task_id": task_id,
        "title": "Sample autonomy task",
        "module": "sample-module",
        "goal": "Validate an active task contract.",
        "inputs": ["AGENTS.md"],
        "outputs": ["Validated task contract"],
        "acceptance_criteria": ["The task contract passes schema validation."],
        "allowed_paths": ["scripts/**"],
        "forbidden_paths": [".env*"],
        "risk_level": risk,
        "requires_human_approval": approval,
    }




def valid_reuse_candidate(disposition="selected", fit="fit"):
    return {
        "name": "Existing repository component",
        "upstream": "internal:apps/core/existing.py",
        "version": "main@reviewed",
        "evidence": "Existing implementation and tests are present in the repository.",
        "fit": fit,
        "disposition": disposition,
        "license_provenance": "Project-owned source.",
        "maintenance_security": "Maintained and reviewed in the same repository.",
        "platform_compatibility": "Runs on the supported project platform.",
        "resource_impact": "No new runtime dependency.",
        "architecture_data_boundary_fit": "No external egress or authority change.",
        "integration_effort": "Small adapter integration.",
        "migration_exit": "Can be replaced behind the existing interface."
    }


def valid_reuse_assessment_v1_2(decision="adapt", candidates=None):
    if candidates is None:
        candidates = [valid_reuse_candidate()]
    return {
        "status": "evaluated",
        "repository_review": ["Reviewed the existing repository implementation."],
        "platform_api_review": ["No additional platform API is required."],
        "approved_dependency_review": ["No new dependency is required."],
        "external_candidates": candidates,
        "decision": decision,
        "selected_component": "Existing repository component" if decision != "custom" else "Custom implementation after rejecting candidates",
        "integration_boundary": "apps/core",
        "rationale": "The selected existing component fits the current architecture.",
        "reviewed_at": "2026-12-14T14:25:15Z",
        "reviewed_before_implementation": True
    }


def valid_reuse_assessment():
    return {
        "status": "evaluated",
        "repository_review": ["Reviewed existing task schema and validator."],
        "platform_api_review": ["JSON Schema Draft 2020-12 is the existing contract format."],
        "approved_dependency_review": ["Reused existing pinned jsonschema validator."],
        "external_candidates": [],
        "decision": "adapt",
        "selected_component": "JSON Schema Draft 2020-12 and existing jsonschema validator",
        "integration_boundary": ".autonomy/tasks/schema.json",
        "rationale": "The existing validator and JSON Schema standard already provide the needed structural enforcement; extend them rather than create a second task-planning system.",
        "reviewed_at": "2026-12-14"
    }


class ActiveTaskSchemaValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.active = self.root / ".autonomy" / "tasks" / "active"
        self.active.mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def write_task(self, filename, task, raw=None):
        path = self.active / filename
        path.write_text(raw if raw is not None else json.dumps(task), encoding="utf-8")
        return path

    def errors(self):
        return validate_active_tasks(self.root, SCHEMA)

    def test_valid_low_and_medium_tasks_pass(self):
        self.write_task("low.json", valid_task("low-task-001", "low", False))
        self.write_task("medium.json", valid_task("medium-task-001", "medium", False))
        self.assertEqual([], self.errors())

    def test_legacy_v1_0_task_remains_valid_without_reuse_assessment(self):
        self.write_task("legacy.json", valid_task())
        self.assertEqual([], self.errors())

    def test_v1_1_task_requires_reuse_assessment(self):
        task = valid_task(schema_version="1.1.0")
        self.write_task("missing-reuse.json", task)
        self.assertTrue(any("reuse_assessment" in error for error in self.errors()))

    def test_v1_1_task_with_complete_reuse_assessment_passes(self):
        task = valid_task(schema_version="1.1.0")
        task["reuse_assessment"] = valid_reuse_assessment()
        self.write_task("reuse-reviewed.json", task)
        self.assertEqual([], self.errors())

    def test_v1_2_requires_preimplementation_reuse_assessment_and_selected_candidate(self):
        task = valid_task(schema_version="1.2.0")
        task["reuse_assessment"] = valid_reuse_assessment_v1_2()
        self.write_task("reuse-reviewed-v1-2.json", task)
        self.assertEqual([], self.errors())

    def test_v1_2_requires_explicit_preimplementation_attestation(self):
        task = valid_task(schema_version="1.2.0")
        assessment = valid_reuse_assessment_v1_2()
        del assessment["reviewed_before_implementation"]
        task["reuse_assessment"] = assessment
        self.write_task("missing-preimplementation.json", task)
        self.assertTrue(any("reviewed_before_implementation" in error for error in self.errors()))

    def test_v1_2_adapt_rejects_empty_candidate_list(self):
        task = valid_task(schema_version="1.2.0")
        task["reuse_assessment"] = valid_reuse_assessment_v1_2(candidates=[])
        self.write_task("empty-candidates.json", task)
        self.assertTrue(any("external_candidates" in error for error in self.errors()))

    def test_v1_2_custom_decision_rejects_a_selected_candidate(self):
        task = valid_task(schema_version="1.2.0")
        task["reuse_assessment"] = valid_reuse_assessment_v1_2(
            decision="custom",
            candidates=[valid_reuse_candidate(disposition="selected", fit="fit")],
        )
        self.write_task("custom-selected-candidate.json", task)
        self.assertTrue(any("external_candidates" in error for error in self.errors()))

    def test_v1_2_rejects_reviewed_at_without_timezone(self):
        task = valid_task(schema_version="1.2.0")
        assessment = valid_reuse_assessment_v1_2()
        assessment["reviewed_at"] = "2026-12-14T14:25:15"
        task["reuse_assessment"] = assessment
        self.write_task("reviewed-at-without-timezone.json", task)
        self.assertTrue(any("ISO-8601 timestamp with timezone" in error for error in self.errors()))

    def test_v1_2_custom_decision_accepts_documented_rejected_candidates(self):
        task = valid_task(schema_version="1.2.0")
        task["reuse_assessment"] = valid_reuse_assessment_v1_2(
            decision="custom",
            candidates=[valid_reuse_candidate(disposition="rejected", fit="unfit")],
        )
        self.write_task("custom-rejected-candidate.json", task)
        self.assertEqual([], self.errors())

    def test_v1_1_reuse_assessment_rejects_empty_evidence_and_invalid_decision(self):
        task = valid_task(schema_version="1.1.0")
        assessment = valid_reuse_assessment()
        assessment["repository_review"] = []
        assessment["decision"] = "maybe"
        task["reuse_assessment"] = assessment
        self.write_task("bad-reuse.json", task)
        errors = self.errors()
        self.assertTrue(any("repository_review" in error for error in errors))
        self.assertTrue(any("decision" in error for error in errors))

    def test_high_and_critical_without_approval_requirement_fail(self):
        self.write_task("high.json", valid_task("high-task-001", "high", False))
        self.write_task("critical.json", valid_task("critical-task-001", "critical", False))
        errors = self.errors()
        self.assertEqual(2, len(errors))
        self.assertTrue(all("requires_human_approval" in error for error in errors))

    def test_high_and_critical_with_approval_requirement_pass_schema(self):
        self.write_task("high.json", valid_task("high-task-001", "high", True))
        self.write_task("critical.json", valid_task("critical-task-001", "critical", True))
        self.assertEqual([], self.errors())

    def test_additional_property_is_rejected(self):
        task = valid_task()
        task["unreviewed"] = True
        self.write_task("extra.json", task)
        self.assertTrue(any("unreviewed" in error for error in self.errors()))

    def test_duplicate_json_keys_are_rejected(self):
        raw = json.dumps(valid_task()).replace('"risk_level": "low"', '"risk_level": "low", "risk_level": "critical"')
        self.write_task("duplicate.json", {}, raw=raw)
        self.assertTrue(any("duplicate JSON object key" in error for error in self.errors()))

    def test_invalid_enum_is_rejected(self):
        task = valid_task()
        task["risk_level"] = "urgent"
        self.write_task("invalid-enum.json", task)
        self.assertTrue(any("risk_level" in error for error in self.errors()))

    def test_missing_acceptance_criteria_is_rejected(self):
        task = valid_task()
        del task["acceptance_criteria"]
        self.write_task("missing-criteria.json", task)
        self.assertTrue(any("acceptance_criteria" in error for error in self.errors()))

    def test_duplicate_task_ids_are_rejected(self):
        self.write_task("one.json", valid_task("same-task-001"))
        self.write_task("two.json", valid_task("same-task-001"))
        self.assertTrue(any("duplicate task_id" in error for error in self.errors()))

    def test_empty_active_directory_fails_closed(self):
        self.assertTrue(any("no active task JSON files" in error for error in self.errors()))


if __name__ == "__main__":
    unittest.main()
