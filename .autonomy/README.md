# GLAFIRA Autonomy Control Plane

**Status:** owner-provided operational baseline; each enforcement mechanism remains proposed until implemented and verified.
**Authority:** owner decisions, accepted ADRs, repository protections and law take precedence. Core and the execution boundary remain authoritative; model output is never authorization.

## Canonical structure
- `tasks/schema.json` and `tasks/examples/`: validated task contracts and illustrative instances.
- `tasks/active/`: current executable tasks only, with a verified execution backend, confirmed assignee/runner and a current governing task.
- `tasks/pending-backend/`: tasks awaiting a supported runner, owner-controlled machine/device or assignment capability; a contract alone does not activate an agent.
- `tasks/completed/`: immutable historical task contracts whose governing GitHub issue is closed after completion. This directory is non-executable and is never scanned as a task queue.
- `specs/`: invariants, acceptance criteria and verification/toolchain matrix.
- `policies/`: permissions, forbidden operations, approvals, data classification and disclaimer templates.
- `orchestration/`: task state machine and dependency graph.
- `eval/`: golden tasks, benchmarks and failure taxonomy.
- `observability/`: metric catalog, privacy-aware log schema, alerts, SEV definitions and dashboard panel specification.
- `runbooks/`: critical incident procedures.
- `budgets/`: model, sandbox and retry limits.
- `releases/`: feature flags, canary and rollback policy.
- Top-level `specs/`: module specs for Core, Bridge, Android, Desktop, Kadrovik, Commercial, Security and Observability.

## Task lifecycle

- A task enters `tasks/active/` only when its contract validates and its execution backend and assignee are confirmed.
- If the required runner, owner-controlled machine/device or assignment capability is unavailable, the task belongs in `tasks/pending-backend/`.
- After implementation is merged and required post-merge verification is complete, move the unchanged task JSON to `tasks/completed/` only when its governing issue is closed, or when no issue exists and the exact governing merged PR provides unambiguous provenance.
- A completed task is retained for audit/history only. Never reactivate or edit an archived contract; create a new issue and task contract for follow-up work.
- CI treats `.autonomy/tasks/active/**`, `.autonomy/tasks/pending-backend/**` and `.autonomy/tasks/completed/**` as governance-only; task-contract lifecycle changes do not trigger Android/Core Lite/Desktop application build matrices.
- Do not archive tasks with open issues, unresolved acceptance, unverified provenance or outstanding operational acceptance. In particular, CI evidence does not replace a required physical-device or owner-machine drill.
- Task JSON files are moved byte-for-byte; lifecycle is represented by directory location rather than mutating the historical contract.

## Active and pending assignments

- The Design / Stage 2 lane uses sequential roles: Coding worker writes on a GLAFIRA-created branch; Tester validates the exact SHA read-only; Fixer addresses only reproducible findings on a separate branch; Tester re-runs checks against the exact fixer SHA.
- Each role has a distinct task/branch or read-only workspace and exact path/tool boundaries. No simultaneous writes. One fixer cycle maximum.
- Bot handoffs include base SHA, candidate SHA, diff, changed paths, exact commands/results and reproducible findings.
- Bots never create PRs, comment on/review GLAFIRA PRs, merge or release. GLAFIRA performs independent final verification, CI interpretation, PR lifecycle and release.
- Current backend status: external code-writing/test/fix runners have not yet been demonstrated through this repository connection. Keep these roles disabled until each runner can be invoked and its exact handoff is evidenced.

## Normative rules
1. Every executable task validates against the task schema and cites specs, acceptance criteria, paths, checks, risk, data class, budget and approvals.
2. Deny rules override allows. Task paths narrow, never expand, role capabilities.
3. Invalid state transitions fail closed. `DONE` requires post-merge verification.
4. Checks report `passed`, `failed`, `skipped` or `not_applicable`; skipped is not success.
5. Deterministic evidence is authoritative; LLM judgments are advisory.
6. Logs contain bounded metadata and hashes only; no prompts, responses, raw files, secrets or arbitrary tool payloads by default.
7. Missing thresholds, retention periods, resource caps, legal decisions and runtime choices remain `TBD`.
8. The token-ledger task is illustrative, high-risk and not executable until its real implementation, schema, paths, tests and approval exist.

## Explicit non-claims
This merge does not implement a queue, orchestrator, sandbox runner, network firewall, vault, dashboard, alert delivery, feature-flag service, canary deployment or automatic rollback. Those need separate implementation tasks, threat models, ADRs and acceptance tests.

## Existing governance
- [Independent Pull Request Policy](../docs/governance/INDEPENDENT_PULL_REQUEST_POLICY.md)

## Existing architecture
- [Coding Worker / Tester System](../docs/architecture/CODING_WORKER_TESTER_SYSTEM.md)
- [Agent Permission Matrix](../docs/architecture/AGENT_PERMISSION_MATRIX.md)
- [Contracts v1](../contracts/v1/README.md)
- [CI Automation Plan](../docs/architecture/CI_AUTOMATION.md)
- [Privacy-Graded Telemetry](../docs/architecture/PRIVACY_TELEMETRY_SPEC.md)
- [Token Economy and Settlement](../docs/economy/TOKEN_ECONOMY.md)
- [Mandatory agent instructions](../AGENTS.md)
