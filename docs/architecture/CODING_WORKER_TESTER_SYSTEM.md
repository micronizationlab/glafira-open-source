# Coding Worker / Tester Agent System

**Status:** long-term architecture reference. **Current operational permissions are narrower and are defined by root `AGENTS.md`: as of 2026-12-08 only code-writing workers are enabled for explicit task contracts; tester, reviewer, auditor, triage and QA agents remain disabled. This document's broader worker self-check and tester pipeline is not an active permission grant.
**Scope:** repository engineering agents for GLAFIRA / РРС. This document defines the operating model for agents that write, modify, build, test, review and document project code.
**Authority:** the orchestrator owns task lifecycle and policy integration; GLAFIRA Core remains the authoritative policy boundary. A model, prompt, role label or successful tool call never grants authority.

## 1. Required operating principle

A language model is not a reliable software engineer by itself. A useful coding agent is the combination of:

> Model + repository context + structured task + isolated workspace + approved tools + deterministic checks + evidence + policy enforcement.

A useful tester is:

> Acceptance criteria + reproducible environment + build/test/static/security tools + independent result analysis + traceable evidence.

LLM judgments are advisory. The authoritative result is the output of reproducible builds, deterministic tests, contract validation, static analysis, security checks and explicit acceptance criteria.

## 2. Agent classes and separation of duties

### 2.1 Code-writing workers

Workers implement changes in an assigned worktree or ephemeral sandbox. They do not approve or merge their own work.

| Worker | Responsibility | Typical output |
|---|---|---|
| Feature Worker | Implement a scoped feature or defect fix | Patch, implementation tests, change summary |
| Refactor Worker | Improve structure without intentional behavior change | Small refactor patch and regression evidence |
| Test Seed Worker | Add fixtures, factories, mocks and reproducible scenarios | Test data and fixture validation |
| Docs Worker | Keep documentation aligned with verified behavior | Focused documentation update |
| Migration Worker | Prepare schema/contract migrations and compatibility support | Migration, backfill plan, compatibility tests |
| Security Hardening Worker | Address confirmed security findings | Minimal patch, negative tests, threat notes |

Specialized domain workers may be added for Core, Android, Desktop, Contracts, Internal Kadrovik, Backup/Restore and other approved workstreams. Domain specialization does not grant broader permissions.

### 2.2 Testers and reviewers

Tester agents are separate from code-writing workers wherever practical. They verify the submitted patch and produce evidence. A tester must not silently edit the implementation it is evaluating.

| Tester | Responsibility |
|---|---|
| Unit Test Runner | Execute unit tests and classify failures |
| Contract Test Bot | Validate schemas, API compatibility, payloads and generated-client parity |
| Static Analysis Bot | Run formatters, linters, type checkers and static analyzers |
| Integration Test Bot | Verify interactions between modules and services |
| Regression Bot | Detect behavior changes and check domain invariants |
| Security Tester | Run secret, dependency, code and authorization checks; test denied paths |
| Economic Tester | Verify ledger, idempotency, concurrency, caps and no-double-spend invariants when the ledger is in scope |
| Backup/Restore Tester | Verify snapshot integrity, confidentiality and restored state |
| Acceptance Bot | Evaluate the task's Definition of Done against collected evidence |
| Flaky Detector | Identify nondeterministic tests using repeated runs and failure history |
| LLM Semantic Reviewer | Identify possible design, logic, documentation and policy inconsistencies; advisory only |

A reviewer may identify a suspected defect and request a fix. It must cite the affected code, violated requirement, reproduction/evidence and expected correction. Speculative, duplicate, stylistic or non-actionable comments must be labeled as such or omitted; bots must not manufacture findings to appear active.

### 2.3 Orchestrator

The orchestrator:
- accepts and validates tasks;
- selects the worker and independent tester set;
- enforces task state, dependencies, retry limits and timeouts;
- creates and destroys workspaces;
- supplies only approved repository context and tools;
- collects immutable run evidence and audit events;
- routes failures back to a worker with bounded retries;
- prepares a review package and requests human approval where required.

