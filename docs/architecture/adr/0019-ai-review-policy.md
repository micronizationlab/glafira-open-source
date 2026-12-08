# ADR-0019: Delta Review and Pre-existing Finding Policy

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related work:** `.github/ai-policy.json`, `AGENTS.md`, `docs/specs/ai-review-policy.md`

## Context

Stage 1 PRs are repeatedly subjected to broad LLM reviews after each push. Review bots can rediscover defects that predate the PR, vary their conclusions between runs, and reopen already-known findings. This creates unbounded review/fix loops and diverts effort from closing Stage 1 P0 work. At the same time, genuine regressions, contract breaks, and security weaknesses introduced by a PR must remain blocking.

## Decision

Adopt a bounded delta-review policy:

- The initial review examines the PR's changed files.
- Every subsequent review examines only the delta since the last reviewed head SHA.
- Findings must be attributable to the current diff and supported by evidence.
- Pre-existing findings and findings with uncertain origin are non-blocking for the current PR; bots recommend a separate issue or technical-debt entry.
- Only reproducible new regressions, newly introduced or worsened contract violations, newly introduced or worsened security weaknesses, and failed required deterministic gates may block.
- Duplicate findings are tracked by a stable fingerprint and are not reposted without material new evidence.
- Review bots never override owner approval, DCO, security, contract, or other repository policy gates.

## Alternatives

| Alternative | Benefit | Cost / reason |
|---|---|---|
| Full review after every push | Broad repeated coverage | Repeats known findings, increases nondeterministic churn; rejected |
| Disable AI reviews | Stops review loops | Removes useful independent review; rejected |
| Delta review with provenance classification (selected) | Focuses on changed code and preserves real blockers | Requires bots to record reviewed SHA and finding provenance |

## Consequences and accepted risks

- Some pre-existing debt remains visible until handled in a separate task.
- A reviewer may miss a latent issue outside the current diff; required security, contract, and deterministic CI gates remain independent.
- LLM output can still vary. Stable finding fingerprints, explicit evidence, and bounded review scope reduce repeated noise but do not make model judgments deterministic.
- External review services may not natively consume repository policy files. Their repository-level instructions/configuration must point to this policy; a documentation-only policy cannot guarantee provider behavior.

## Validation and acceptance criteria

- `.github/ai-policy.json` contains machine-readable delta-review and finding-classification rules.
- `AGENTS.md` requires reviewer bots to read and follow the policy.
- The policy spec defines evidence for new vs pre-existing findings and explicitly prevents unchanged-code findings from blocking.
- Security and contract gates remain blocking for violations introduced or worsened by the current diff.
- No auto-merge is enabled for security, contracts, or production infrastructure.

## Revisit

Review after the Stage 1 P0 workstreams (Authority Model, Offline Sync, Security/device trust, Model Router) are closed and after enough PR history exists to measure duplicate findings, false-positive rates, and regressions first detected after merge. Revert or tighten only through a reviewed policy/ADR update with concrete evidence.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
