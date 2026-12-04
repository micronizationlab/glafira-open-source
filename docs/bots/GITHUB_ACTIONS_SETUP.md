# GitHub Actions — v0.1 PR Policy Audit

The v0.1 bot scope is deliberately limited to one scenario: read-only policy audit of every pull-request head SHA.

The required-ci workflow enumerates changed paths and patch size, classifies risk from .github/ai-policy.yaml, fails closed on forbidden paths, and requires an APPROVED human review from a collaborator other than the PR author for high-risk changes. It writes one JSON report and one Actions job summary and uploads the report as an artifact. It does not post comments.

Explicitly disabled: autonomous worker/code-writing execution; issue commands; bot-created branches/PRs; AI review comments; auto-approval; auto-merge; deployment; branch-protection bypass; GPU/self-hosted execution.

No BOT_PAT is needed. The workflow uses the built-in GITHUB_TOKEN with contents:read and pull-requests:read. No model process is started and no repository secret is passed to a model.

High-risk changes need one APPROVED review by a human OWNER, MEMBER or COLLABORATOR who is not the PR author. PR #26 has a one-time explicit owner authorization recorded in .github/ai-policy.yaml because the owner directly instructed this integration and merge. Remove the exception after merge.

Measurable acceptance: one report per PR head SHA; no forbidden-path pass; no high-risk pass without human approval or explicit owner exception; zero bot comments, code changes, PR creation, merges or deployments. File/patch thresholds are visibility warnings for human PRs, not a hard limit for this owner integration.