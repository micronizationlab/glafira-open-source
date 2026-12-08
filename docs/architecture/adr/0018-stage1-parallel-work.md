# ADR-0018: Parallel Stage 1 Work While CI Runs

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related workstreams/issues:** Stage 1 workstreams; `docs/specs/parallel-work-strategy.md`

## Context and requirements

A pull request can spend substantial time in CI. Waiting idly prevents independent Stage 1 work from progressing, while editing the same files or contract surfaces creates conflicts and invalidates the revision being tested. Parallel work must not create dependent PR chains or bypass the serial merge discipline.

## Decision

Permit a new independent task to start in a separate branch while the current PR is in CI, provided that:
- the branch starts from current `main`;
- the new task does not change any file changed by the current PR;
- if the current PR changes contracts or generated contract surfaces, the parallel task does not change or depend on those surfaces;
- each PR remains exactly one independent task;
- the parallel PR remains unmerged until the current PR completes its review, required checks, and merge;
- Full CI is opt-in by `full-ci` label and is not run on every push.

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
- More branches may exist concurrently; Full CI is deliberately not run for every push.

## Validation and acceptance criteria

- PR descriptions declare allowed and forbidden paths.
- Changed-file intersection with the current PR is checked before parallel implementation.
- Contract-changing PRs block parallel edits to contract sources and generated clients.
- Parallel PR is not merged before the current PR completes.
- Fast CI runs on each PR; Full CI runs only by label or after merge to `main`.

## Migration and exit strategy

Apply immediately as the Stage 1 work policy. Revisit if parallel branches repeatedly conflict or if measured CI/merge throughput worsens. The coordinator may temporarily serialize work on a shared high-risk surface.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
- Conditions: No overlapping files, no contract coupling, and no out-of-order merge.
