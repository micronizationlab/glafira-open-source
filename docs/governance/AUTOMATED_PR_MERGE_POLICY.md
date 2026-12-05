# PR review and human merge policy

## Purpose

The trusted workflow audits pull requests and publishes a verifiable policy status. **It does not merge pull requests.** A human owner or authorized maintainer performs every merge after reviewing the exact diff, required checks, review threads and the approved merge order.

No PR is automatically merged, including documentation-only or otherwise low-risk changes. Risk classification is useful for audit/reporting; it is not merge authorization.

## Review and audit path

1. The unprivileged `PR Gate` runs the required Python regression suites and static architecture, license and design checks on the exact PR candidate.
2. Review Event Relay remains unprivileged and does not execute candidate code.
3. Trusted PR Policy Audit runs from the current `main` revision. It fetches PR data as Git objects and never executes PR-head code with write credentials.
4. The policy audit verifies the current base SHA, head SHA, synthetic merge SHA, changed paths, forbidden paths and any owner-reserved-path attestation. Configured file-count and patch-size budgets are advisory: exceeding them is reported but does not by itself fail the audit or require an owner size exception; all path, CI, review and branch-protection gates still apply.
5. The trusted audit publishes `trusted-pr-policy-audit` to the verified synthetic merge SHA and uploads its report. It **never calls the GitHub pull-request merge endpoint**.
6. A human owner/authorized maintainer manually merges through GitHub only after all required checks pass, review threads are resolved, required approvals exist and the merge order is authorized.

## Permissions

The trusted audit job uses read-only `contents`, `pull-requests` and `issues` permissions plus `statuses: write` to publish the audit result. It does not receive `contents: write`, `pull-requests: write`, repository administration, secrets or deployment permissions. The workflow cannot merge, write directly to `main`, disable branch protection or bypass required checks.

## Owner-reserved changes

An exact-head owner attestation remains mandatory for paths declared in `.github/ai-policy.json` under `review.owner_required_paths`. This currently covers:
- repository merge policy and GitHub workflow definitions;
- trusted automation and policy evaluator code;
- security, permissions, wallet and VPN authorization code;
- payment provider keys and sensitive economy, token, ledger and entitlement definitions;
- authorization-related paths.

For any PR that changes an owner-reserved path, the repository owner must post the exact, unedited comment `/owner-approve <40-character-head-SHA>`. This applies equally to owner-authored and contributor-authored PRs; the PR author must not self-approve in place of the repository owner. Do not edit an existing attestation to correct a SHA: the owner must post a new comment with the exact current head SHA. A new commit invalidates the attestation. This attestation satisfies the policy gate; it does **not** cause or authorize an automatic merge. The human owner still performs the merge manually.

Forbidden paths remain non-mergeable; an owner attestation cannot override them. Changes listed in `AGENTS.md` as mandatory human-approval gates require that human approval and a manual merge.

## Failure and recovery

- Any failed or missing required check blocks a merge.
- A stale base, head or merge SHA blocks a merge.
- An unresolved blocking review thread blocks a merge.
- An unavailable GitHub API or failed audit leaves the PR open; it is not reported as merged.
- Re-running the PR Gate or receiving a new review/owner-attestation event causes the trusted policy workflow to re-evaluate the latest PR state.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

The trusted workflow is an auditor, not a merge actor. The owner controls the merge sequence and performs the merge manually after the exact PR revision has passed all required gates. Low-risk classification never substitutes for explicit merge authorization.