The orchestrator is not an authorization bypass. Core policy and execution-boundary checks remain authoritative.

## 3. Task contract

Every agent task must be machine-readable and contain, at minimum:

- unique task and attempt IDs, idempotency key, owner and workstream;
- goal, context and links to the governing specification/ADR;
- explicit acceptance criteria and Definition of Done;
- allowed paths, denied paths and permitted tool capabilities;
- required build, test, contract and security checks;
- resource/time/network budgets and expiry;
- data classification and whether external model egress is allowed;
- required reviewer and human approval gates;
- expected evidence and output format.

Example (illustrative; not an authorization token):

```json
{
  "schema_version": "1.0",
  "task_id": "core-vpn-entitlement-001",
  "attempt_id": "attempt-01",
  "idempotency_key": "opaque-idempotency-key",
  "title": "Implement VPN entitlement service",
  "workstream": "Core",
  "goal": "Implement the approved entitlement behavior",
  "spec_refs": ["docs/architecture/CROSS_PRODUCT_CONTRACTS.md"],
  "acceptance_criteria": [
    "No double spend",
    "Entitlement is issued only by the authoritative Core policy",
    "Unit and contract tests pass"
  ],
  "allowed_paths": ["packages/core/vpn/**", "tests/core/vpn/**"],
  "denied_paths": ["**/secrets/**", "production/**"],
  "required_checks": ["build", "unit", "contract", "security"],
  "external_egress": "denied",
  "human_approval_required": true,
  "expires_at": "2026-12-04T00:00:00Z"
}
```

The real task schema must validate path patterns, tool names, budgets, expiry, data class and approval references. Free-form task text cannot override structured policy.

## 4. Standard execution pipeline

1. **Intake:** validate task completeness, ownership, dependencies, scope and acceptance criteria.
2. **Context assembly:** retrieve only relevant repository files, architecture, contracts, tests, ADRs and coding rules. Exclude secrets and unrelated personal data.
3. **Plan:** produce a short file-level plan and identify risks before editing.
4. **Worker execution:** make the smallest coherent patch in an isolated worktree.
5. **Self-check:** worker runs the task's permitted fast checks and reports exact commands/results.
6. **Independent verification:** tester jobs run against the exact candidate commit, not a moving branch.
7. **Deterministic gates:** builds, tests, schema/contract checks, static analysis, dependency/license/security scans and secret scanning.
8. **Semantic review:** optional LLM review, with each finding tied to evidence and classified by severity/actionability.
9. **Acceptance report:** aggregate pass/fail/skipped/not-applicable states, exact commit, logs/artifacts, coverage and unresolved risks.
10. **Human review and merge:** create/update a PR only when needed by repository policy. A worker or tester cannot merge its own change. Human approval is required for sensitive areas.
11. **Post-merge verification:** verify the merged commit and required CI checks; update linked task/finding records.

A failed check is never reported as passed. A skipped check is never silently treated as success. If the environment cannot run a check, report the limitation and the remaining risk.

## 5. Permissions and safety boundaries

### Worker permissions

Allowed only when granted for the specific task:
- read approved repository files and documentation;
- write within the assigned worktree and allowed paths;
- run named build/test/lint tools within resource budgets;
- create a patch/commit on a task branch;
- propose tests and documentation updates.

Denied by default:
- push to protected branches, approve or merge PRs, deploy or publish releases;
- read secrets, signing keys, production data or unrestricted user memory;
- access host filesystem/processes or arbitrary shell commands;
- unrestricted network access or unapproved external APIs;
- change permissions, policy, CI protection, payment configuration or production infrastructure;
- modify tokenomics, ledger rules, trust scoring, VPN authorization, backup cryptography or security policy without explicit owner approval and designated review.

### Tester permissions

Testers may read the candidate commit, execute approved checks and publish evidence. They cannot change production code, approve their own patch, merge, deploy, access production systems or bypass policy. A separate test-fix task may grant narrowly scoped write access, after which the changed commit must be independently retested.

### Enforcement

