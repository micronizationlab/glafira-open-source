# GitHub Actions — v0.1 PR Policy Audit

The v0.1 bot scope is deliberately limited to one scenario: a trusted, read-only policy audit of each pull-request head SHA.

## Execution boundary

- `PR Gate` runs candidate tests with a read-only token.
- `Review Event Relay` is unprivileged: no secrets, no write permissions, no checkout and no candidate-code execution.
- `Trusted PR Policy Audit` runs from the default branch after trusted workflow-run events, or after an owner issue-comment event. It fetches the current PR metadata from GitHub, checks out the current trusted `main` revision, fetches the PR head only as Git data, and never executes PR-head code.
- The trusted workflow publishes `trusted-pr-policy-audit` directly to the exact verified head SHA. The status context is not a required branch-protection check until its post-bootstrap behavior has been verified on an ordinary PR.
- `.github/ai-policy.json` is the sole policy source. Missing, malformed or unrecognized policy data must fail closed.

The workflow deliberately does not use `pull_request_target`: GitHub's current public-repository event policy can block that event at startup. The trusted `workflow_run` consumer is used instead.

## Approval rules

High-risk changes require an APPROVED human review from an eligible human other than the PR author. For an owner-authored PR, the repository owner may explicitly attest to the exact current head by posting:

- `/owner-approve <40-character-head-sha>` — grants owner approval for that exact head.
- `/size-exception <40-character-head-sha>` — permits that exact head to exceed the configured size budget.

Only immutable owner comments are accepted. These grants do not expire while the head SHA remains unchanged. To revoke a grant, delete its original comment; there are no `/owner-revoke` or `/size-revoke` commands, so deleting a revoke command cannot resurrect an older grant. A new head requires new owner comments. No PR-number-based exceptions are permitted.

## Disabled capabilities

Autonomous code-writing execution, issue commands, bot-created branches/PRs, AI review comments, auto-approval, auto-merge, deployment, branch-protection bypass, GPU/self-hosted execution and model invocation from CI remain disabled.

No `BOT_PAT` is needed. The trusted workflow uses the built-in `GITHUB_TOKEN` with least-privilege permissions. No repository secret is passed to a model.

## Acceptance

- One trusted report/status per verified PR head SHA.
- Forbidden paths and unmeasurable diffs fail closed.
- High-risk changes cannot pass without the required human or exact-head owner attestation.
- No candidate code executes in the trusted workflow.
- No bot comments, code changes, PR creation, merges or deployments are performed by the audit.
- Changed-file and patch-line budgets are blocking policy gates; an exception must be explicitly approved by the repository owner for the individual PR.
