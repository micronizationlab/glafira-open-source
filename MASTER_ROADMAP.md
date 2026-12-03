# Master Roadmap

**Status: proposed sequence; no dates or delivery commitments.**

## Phase 0 — Scope and governance
Confirm boundaries, goals, platforms, non-goals, contribution rules and measurable acceptance criteria.

## Phase 1 — Independent audit
Audit decomposition and missing capabilities; compare OSS alternatives; verify exact licenses, dependencies, maintenance, security and platform support; model threats and data flows; estimate resource needs and total cost.

## Phase 2 — Architecture decisions
Define service boundaries, API contracts, event formats and data ownership. Choose deployment profiles. Approve only components with evidence and replacement strategies. Publish architecture decision records.

## Additional product architecture gates — WS13–WS15\n\nBefore implementation of the two Kadrovik products or token settlement, complete independent legal, privacy, abuse, security, economic and operational reviews. WS13 (external OSINT), WS14 (internal network workforce) and WS15 (token ledger) have separate owners/contracts/data domains and explicit integration gates. Do not use distributed personal devices for OSINT collection by default. Do not permit service components to mutate token balances directly.\n\n## Phase 3 — Minimal end-to-end prototype
After Phase 2, select a minimal vertical slice demonstrating identity, one client, one model path, one tool path, policy enforcement, persistence and audit logging. Test failure, offline and recovery behavior.

## Phase 4 — Platform expansion
Add clients, providers, integrations and workflows incrementally. Maintain compatibility and migration tests. Measure representative low-resource and desktop hardware.

## Phase 5 — Hardening and release
Independent security and license review; reproducible builds, signed artifacts, update rollback, vulnerability response, documentation and release criteria.

## Gate rule
Do not begin broad implementation because a candidate appears in the catalogue. Each phase requires evidence and a recorded go/no-go decision.

## Optimization path — first usable product

The phase sequence above is refined by the independent architecture audit. The first implementation target is one end-to-end vertical slice, not parallel implementation of all workstreams:

1. Select the first client and minimum device profile.
2. Implement one local Core process with explicit module contracts.
3. Connect one model provider through a replaceable adapter.
4. Add one read-only tool, then one side-effecting tool guarded by deterministic authorization and exact-action owner approval.
5. Persist task state and privacy-safe audit events locally.
6. Export, back up and restore the data; verify restoration in an automated test.
7. Exercise offline mode, provider timeout, restart, cancellation, duplicate commands and permission revocation.
8. Measure startup, peak RAM, storage, battery/network use and task latency on the minimum supported device.

Only after this slice passes should the project add memory/vector retrieval, voice, synchronization, remote bridge, MCP/plugin ecosystem, distributed workers or B2B services. These remain independently gated capabilities.

**Service-splitting gate:** no module becomes a separately deployed service without an ADR showing a measured scaling, availability, security-isolation, legal-boundary or independent-release need and accounting for the added operational burden.

**No-go conditions:** do not add a dependency or service merely because it appears in the OSS catalogue; do not make cloud inference, telemetry, large model downloads or paid infrastructure mandatory; do not claim performance, accuracy, accessibility or recovery success without reproducible evidence.

See [Independent Architecture Audit and Optimization Plan](AUDIT_AND_OPTIMIZATION_PLAN.md).
