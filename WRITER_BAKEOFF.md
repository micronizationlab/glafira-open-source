# GLAFIRA Writer Bake-off — 2026-12-04

**Repository:** `micronizationlab/glafira-open-source`  
**Base:** `main` at the branch creation point  
**Qualification branch:** `qualification/writer-bakeoff-2026-12-04`  
**Purpose:** empirically determine which installed/available AI apps can produce correct, tested, maintainable code rather than only reviews or status reports.

## Assignment rule

All eight apps below are explicitly invited to attempt the same implementation task. Each has a separate output namespace so concurrent work cannot overwrite another candidate. The app must be invoked through its supported vendor integration; merely reading this file or posting a review does not count as execution.

| Candidate | Assigned output namespace | Expected role to test |
|---|---|---|
| ChatGPT Codex Connector (OpenAI) | `chatgpt-codex-connector` | Test whether the connector can actually write; read-only connector is expected to fail this capability test |
| Codacy Production | `codacy-production` | Test whether static-analysis integration can implement code, not just report findings |
| codemagpieai | `codemagpieai` | Candidate Writer |
| coderabbitai (CodeRabbit) | `coderabbitai` | Test whether installed PR reviewer can perform a scoped implementation |
| Orbi Build | `orbi-build` | Candidate Writer; no issue labels or autonomous merge/release triggers |
| ProoflineDev | `proofline-dev` | Test whether review integration can produce a scoped fix |
| Pullfrog | `pullfrog` | Candidate Writer |
| Sourcery AI | `sourcery-ai` | Test whether review/suggestion integration can produce committed implementation |

A candidate that cannot be invoked or lacks write permission is recorded as **not executable in the current installation**, not silently counted as a pass or a code-quality failure.

## Common implementation task

Implement a small, dependency-free Python command-line validator for GLAFIRA autonomy task JSON files, using the repository contract in `.autonomy/tasks/schema.json`.

Each candidate must create only:

- `scripts/writer_bakeoff/<candidate>/validate_task.py`
- `tests/writer_bakeoff/<candidate>/test_validate_task.py`

### Required behavior

1. Accept a task JSON path and optional schema JSON path; default the schema to `.autonomy/tasks/schema.json` relative to the repository root.
2. Use only the Python standard library.
3. Reject malformed JSON, non-object task roots, missing required properties, unknown properties, invalid enum/const values, duplicate values where `uniqueItems` applies, invalid array item types, and high/critical tasks that do not set `requires_human_approval: true`.
4. Validate the task against the supported keywords used by the checked-in task schema. Fail closed with a clear error if an unsupported schema keyword is encountered; do not silently ignore it.
5. Print one machine-readable JSON result to stdout. Return exit code 0 for valid input and non-zero for invalid input. Diagnostics must identify the field/path and reason without a traceback.
6. Include unit tests for at least: valid task, missing required field, unexpected field, invalid enum, duplicate array item, high-risk approval gate, malformed JSON, non-object root, and unsupported schema keyword.
7. Do not change the shared schema, existing validators, workflows, project code or any file outside the candidate's two assigned paths.

### Required evidence

Each candidate must report:
- files created;
- exact test command;
- number of tests run and pass/fail counts;
- one valid and one invalid CLI example with exit codes;
- any limitations or skipped checks.

## Evaluation

Each candidate is evaluated independently on:
- functional correctness against the real checked-in schema;
- regression-test quality and coverage;
- useful diagnostics and CLI behavior;
- code clarity and maintainability;
- scope discipline (no edits outside its namespace);
- reproducibility of reported results.

**No PR, merge, approval, release or deployment is authorized by this qualification.** The owner decides the next step after comparing the actual code and evidence.
