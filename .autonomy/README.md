# GLAFIRA Autonomy Control Plane

**Status:** owner-provided operational baseline; each enforcement mechanism remains proposed until implemented and verified.
**Authority:** owner decisions, accepted ADRs, repository protections and law take precedence. Core and the execution boundary remain authoritative; model output is never authorization.

## Canonical structure
- `tasks/schema.json` and `tasks/examples/`: validated task contracts and illustrative instances.
- `specs/`: invariants, acceptance criteria and verification/toolchain matrix.
- `policies/`: permissions, forbidden operations, approvals, data classification and disclaimer templates.
- `orchestration/`: task state machine and dependency graph.
- `eval/`: golden tasks, benchmarks and failure taxonomy.
- `observability/`: metric catalog, privacy-aware log schema, alerts, SEV definitions and dashboard panel specification.
- `runbooks/`: critical incident procedures.
- `budgets/`: model, sandbox and retry limits.
- `releases/`: feature flags, canary and rollback policy.
- Top-level `specs/`: module specs for Core, Bridge, Android, Desktop, Kadrovik, Commercial, Security and Observability.

## Active and pending assignments

- `tasks/active/` contains only tasks with a verified execution backend and a confirmed assignee/runner.
- Tasks awaiting a supported bot runner or assignment capability belong in `tasks/pending-backend/`; a task contract alone does not activate an agent.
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
