# PR review and owner-commanded merge policy

## Purpose

The trusted workflow audits pull requests and publishes a verifiable policy status. **It does not merge pull requests.** GLAFIRA Mother may execute an individual merge through the connected GitHub integration only after receiving a direct, unambiguous command from the repository owner in the current authenticated ChatGPT session.

This is an owner-commanded manual operation, not GitHub auto-merge. No PR may be merged merely because checks pass, a risk class is low, an owner attestation exists, or a previous command authorized another PR. Each merge requires its own direct owner command that identifies both the PR number and the exact 40-character head SHA the owner authorizes. A command that names only a PR, or a command issued for an earlier head, is insufficient. Any new commit requires a new command for the new SHA.

## Review and audit path

1. The unprivileged `PR Gate` runs the required Python regression suites and static architecture, license and design checks on the exact PR candidate.
2. Review Event Relay remains unprivileged and does not execute candidate code.
3. Trusted PR Policy Audit runs from the current `main` revision. It fetches PR data as Git objects and never executes PR-head code with write credentials.
4. The policy audit verifies the current base SHA, head SHA, synthetic merge SHA, changed paths, forbidden paths and any owner-reserved-path attestation. Configured file-count and patch-size budgets are advisory: exceeding them is reported but does not by itself fail the audit or require an owner size exception; all path, CI, review and branch-protection gates still apply.
5. The trusted audit publishes `trusted-pr-policy-audit` to the verified synthetic merge SHA and uploads its report. It **never calls the GitHub pull-request merge endpoint**.
6. After the owner directly commands a specific merge for an exact PR head SHA, GLAFIRA verifies that the authenticated GitHub integration account is exactly the configured repository owner (`micronizationlab`). A ChatGPT-session identity alone is insufficient. If the GitHub actor cannot be verified, GLAFIRA must not merge. The command is bound to the named head SHA: if the PR head differs at the first verification or at any later point, the command is invalid and a new direct command for the new SHA is required.
7. GLAFIRA re-fetches the PR, base ref, all relevant checks and review threads immediately before acting. It may call the GitHub merge endpoint only if the exact owner-authorized head and base are current, all required checks including a fresh successful trusted audit succeed, the diff contains no forbidden paths, all blocking review threads are resolved, required approvals and owner attestations exist, and the merge order is authorized. For owner-reserved paths, the trusted audit must have completed after the direct merge command and must verify the currently present exact-head owner attestation. GLAFIRA must confirm that no later attestation-changing event or newer audit run invalidates that result. The repository branch-protection rules must require the PR branch to be up to date with its base; if that strict protection cannot be verified, GLAFIRA must stop. GitHub's merge endpoint's expected-head-SHA parameter protects the PR head only. Strict branch protection is the platform control against a base-ref race; it does not lock review threads, comments or owner attestations.
8. GLAFIRA supplies the owner-authorized head SHA as the merge API's expected head SHA. If the PR changes, a check is missing or fails, a review becomes blocking, the base is stale, an attestation is withdrawn or changed, a newer audit is pending, or GitHub rejects the operation, GLAFIRA must stop and report the blocker. GitHub does not provide an atomic compare-and-swap for review comments or owner attestations: a revocation occurring after GLAFIRA's final attestation check and before GitHub processes the merge remains a narrow residual race window. GLAFIRA must not claim branch protection closes that window; it minimizes it by making the audit and attestation checks immediately before the merge call. If the merge response is ambiguous or times out, GLAFIRA first re-fetches the PR state: if GitHub reports it merged, report the confirmed merge; if it remains open, do not blindly retry and report the unresolved result for a fresh owner command.

## Permissions and separation of duties

The trusted audit job uses read-only `contents`, `pull-requests` and `issues` permissions plus `statuses: write` to publish the audit result. It does not receive `contents: write`, `pull-requests: write`, repository administration, secrets or deployment permissions. The workflow cannot merge, write directly to `main`, disable branch protection or bypass required checks.

The separate GitHub integration action used by GLAFIRA is invoked only in response to the repository owner's direct command for one identified PR, and only when the integration's authenticated GitHub actor is verified as `micronizationlab`. Worker, tester and reviewer bots cannot merge. GLAFIRA cannot use the integration to bypass GitHub branch protection, required checks, review requirements or repository policy. GitHub remains the final enforcement point.

## Owner-reserved changes

An exact-head owner attestation remains mandatory for paths declared in `.github/ai-policy.json` under `review.owner_required_paths`. This currently covers:
- repository merge policy and GitHub workflow definitions;
- trusted automation and policy evaluator code;
- security, permissions, wallet and VPN authorization code;
- payment provider keys and sensitive economy, token, ledger and entitlement definitions;
- authorization-related paths.

For any PR that changes an owner-reserved path, the repository owner must post the exact, unedited comment `/owner-approve <40-character-head-SHA>`. This applies equally to owner-authored and contributor-authored PRs; the PR author must not self-approve in place of the repository owner. Do not edit an existing attestation to correct a SHA: the owner must post a new comment with the exact current head SHA. A new commit invalidates the attestation. This attestation satisfies the policy gate; it does **not** cause or authorize an automatic merge. It also does not replace the separate direct owner command required for each GLAFIRA-executed merge.

Forbidden paths remain non-mergeable; an owner attestation cannot override them. Changes listed in `AGENTS.md` as mandatory human-approval gates require that human approval and a direct owner command for the specific merge.

## Failure and recovery

- Any failed or missing required check blocks a merge.
- A stale base, head or merge SHA blocks a merge.
- An unresolved blocking review thread blocks a merge.
- An unavailable GitHub API or failed audit blocks a new merge attempt. After an ambiguous merge response, GLAFIRA queries the actual PR state before reporting the outcome. A read-back that shows `merged` confirms success. A read-back that shows `open` does not prove the merge request was never accepted or is no longer processing: GLAFIRA must keep that merge attempt in an unresolved/unknown state, must not retry, must not accept a new merge command as reconciliation, and must hold merge-order-dependent work. It may clear the state only after authoritative GitHub evidence establishes either that the prior attempt completed or that it definitively failed and cannot still complete. If GitHub read-back itself fails or remains inconclusive, the state stays unknown and all retries remain blocked.
- Re-running the PR Gate or receiving a new review/owner-attestation event causes the trusted policy workflow to re-evaluate the latest PR state.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

The trusted workflow is an auditor, not a merge actor. GitHub auto-merge remains disabled. GLAFIRA may execute only a specifically owner-commanded merge after verifying the exact PR revision and every required gate. Low-risk classification, previous authorizations and owner attestation never substitute for the direct command for that PR.
