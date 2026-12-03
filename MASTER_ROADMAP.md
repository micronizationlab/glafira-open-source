# Master Roadmap

**Status: proposed sequence; no dates or delivery commitments.**

## Phase 0 — Scope and governance
Confirm boundaries, goals, platforms, non-goals, contribution rules and measurable acceptance criteria.

## Phase 1 — Independent audit
Audit decomposition and missing capabilities; compare OSS alternatives; verify exact licenses, dependencies, maintenance, security and platform support; model threats and data flows; estimate resource needs and total cost.

## Phase 2 — Architecture decisions
Define service boundaries, API contracts, event formats and data ownership. Choose deployment profiles. Approve only components with evidence and replacement strategies. Publish architecture decision records.

## Phase 3 — Minimal end-to-end prototype
After Phase 2, select a minimal vertical slice demonstrating identity, one client, one model path, one tool path, policy enforcement, persistence and audit logging. Test failure, offline and recovery behavior.

## Phase 4 — Platform expansion
Add clients, providers, integrations and workflows incrementally. Maintain compatibility and migration tests. Measure representative low-resource and desktop hardware.

## Phase 5 — Hardening and release
Independent security and license review; reproducible builds, signed artifacts, update rollback, vulnerability response, documentation and release criteria.

## Gate rule
Do not begin broad implementation because a candidate appears in the catalogue. Each phase requires evidence and a recorded go/no-go decision.
