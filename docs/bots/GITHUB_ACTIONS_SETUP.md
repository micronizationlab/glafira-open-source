# GitHub Actions Bot Kit — setup and operating limits

This repository integration is deliberately conservative. It creates plans and reviewable draft PRs; it never merges, deploys or changes repository protection.

## Required repository configuration

Create a fine-grained PAT secret named `BOT_PAT` only if you want worker-created PRs to trigger normal PR workflows. Restrict it to this repository and grant only:
- Contents: read and write
- Pull requests: read and write

Do not give the token administration, Actions, secrets, deployments or organization permissions. The worker subprocess never receives GitHub credentials. The workflow uses the built-in `GITHUB_TOKEN` for issue reads and labels; `BOT_PAT` is used only by the draft-PR creation action.

Set repository variable `WORKER_BOT_CMD` only after reviewing the exact executable and its sandbox. If it is absent, the worker remains in dry-run mode. The command is split into an executable and arguments; shell expansion is not performed. It runs on an ephemeral GitHub-hosted runner and receives no GitHub token. Do not point it at a privileged self-hosted runner.

## Triggers and authorization

- Issues labeled `ai-plan` or `ai-worker` are accepted only when the person applying the label has verified write-level repository permission.
- Comment commands are accepted only from OWNER, MEMBER or COLLABORATOR associations: `/plan`, `/worker`, `/cancel`, `/status`.
- `/cancel` and `/status` are recognized as control-only commands and do not start code execution in this version.
- A task-state service is not yet implemented, so `/status` does not return a live status report.
- Pull-request comments never start the worker.
- Bot actors are denied.
- The label authorization check fails closed if GitHub cannot verify the actor's permission.

## Risk policy

The policy is in `.github/ai-policy.yaml`. Forbidden paths always deny PR creation. High-risk paths receive a human-review label and are marked as requiring owner review. A mixed patch is never classified as low risk merely because one file is documentation. File-count and patch-line budgets are enforced before PR creation.

The repository ruleset currently requires the `required-ci` check but has zero mandatory approvals and does not enforce CODEOWNERS review. Therefore the high-risk review label is not, by itself, a merge block. Before enabling worker execution on high-risk code, the owner must enable required CODEOWNERS approval (or another explicit owner-approval gate) in branch protection. If using BOT_PAT for worker-created PRs, use a dedicated bot account so the repository owner can approve the bot's PR; a PAT belonging to the owner creates PRs authored by the owner, who cannot approve their own PR.

The low-risk allowlist is classification metadata only. Auto-merge is disabled (`auto_merge_enabled: false`) because repository policy requires the owner to perform merges. No workflow approves, merges, deploys or bypasses branch protection.

## Workflows

- `ai-worker.yml`: authorized issue trigger, plan/dry-run or configured worker, policy validation and draft PR.
- `ai-tester.yml`: deterministic checks and an artifact report. Skipped checks remain explicitly skipped; partial coverage is not reported as passed.
- `ai-reviewer.yml`: deterministic path/risk report artifact. It does not post speculative or activity-only comments.

## Labels

Create `ai-plan`, `ai-worker`, `needs-human-review`, `risk-high`, `risk-medium`, `risk-low`. Labels are queue markers, not authorization by themselves.

## Branch protection

Keep the existing required check `required-ci`. Do not add AI Tester or AI Reviewer as required checks until their coverage is complete and the owner explicitly approves that change. Keep PR review and required status checks enabled. Never grant these workflows permission to bypass protection.

## Current limitations

This kit is GitHub Actions glue, not a complete GLAFIRA orchestrator or secure multi-tenant sandbox. The worker command is an owner-configured executable; no LLM, GPU, model provider or remote agent is bundled. The reviewer currently performs deterministic policy classification only. No automated merge is implemented.
