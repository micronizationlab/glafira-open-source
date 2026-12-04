# Automated PR review and merge policy

## Purpose

Routine pull requests must not require a repository-owner command for every change. The repository owner approves this policy once; the trusted workflow then applies it consistently.

## Merge path

1. The unprivileged `PR Gate` runs the required Python regression suites and static architecture, license, and design checks on the exact PR candidate.
2. The trusted policy workflow runs from the current `main` revision. It fetches PR data as Git objects and never executes PR-head code with write credentials.
3. The policy audit verifies the current base SHA, head SHA, synthetic merge SHA, changed paths, patch-size limits, forbidden paths, and any owner-reserved-path attestation.
4. Only after the trusted audit succeeds does the workflow request a squash merge for the exact audited head SHA.
5. GitHub branch protection remains authoritative. The merge API must still satisfy the required `required-ci` status, resolved review threads, current base, and all active repository rules. If any condition fails, merge fails closed.

The trusted audit job uses a narrowly scoped workflow token with `contents: write` (required by GitHub's pull-request merge endpoint), `pull-requests: write`, `issues: read`, and `statuses: write`. The permission is limited to that trusted job; the workflow and resolve job retain read-only contents access. It does not receive repository administration, secrets, or deployment permissions. A failed merge request must not overwrite a successful policy-audit status.

## Changes that do not require a per-PR owner command

Routine and elevated-risk changes, including Android, Core, contracts, documentation, CI checks, and ordinary infrastructure definitions, may merge after all required checks pass and review threads are resolved. Risk classification remains visible in the audit report, but the label `high` alone is not a manual approval gate.

## Owner-reserved changes

An exact-head owner attestation remains mandatory for paths declared in `.github/ai-policy.json` under `review.owner_required_paths`. This currently covers:
- repository merge policy and GitHub workflow definitions;
- trusted automation and policy evaluator code;
- security, permissions, wallet, and VPN authorization code;
- payment provider keys and sensitive economy, token, ledger, and entitlement definitions;
- authorization-related paths.

The attestation is the exact, unedited comment `/owner-approve <40-character-head-SHA>` from the repository owner. Do not edit an existing attestation to correct a SHA: post a new comment with the exact current head SHA. A new commit invalidates the attestation. Size budgets are advisory only: exceeding them adds a report warning but never requires an owner command or bypasses forbidden paths and required checks.

Forbidden paths remain non-mergeable; an owner attestation cannot override them.

## Failure and recovery

- Any failed or missing required check blocks the merge.
- A stale base, head, or merge SHA blocks the merge.
- An unresolved review thread blocks the merge.
- An unavailable GitHub API or failed merge request leaves the PR open; it is not reported as merged.
- Re-running the PR Gate or receiving a new review/owner-attestation event causes the trusted policy workflow to re-evaluate the latest PR state.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

The owner is responsible for changing the policy and its reserved-path list, not for issuing repetitive approval commands on routine PRs. Any change to this policy, the trusted workflow, or its evaluator remains owner-reserved and requires an exact-head owner attestation.
