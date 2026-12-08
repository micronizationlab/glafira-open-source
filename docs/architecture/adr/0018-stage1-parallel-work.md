# ADR-0018: Parallel Stage 1 Work While CI Runs

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related workstreams/issues:** Stage 1 workstreams; `docs/specs/parallel-work-strategy.md`

## Context and requirements

A pull request can spend substantial time in CI. Waiting idly prevents independent Stage 1 work from progressing, while editing the same files or contract surfaces creates conflicts and invalidates the revision being tested. Parallel work must not create dependent PR chains or bypass the serial merge discipline.

## Decision

Permit GLAFIRA to start a new independent task in a separate branch while the current PR is in CI. All bots are currently disabled; delegation in this decision becomes available only after a separate owner decision to enable code-writing bots. The following conditions apply:
- GLAFIRA creates the branch from current `main`; after the owner explicitly enables bots, GLAFIRA may assign that existing branch to a coding bot when code-writing assistance is useful. Until then, GLAFIRA implements the task directly;
- the new task does not change any file changed by the current PR;
- if the current PR changes contracts or generated contract surfaces, the parallel task does not change or depend on those surfaces;
- each PR remains exactly one independent task;
- GLAFIRA alone opens/updates the parallel PR, which remains unmerged until the current PR completes its review, required checks, and merge;
- after enablement, coding bots only write code in GLAFIRA-assigned paths and do not create branches/PRs, test, review, or evaluate CI;
- GLAFIRA alone selects and runs checks, evaluates CI, and merges;
- additional validation never replaces or bypasses the repository's required checks.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Serialize all implementation and CI | Simplest branch graph | Wastes available development time | Current long CI feedback cycles |
| Allow disjoint parallel branches (selected) | Higher throughput with clear ownership boundaries | Requires changed-file comparison and merge ordering | PR file lists and independent workstreams |
| Parallel edits to overlapping files | May appear faster | Merge conflicts, stale tests, accidental overwrite | Rejected by repository's one-task-per-PR rule |
| Defer parallel work until CI completes | No concurrent branch risk | Preserves the current bottleneck | No technical need when paths are disjoint |

## Component and license evidence

- Upstream repository: GitHub repository branch and pull-request workflow.
- Exact version/revision: repository policy; no new dependencies.
- Direct/transitive licenses: not applicable.
- Maintenance/security review: owner approval gates remain unchanged.
- Platform support: all Stage 1 source paths.

## Consequences

### Positive
- Independent implementation proceeds while CI runs.
- The current PR's tested diff remains untouched.
- Merge order and review boundaries remain explicit.

### Negative / trade-offs
- Parallel branches may need rebasing after the current PR merges.
- Some apparently independent tasks are coupled through contracts or generated sources and must wait.

### Security and privacy
- Security, device trust, backup-key, contracts, and production-infrastructure gates remain in force. Parallelism never grants merge authority or waives owner approval.

### Accessibility and platform behavior
- No runtime behavior changes.

### Performance, resource use, and cost
- More branches may exist concurrently; additional validation is requested only when justified by task risk and is not run on every push.

## Validation and acceptance criteria

- GLAFIRA creates the branch from the current `main` and records allowed/forbidden paths.
- GLAFIRA checks changed-file intersection with the current PR before assigning code-writing work.
- Contract-changing PRs block parallel edits to contract sources and generated clients.
- After explicit owner enablement, coding bots modify only code in the assigned branch and never create branches/PRs or run checks. Until then, GLAFIRA implements directly.
- GLAFIRA alone creates/updates PRs, runs required checks, evaluates CI, and merges.
- A parallel PR is not merged before the current PR completes.
- Additional comprehensive validation is requested only when justified by task risk.

## Migration and exit strategy

Apply immediately as the Stage 1 work policy. Revisit if parallel branches repeatedly conflict or if measured CI/merge throughput worsens. The coordinator may temporarily serialize work on a shared high-risk surface.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
- Conditions: GLAFIRA owns branches and PRs; coding bots only write code in assigned paths; no overlapping files, no contract coupling, no bot testing/review, and no out-of-order merge.
