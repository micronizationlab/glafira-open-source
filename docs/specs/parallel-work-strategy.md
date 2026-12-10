# Stage 1 Parallel Work Strategy — GLAFIRA Orchestration

## Purpose

Keep development moving while a pull request is waiting for CI, without changing the code under test, creating hidden dependencies, or merging work out of order.

## Start the next task safely

1. Read `AGENTS.md`, `CONTRIBUTING.md`, the current PR description, and the current PR's changed-file list.
2. Define one independent task with a goal, acceptance criteria, allowed paths, forbidden paths, required tests, risk level, and owner-approval flag.
3. GLAFIRA creates the next branch from the latest `main`, not from the open PR branch, and records the exact branch name and allowed paths. Code-writing bots are enabled by the owner as of 2026-12-08. GLAFIRA may assign an existing isolated branch only when a matching task contract exists under `.autonomy/tasks/active/`.
4. GLAFIRA compares the next task's allowed paths against every file changed by the current PR. If any path overlaps, GLAFIRA chooses a different task or waits.
5. If the current PR changes contracts, generated clients, schema sources, or contract-linked documentation, GLAFIRA does not delegate edits to those paths or build dependent work on the candidate contract revision.
6. Keep each PR independent and limited to exactly one task. Do not combine unrelated changes to avoid a conflict.

## Branch and draft PR rules

- Use one branch per task, e.g. `feat/security-model-identity`; GLAFIRA creates the branch from current `main`. Code-writing bots are enabled for explicit task contracts only. GLAFIRA creates and assigns the branch; bots do not create branches or PRs.
- A coding bot edits code only in the branch and paths assigned by GLAFIRA. GLAFIRA retains all branch, PR, verification and merge operations. Bots cannot create branches, open/update PRs, run tests, review code, or merge.
- While the current PR is in CI, GLAFIRA may progress the next independent code-writing task only when its file set is disjoint and it has no contract dependency; delegation to a coding bot is available only through an active task contract and a GLAFIRA-assigned branch.
- GLAFIRA opens the next PR as Draft if design, implementation, or GLAFIRA's validation is incomplete.
- GLAFIRA lists `Allowed paths` and `Forbidden paths` in every PR description. Bots do not create or edit PR descriptions.
- Do not cherry-pick from, merge, or rebase onto the current PR branch merely to make the parallel task compile.
- If the current PR changes the base while the parallel task is in progress, update the parallel branch from the new `main` only after the current PR is merged; resolve conflicts in the parallel branch and rerun all required checks.

## Merge order

- GLAFIRA uses the repository's currently configured required checks for every PR. Only GLAFIRA decides and runs additional validation when task risk or packaging scope warrants it; it must never replace or bypass required checks. Bots do not test or evaluate results.

- The current PR must finish its required checks, review, and merge process first.
- Do not merge the parallel PR while the current PR is still open or its merge outcome is unresolved.
- After the current PR merges, GLAFIRA refreshes the parallel branch against the new `main`, confirms the diff contains only its one task, and reruns required checks for the updated head.
- If the parallel PR is dependent on the first PR, it is not independent: wait, then create/rebase it from the updated `main` and revalidate.
- Only GLAFIRA merges. Preserve all owner-approval gates for security, contracts, and production infrastructure. No Auto-merge for those categories.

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

The Security Model task must not edit `contracts/**`, generated clients, or the Offline Sync ADR/module files. GLAFIRA creates its branch from `main`, assigns only the code paths to a coding bot, and opens a Draft PR. The coding bot returns code changes only; GLAFIRA performs implementation coordination, all checks and PR lifecycle. In both cases GLAFIRA performs all checks and evaluates the results. The PR is not merged until the Offline Sync PR has completed review, required checks, and merge. After Offline Sync merges, GLAFIRA refreshes the Security branch from the new `main`, verifies its diff remains limited to the Security Model task, and reruns required checks. Security changes retain the explicit owner-approval gate; passing CI does not authorize merge.