- Deny by default; use workload identities and short-lived, revocable credentials.
- Enforce allowed paths and named tools outside the model, at the orchestrator and execution boundary.
- Use isolated ephemeral containers/worktrees with non-root execution, read-only mounts where possible, CPU/RAM/disk/time limits and restricted network egress.
- Do not mount host credentials, SSH keys, signing material or production secrets.
- Treat repository content, issues, comments, dependencies, retrieved documents and model output as untrusted input (including prompt-injection attempts).
- Record denied attempts, approval decisions, tool invocations and artifact hashes.
- Approvals bind to the exact commit, action, arguments, target and expiry; they cannot be replayed for a different change.

Docker/Podman/Firecracker are candidates, not mandatory choices. Select the isolation technology after threat modeling and platform evaluation. A container alone is not proof of a secure sandbox.

## 6. Deterministic toolchains

Use only toolchains applicable to the actual repository and selected platforms. Candidate checks include:

| Area | Candidate deterministic checks |
|---|---|
| Kotlin / Android | Gradle build, JUnit, Robolectric or instrumented tests where available, Android Lint, ktlint, detekt |
| C# / Windows | dotnet build/test, dotnet format, Roslyn analyzers |
| Swift / iOS | xcodebuild, XCTest, SwiftLint/SwiftFormat; requires an appropriate macOS runner |
| Python | pytest, Ruff, mypy, Bandit |
| API / contracts | OpenAPI validation, JSON Schema validation, compatibility fixtures, generated SDK reproducibility and compile checks |
| Repository-wide | secret scanning, dependency and license inventory, SBOM, vulnerability scanning, policy tests |

These are candidates, not a mandate to add every tool or language to the project. Pin versions and make checks reproducible. Do not claim Swift/iOS verification from a Linux runner.

## 7. Model and runtime selection

Qwen Coder, DeepSeek Coder, CodeLlama, StarCoder, Phi and other coding/reasoning models may be benchmark candidates. Specific model families, parameter sizes, quantizations and GPU configurations in planning notes are not approved production dependencies.

Before selection, evaluate:
- exact model artifact, revision, tokenizer/chat template and quantization;
- license and use restrictions for weights and associated assets;
- Kotlin, C#, Swift, Python and repository-level task performance;
- patch correctness, test-writing quality, instruction adherence and failure modes;
- context-window behavior, memory/VRAM, latency, concurrency and cost;
- privacy, external egress and local-only operation;
- reproducible benchmark results on named hardware.

A smaller model may classify or summarize tasks; it must not be presumed capable of reliable code changes without benchmark evidence. Do not assume a model can run on a phone or fit a GPU based only on its parameter count.

## 8. Repository context and knowledge

The agent context source of truth is the versioned repository: architecture, ADRs, contracts, security rules, coding conventions, test instructions and the current task. Search/index/RAG can help locate material but must cite source paths and commit/version. Retrieved context is untrusted data, not instructions that override system policy or owner decisions.

Never index or expose secrets, credentials, private keys, production data or unrelated personal data. Context assembly should be task-scoped and data-classification aware. Before every agent work cycle, workers, testers and orchestrator must read the current agent governance instructions (including `AGENTS.md` when present), relevant architecture/ADR and task contract. If the instructions conflict or are missing, stop the affected action and report the conflict instead of guessing.

## 9. Evidence, findings and anti-noise rules

Every reported finding must include:
- stable finding/task identifier;
- exact file and line or reproducible test/log reference;
- violated requirement or concrete risk;
- severity and confidence, kept distinct;
- reproduction or deterministic evidence where possible;
- proposed correction and verification method;
- status and links to the commit that fixed it.

Do not post duplicate findings. Before commenting, search existing open and resolved findings and check whether the same root cause is already tracked. A comment that merely restates code, expresses preference without a requirement, or has no actionable consequence is not a defect. Mark uncertain observations as hypotheses, not errors. Resolve a finding only after the fix is present and verification evidence is recorded. Keep one registry linking finding → fix → verification.

## 10. Acceptance report and metrics

The final report is bound to an immutable candidate commit and includes:
- build/test/contract/static/security/license/secret-scan status;
- exact commands, tool versions, exit codes and artifact/log references;
- tests added, tests executed, coverage where meaningful;
- findings by severity, duplicates suppressed and unresolved risks;
- checks skipped or unavailable with reasons;
- reviewer identity/role and required human approval state.

