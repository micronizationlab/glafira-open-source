# Stage 1 Parallel Work Strategy

## Purpose

Keep development moving while a pull request is waiting for CI, without changing the code under test, creating hidden dependencies, or merging work out of order.

## Start the next task safely

1. Read `AGENTS.md`, `CONTRIBUTING.md`, the current PR description, and the current PR's changed-file list.
2. Define one independent task with a goal, acceptance criteria, allowed paths, forbidden paths, required tests, risk level, and owner-approval flag.
3. Start the next branch from the latest `main`, not from the open PR branch.
4. Compare the next task's allowed paths against every file changed by the current PR. If any path overlaps, choose a different task or wait.
5. If the current PR changes contracts, generated clients, schema sources, or contract-linked documentation, do not edit those paths or build dependent work on the candidate contract revision.
6. Keep each PR independent and limited to exactly one task. Do not combine unrelated changes to avoid a conflict.

## Branch and draft PR rules

- Use one branch per task, e.g. `feat/security-model-identity`.
- While the current PR is in CI, the next task may be implemented in its own branch only when its file set is disjoint.
- Open the next PR as Draft if design, implementation, or validation is incomplete.
- Clearly list `Allowed paths` and `Forbidden paths` in the PR description.
- Do not cherry-pick from, merge, or rebase onto the current PR branch merely to make the parallel task compile.
- If the current PR changes the base while the parallel task is in progress, update the parallel branch from the new `main` only after the current PR is merged; resolve conflicts in the parallel branch and rerun its Fast CI.

## Full CI

- Fast CI runs on every PR.
- Add `full-ci` only when full packaging, process/lifecycle tests, or broad regression evidence is needed before merge.
- Do not run Full CI on every push. A label event starts one Full CI run; remove and reapply the label to deliberately request another run after changes.
- A push to `main` starts Full CI after integration.

## Merge order

- The current PR must finish its required checks, review, and merge process first.
- Do not merge the parallel PR while the current PR is still open or its merge outcome is unresolved.
- After the current PR merges, refresh the parallel branch against the new `main`, confirm the diff contains only its one task, and rerun Fast CI.
- If the parallel PR is dependent on the first PR, it is not independent: wait, then create/rebase it from the updated `main` and revalidate.
- Preserve all owner-approval gates for security, contracts, and production infrastructure. No Auto-merge for those categories.

## Conflict handling

A conflict is a scheduling signal, not a reason to combine PRs. Stop edits to overlapping files, split the task further if possible, or wait until the current PR is integrated. Never resolve a conflict by overwriting an unmerged PR's changes.


## Worked example: Offline Sync and Security Model

Assume the current PR is `feat/offline-sync-protocol` and changes:
- `contracts/**`;
- `docs/architecture/adr/0012-offline-sync-protocol.md`;
- `apps/mother-core/src/glafira_core/sync/**`.

While its CI runs, the next independent task may use branch `feat/stage1-security-model` with:
- `docs/architecture/adr/0019-stage1-security-model.md` (a distinct ADR file);
- `apps/mother-core/src/glafira_core/identity.py`;
- `apps/mother-core/tests/test_identity_api.py`.

The Security Model task must not edit `contracts/**`, generated clients, or the Offline Sync ADR/module files. It starts from `main`, not the Offline Sync branch, and remains a Draft PR. It may run Fast CI, but it is not merged until the Offline Sync PR has completed review, required checks, and merge. After Offline Sync merges, refresh the Security branch from the new `main`, verify its diff remains limited to the Security Model task, and rerun Fast CI. Security changes retain the explicit owner-approval gate; passing CI does not authorize merge.
