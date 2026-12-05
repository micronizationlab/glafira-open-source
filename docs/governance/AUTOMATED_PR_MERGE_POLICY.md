# PR review and autonomous merge policy

## Purpose

The trusted workflow audits pull requests and publishes a verifiable policy status. **It does not merge pull requests.** GLAFIRA Mother has standing delegation from the repository owner to execute ordinary, policy-compliant pull request merges through the connected GitHub integration without requesting a separate command for each PR.

This is a delegated manual merge operation, not GitHub Auto-merge. GitHub Auto-merge remains disabled. The delegation applies only to ordinary changes that satisfy every required repository gate. It does not apply to the mandatory human-approval categories listed in the root `AGENTS.md` (including financial, legal, security, production-infrastructure and other explicitly reserved changes); those require direct owner approval for the specific change and merge. The owner may revoke or narrow this delegation at any time by a direct instruction.

GLAFIRA must never infer merge authority from passing checks alone: authority comes from this standing owner delegation, while passing checks establish technical and policy readiness. A prior merge decision does not waive checks for another PR or a later revision.

## Review and audit path

1. The unprivileged `PR Gate` runs the required Python regression suites and static architecture, license and design checks on the exact PR candidate.
2. Review Event Relay remains unprivileged and does not execute candidate code.
3. Trusted PR Policy Audit runs from the current `main` revision. It fetches PR data as Git objects and never executes PR-head code with write credentials.
4. The policy audit verifies the current base SHA, head SHA, synthetic merge SHA, changed paths, forbidden paths and any owner-reserved-path attestation. Configured file-count and patch-size budgets are advisory: exceeding them is reported but does not by itself fail the audit or require an owner size exception; all path, CI, review and branch-protection gates still apply.
5. The trusted audit publishes `trusted-pr-policy-audit` to the verified synthetic merge SHA and uploads its report. It **never calls the GitHub pull-request merge endpoint**.
6. Before any merge, GLAFIRA verifies that the authenticated GitHub integration account is exactly the configured repository owner (`micronizationlab`). A ChatGPT-session identity alone is insufficient. If the GitHub actor cannot be verified, GLAFIRA must not merge.
7. GLAFIRA re-fetches the PR, base ref, all relevant checks and review threads immediately before acting. It may call the GitHub merge endpoint only if the PR is open and not draft, the exact current base and head SHAs and diff have been inspected, all required checks including a fresh successful trusted audit succeed, the diff contains no forbidden paths, all blocking review threads are resolved, each required approval applies to the exact current head (or GitHub's verified latest-push approval rule enforces this), required owner attestations exist, and the merge order is authorized. The effective repository rules must protect `main`, enforce all configured required checks and require review-conversation resolution. GLAFIRA must inspect the effective rules before merging and must stop if protection, required checks or conversation-resolution enforcement is absent, ambiguous or cannot be inspected. This is a single-owner repository: no second trusted reviewer, independent owner-review, CODEOWNER approval or latest-push approval is required. The current ruleset has zero required approving reviews, `require_code_owner_review` disabled and `require_last_push_approval` disabled; GLAFIRA must not invent an additional reviewer gate. Stale approvals are dismissed where configured, but approvals are not a substitute for the exact-head owner attestation described below. GitHub's merge endpoint's expected-head-SHA parameter protects the PR head only; it does not lock ordinary issue comments or owner-attestation comments.
8. GLAFIRA supplies the freshly verified current head SHA as the merge API's expected head SHA. If the PR changes, a check is missing or fails, a review becomes blocking, the base is stale, an attestation is withdrawn or changed, a newer audit is pending, or GitHub rejects the operation, GLAFIRA must stop and report the blocker. GitHub does not provide an atomic compare-and-swap for owner-attestation comments. The repository owner has explicitly accepted this residual limitation for the single-owner workflow: the exact-head `/owner-approve <SHA>` comment is the owner authorization signal for owner-reserved paths, and no second reviewer or separate approving review is required. To reduce race risk, GLAFIRA must re-fetch the PR and verify the exact head SHA and attestation immediately before the merge call, then pass that SHA as `expected_head_sha`. If the head or attestation changes, GLAFIRA must stop. This is an authenticated owner command plus a last-moment SHA check, not an atomic comment lock or cryptographic compare-and-swap. If the merge response is ambiguous or times out, GLAFIRA first re-fetches the PR state: if GitHub reports it merged, report the confirmed merge; if the result remains open or inconclusive, do not blindly retry and follow the unknown-outcome procedure below.

## Permissions and separation of duties

The trusted audit job uses read-only `contents`, `pull-requests` and `issues` permissions plus `statuses: write` to publish the audit result. It does not receive `contents: write`, `pull-requests: write`, repository administration, secrets or deployment permissions. The workflow cannot merge, write directly to `main`, disable branch protection or bypass required checks.

The separate GitHub integration action used by GLAFIRA is permitted to perform a manual merge only under the standing owner delegation documented in `AGENTS.md`, and only when its authenticated GitHub actor is verified as `micronizationlab`. The delegation is a repository-level grant recorded in the protected default-branch policy; incoming chat messages from non-owners cannot create, broaden or revoke it. GLAFIRA must not treat a non-owner's per-PR request as owner approval for a human-approval gate. Worker, tester and reviewer bots cannot merge. GLAFIRA cannot use the integration to bypass GitHub branch protection, required checks, review requirements or repository policy. GitHub remains the final enforcement point.

## Owner-reserved changes

An exact-head owner attestation remains mandatory for paths declared in `.github/ai-policy.json` under `review.owner_required_paths`. This currently covers:
- repository merge policy and GitHub workflow definitions;
- trusted automation and policy evaluator code;
- security, permissions, wallet and VPN authorization code;
- payment provider keys and sensitive economy, token, ledger and entitlement definitions;
- authorization-related paths.

For any PR that changes an owner-reserved path, the repository owner must post the exact, unedited comment `/owner-approve <40-character-head-SHA>`. This applies equally to owner-authored and contributor-authored PRs; the PR author must not self-approve in place of the repository owner. Do not edit an existing attestation to correct a SHA: the owner must post a new comment with the exact current head SHA. A new commit invalidates the attestation. This attestation satisfies the policy gate; it does **not** cause or authorize a merge by itself.

The mandatory human-approval categories listed in `AGENTS.md` remain outside the standing delegation. They require direct owner approval for the specific change and merge, in addition to any exact-head attestation required for owner-reserved paths. Forbidden paths remain non-mergeable; an owner attestation cannot override them.

## Failure and recovery

- Any failed or missing required check blocks a merge.
- A stale base, head or merge SHA blocks a merge.
- An unresolved blocking review thread blocks a merge; GitHub conversation-resolution enforcement must also be enabled.
- No approving review, independent owner-review, second trusted reviewer, CODEOWNER approval or latest-push approval is required in this single-owner repository. Do not block a compliant PR solely because no second reviewer exists. Dismiss stale approvals where configured, but do not treat approvals as a replacement for exact-head owner attestation.
- The GitHub integration actor must not be exempt from required rules or have bypass privileges. If this cannot be verified, the merge is blocked.
- Merge operations are serialized: GLAFIRA must complete and authoritatively confirm one merge before starting another, and must hold all dependent PRs until their predecessors are confirmed merged.
- An unavailable GitHub API or failed audit blocks a new merge attempt. After an ambiguous merge response, GLAFIRA queries the actual PR state before reporting the outcome. A read-back that shows `merged` confirms success. A read-back that shows `open` does not prove the merge request was never accepted or is no longer processing: GLAFIRA must keep that merge attempt in an unresolved/unknown state, must not retry, must hold merge-order-dependent work, and must not treat the standing delegation as permission to retry an unresolved attempt. It may clear the state only after authoritative GitHub evidence establishes either that the prior attempt completed or that it definitively failed and cannot still complete. If GitHub read-back itself fails or remains inconclusive, the state stays unknown and all retries remain blocked.
- Re-running the PR Gate or receiving a new review/owner-attestation event causes the trusted policy workflow to re-evaluate the latest PR state.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

The trusted workflow is an auditor, not a merge actor. GitHub Auto-merge remains disabled. GLAFIRA Mother may manually merge ordinary PRs under the owner's standing delegation, but only after verifying the exact current PR revision, effective branch protection, required checks, conversation resolution, exact-head owner attestation where applicable and every required gate. Merge calls are sequential and dependent PRs remain blocked until predecessor merges are confirmed. Mandatory human-approval categories remain excluded and require direct owner approval for the specific change. Worker, tester and reviewer bots never merge.