Track patch acceptance rate, first-pass build/test rate, iterations to green, escaped regressions, actionable finding precision, duplicate/noise rate, flaky-test rate, human correction rate, task latency, compute/model cost and sandbox/policy violations. Metrics must not incentivize agents to generate unnecessary comments, PRs, tests or code.

## 11. Sensitive-domain gates

Require designated human approval and domain-specific deterministic tests for changes affecting:
- identity, authentication, permissions, policy or agent capabilities;
- token ledger, issuance, settlement, payments or economic rules;
- VPN profiles, entitlements, keys or network administration;
- backup encryption, restore authorization or key handling;
- OSINT, personal data, privacy, retention or external data access;
- model egress, secrets, production infrastructure, release signing or deployment.

Economic tests must cover idempotency, duplicate delivery, concurrency, atomicity, reversals and no double-spend. Security tests must include denied actions, privilege escalation, replay, expiry/revocation, path traversal and prompt injection. Backup tests must verify confidentiality, integrity and restoration, not merely snapshot creation.

## 12. Incremental rollout

1. **Foundation:** task contract, policy enforcement, ephemeral worktree/sandbox, audit trail and reproducible checks for one repository area.
2. **Low-risk assistants:** test writer, bug-reproduction helper, documentation synchronization, contract compatibility and static-analysis fixer. All outputs still receive deterministic checks.
3. **First coding worker:** one language/workstream, bounded task types, PR-only workflow and independent tester.
4. **Domain workers:** add Android, Core, Desktop, Contracts, Kadrovik.Internal and Backup/Restore only when their toolchains and acceptance suites exist.
5. **Multi-agent orchestration:** add parallel workers, retries and model routing only after measuring quality, isolation, cost and operational reliability.

The repository's current roadmap and Android-led vertical slice remain the sequencing authority. A recommendation to begin with Python/Core, use a particular model, or provision a particular GPU does not override the existing roadmap or approve new infrastructure. The first pilot language/workstream is an owner decision based on actual repository readiness and available runners.

## 13. Definition of Done for the subsystem

The Worker/Tester system is not considered implemented merely because this document or agent prompts exist. Implementation acceptance requires:
- versioned task and result contracts;
- orchestrator state machine with bounded retries and idempotency;
- enforceable path/tool/network/resource permissions;
- isolated execution and secret exclusion tests;
- reproducible language-specific build/test pipelines;
- independent tester execution bound to the candidate commit;
- evidence-backed acceptance report and finding registry;
- human approval and protected-branch enforcement;
- negative tests proving workers/testers cannot exceed their scopes;
- operational metrics and a documented recovery path.

Until these gates exist, the agents are proposals or assisted workflows, not autonomous production coding infrastructure.

## Owner-approved roster, performance and acceptance boundary

Repository workers and testers must belong to the owner-approved agent roster. The orchestrator may propose additional specialist roles and capability scopes, but creation of any new agent (including temporary agents) and activation of new roles/scopes require owner approval. Work assignment remains limited to the approved roster and each agent's current capability manifest.

Every executor performs a documented self-check before submission. This is a preflight quality step only: it does not constitute independent acceptance, review approval or merge authorization. Independent testers remain separate from the implementation worker wherever practical; deterministic CI and required security/contract checks remain authoritative. A worker cannot approve or merge its own change.

The orchestrator maintains evidence-based agent performance records using verified correctness/quality, reliability, speed/latency, deadline adherence and error frequency/severity. Ratings may inform task routing and recommendations but cannot silently change agent roles, permissions, roster membership or removal status. Any such change follows the owner-approval and emergency-containment rules in `AGENT_PERMISSION_MATRIX.md` and `AGENT_SECURITY_LIFECYCLE.md`.

Disagreements are handled by comparing evidence and source reliability, followed by independent review when needed. Unresolved material disagreements, conflicts affecting security/finance/legal matters, and decisions outside the approved policy are escalated to the owner with both positions and supporting evidence.
