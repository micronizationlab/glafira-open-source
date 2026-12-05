# PR review and owner-commanded merge policy

## Purpose

The trusted workflow audits pull requests and publishes a verifiable policy status. **It does not merge pull requests.** GLAFIRA Mother may execute an individual merge through the connected GitHub integration only after receiving a direct, unambiguous command from the repository owner in the current authenticated ChatGPT session.

This is an owner-commanded manual operation, not GitHub auto-merge. No PR may be merged merely because checks pass, a risk class is low, an owner attestation exists, or a previous command authorized another PR. Each merge requires its own direct owner command.

## Review and audit path

1. The unprivileged `PR Gate` runs the required Python regression suites and static architecture, license and design checks on the exact PR candidate.
2. Review Event Relay remains unprivileged and does not execute candidate code.
3. Trusted PR Policy Audit runs from the current `main` revision. It fetches PR data as Git objects and never executes PR-head code with write credentials.
4. The policy audit verifies the current base SHA, head SHA, synthetic merge SHA, changed paths, forbidden paths and any owner-reserved-path attestation. Configured file-count and patch-size budgets are advisory: exceeding them is reported but does not by itself fail the audit or require an owner size exception; all path, CI, review and branch-protection gates still apply.
5. The trusted audit publishes `trusted-pr-policy-audit` to the verified synthetic merge SHA and uploads its report. It **never calls the GitHub pull-request merge endpoint**.
6. After the owner directly commands a specific merge, GLAFIRA re-fetches the PR and all relevant checks and review threads immediately before acting. It may call the GitHub merge endpoint only if the exact head and base are current, all required checks including the trusted audit succeed, the diff contains no forbidden paths, all blocking review threads are resolved, required approvals and owner attestations exist, and the merge order is authorized.
7. GLAFIRA supplies the verified head SHA as the merge API's expected head SHA. If the PR changes, a check is missing or fails, a review becomes blocking, the base is stale, or GitHub rejects the operation, GLAFIRA must stop without retrying against a different SHA and report the blocker.

## Permissions and separation of duties

The trusted audit job uses read-only `contents`, `pull-requests` and `issues` permissions plus `statuses: write` to publish the audit result. It does not receive `contents: write`, `pull-requests: write`, repository administration, secrets or deployment permissions. The workflow cannot merge, write directly to `main`, disable branch protection or bypass required checks.

The separate GitHub integration action used by GLAFIRA is invoked only in response to the repository owner's direct command for one identified PR. Worker, tester and reviewer bots cannot merge. GLAFIRA cannot use the integration to bypass GitHub branch protection, required checks, review requirements or repository policy. GitHub remains the final enforcement point.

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
- An unavailable GitHub API or failed audit leaves the PR open; it is not reported as merged.
- Re-running the PR Gate or receiving a new review/owner-attestation event causes the trusted policy workflow to re-evaluate the latest PR state.
- No workflow disables branch protection or writes directly to `main`.

## Operational invariant

The trusted workflow is an auditor, not a merge actor. GitHub auto-merge remains disabled. GLAFIRA may execute only a specifically owner-commanded merge after verifying the exact PR revision and every required gate. Low-risk classification, previous authorizations and owner attestation never substitute for the direct command for that PR.
