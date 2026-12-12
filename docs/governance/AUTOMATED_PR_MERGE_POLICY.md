# PR review and autonomous auto-merge policy

## Purpose

The repository owner has granted GLAFIRA Mother standing authority to research, implement, open independent pull requests, fix findings and merge ordinary changes within the approved Stage 1 scope. This authority does not require a separate command, review, comment or SHA-specific attestation for each PR or commit.

GitHub Auto-merge is enabled at repository level. GLAFIRA enables it on each eligible PR after inspecting the exact diff, confirming DCO and successful trusted policy audit / required CI. GitHub performs the configured squash merge when all branch protection requirements are met.

## Scope of standing delegation

The delegation covers ordinary Stage 1 implementation and maintenance, including Android, Windows Mother, Bridge, Core Lite, offline operation, approved contracts, security/device trust, local backup and recovery, CI, workflow definitions, policy evaluator code, AGENTS.md and governance documentation.

A path being security-sensitive, executable, under `.github/workflows/**`, or part of the policy machinery does not by itself create an owner-approval gate. Those changes must receive appropriate code-level review, tests, DCO and required CI, but no `/owner-approve <SHA>` comment or per-SHA owner attestation is required.

The delegation does not authorize work outside Stage 1, including Stage 2/RRS activation, public token economy, payment/settlement systems, production infrastructure, legal or financial commitments, new irreversible authority boundaries, or changes to accepted architecture decisions that require a new owner decision. GLAFIRA must obtain that decision before implementing or enabling Auto-merge for such work.

## Review and audit path

1. Every PR contains exactly one independent task and targets `main`.
2. PR Gate runs the component checks selected by the fail-closed CI classifier. DCO and all applicable required checks remain mandatory.
3. Review Event Relay remains unprivileged and does not execute candidate code.
4. Trusted PR Policy Audit runs from the current `main` revision, fetches PR data as Git objects, verifies the exact base/head/merge revisions and changed paths, and publishes its policy status. It never executes PR-head code with write credentials and never merges.
5. GLAFIRA inspects the current diff, confirms that the task remains within Stage 1, checks DCO, required CI, trusted audit, blocking review threads and current branch protection.
6. For an eligible PR, GLAFIRA enables GitHub Auto-merge using squash. The GitHub merge service completes the merge only after all required repository conditions pass.
7. If the head changes, the base becomes stale, a required check fails, a blocking finding appears, or the task crosses the Stage 1 boundary, GLAFIRA does not enable Auto-merge or disables it and resolves the blocker first.

## Repository enforcement

- Keep `required-ci`, DCO and trusted policy audit as required checks.
- Keep squash as the only permitted merge method.
- Keep the single-owner model: no second reviewer, CODEOWNERS approval or latest-push approval is required.
- Do not add a per-SHA owner-attestation mechanism to workflows, policy evaluators, tests or documentation.
- The trusted audit remains read-only apart from publishing its commit status.
- The GitHub integration must not bypass branch protection or required checks.
- Budgets are advisory; exceeding them is reported but does not require a size-exception comment.
- Forbidden paths remain non-mergeable. A new owner decision cannot override a forbidden-path rule without a separately reviewed policy change.

## Failure and recovery

- Any failed or missing required check blocks Auto-merge.
- A stale base/head/merge SHA blocks enabling Auto-merge until the PR is refreshed and revalidated.
- An unresolved blocking review thread blocks enabling Auto-merge.
- If GitHub rejects Auto-merge or returns an ambiguous result, GLAFIRA re-fetches the PR state before taking further action and never assumes success.
- Merge operations remain serialized where PR dependencies exist; dependent work waits until the predecessor is confirmed merged.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

Stage 1 work proceeds under standing owner delegation without per-PR or per-SHA approval rituals. GitHub Auto-merge is enabled for eligible PRs and remains subject to DCO, required CI, trusted policy audit, branch protection and the Stage 1 scope boundary. Separate owner decisions apply only when a task genuinely crosses that boundary.
