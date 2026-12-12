# ADR-0019: Delta Review and Pre-existing Finding Policy

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related work:** `.github/ai-policy.json`, `AGENTS.md`, `docs/specs/ai-review-policy.md`

## Context

Stage 1 PRs can be subjected to repeated broad LLM review passes after each push. Repeated review cycles can rediscover defects that predate the PR, vary conclusions between runs, and reopen already-known findings. This creates unbounded review/fix loops and diverts effort from closing Stage 1 P0 work. At the same time, genuine regressions, contract breaks, and security weaknesses introduced by a PR must remain blocking.

## Decision

Adopt a bounded delta-review policy:

- The initial review examines the PR's changed files.
- Every subsequent review records both base and head SHAs; head changes trigger delta review, while base changes trigger targeted reassessment of affected interactions.
- Findings must be attributable to the current diff and supported by evidence, including causality when a regression manifests on an unchanged line.
- Pre-existing findings and findings with uncertain origin are non-blocking for the current PR; GLAFIRA records them as technical debt and may recommend a separate issue.
- Only reproducible new regressions, newly introduced or worsened contract violations, newly introduced or worsened security weaknesses, and failed required deterministic gates may block.
- Duplicate findings prefer stable finding IDs; fallback fingerprints use normalized rule, path, semantic anchor, and canonical title so line shifts or wording changes do not reopen the same issue.
- This review procedure never overrides DCO, trusted policy audit, required CI, or the Stage 1 scope boundary. Standing owner delegation covers eligible Stage 1 security/device-trust and additive contract work without a separate per-PR or per-SHA attestation; changes outside that scope require a new owner decision.

## Alternatives

| Alternative | Benefit | Cost / reason |
|---|---|---|
| Full review after every push | Broad repeated coverage | Repeats known findings, increases nondeterministic churn; rejected |
| Disable AI reviews | Stops review loops | Removes useful independent review; rejected |
| Defer the decision / make no policy change | Avoids changing review governance before more evidence is available | Leaves repeated full reviews and inconsistent treatment of pre-existing findings unresolved; rejected for current Stage 1 delivery |
| Delta review with provenance classification (selected) | Focuses on changed code and preserves real blockers | Requires GLAFIRA to record reviewed base/head SHAs, assess changed-base interactions, and establish finding provenance |

## Consequences and accepted risks

- Some pre-existing debt remains visible until handled in a separate task.
- GLAFIRA may miss a latent issue outside the current diff; required security, contract, and deterministic CI gates remain independent.
- LLM output can still vary. Stable finding fingerprints, explicit evidence, and bounded review scope reduce repeated noise but do not make model judgments deterministic.
- External review-bot integrations are disabled under the current operating policy. This ADR defines GLAFIRA's internal review method and does not authorize re-enabling external reviewer bots.

## Validation and acceptance criteria

- `.github/ai-policy.json` contains machine-readable delta-review and finding-classification rules.
- `AGENTS.md` requires GLAFIRA to apply the policy and keeps bots restricted to code authoring.
- The policy spec defines evidence for new vs pre-existing findings and explicitly prevents unchanged-code findings from blocking.
- Security and contract gates remain blocking for violations introduced or worsened by the current diff.
- GitHub Auto-merge is permitted for eligible Stage 1 changes, including security/device-trust and additive contract work, after required checks pass. Production infrastructure and other work outside Stage 1 remain excluded until separately authorized.

## Revisit

Review after the Stage 1 P0 workstreams (Authority Model, Offline Sync, Security/device trust, Model Router) are closed and after enough PR history exists to measure duplicate findings, false-positive rates, and regressions first detected after merge. Revert or tighten only through a reviewed policy/ADR update with concrete evidence.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
