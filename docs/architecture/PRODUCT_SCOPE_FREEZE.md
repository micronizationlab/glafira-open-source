# Product Scope Freeze — GLAFIRA Open Source

**Status:** owner-approved scope boundary, 2026-12-04  
**Normative decision:** [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md)

## Delivery order

1. **Stage 1 — Android + GLAFIRA Mother Desktop:** complete the current two-application test configuration, Bridge integration, local operation and acceptance.
2. **Stage 2 — Mother Desktop/Core expansion:** expand the owner control center and stabilize Core after Stage 1 passes acceptance.
3. **Stage 3 — RRS:** only after the first stage is accepted and GLAFIRA v1.0 scope is explicitly reopened. Until then, RRS is out of scope.

**Mandatory scope statement:** **RRS is out of scope until v1.0.**

## Active first-stage scope

- GLAFIRA Android on the phone and GLAFIRA Mother Desktop on Windows.
- A local core and SQLite database on each application; no third, separately deployed GLAFIRA Server is required for the current test configuration.
- Bridge communication using the accepted REST + WebSocket approach.
- Offline Android operation, durable outbound queue, reconnect, idempotent delivery and entity-specific synchronization.
- Three memory levels: short-term dialogue, long-term owner facts and current project/task memory.
- Reliable single-agent task execution with durable state, timeouts, retries, checkpoints and safe resume.
- Model routing among explicitly approved local/remote providers; each external-provider action requires explicit approval.
- Privacy controls, secure OS credential storage, encrypted backup and guided restore.
- Tauri 2 + Rust for Mother Desktop and future Desktop Node, subject to exact dependency/version/license checks.

This is the active requirements boundary, not a claim that these features are already implemented.

## Frozen until v1.0 or a later explicit owner decision

- RRS federation and distributed compute.
- WS13 External Kadrovik/OSINT, WS14 Internal Kadrovik/network workforce, WS15 Token economy and WS16 B2B campaigns.
- Token ledger implementation, balances, issuance, rewards, purchases, transfers and economic circulation.
- Node contribution, public/third-party nodes, commercial proxy infrastructure and distributed task rewards.
- iOS, voice assistant/wake word/background voice and AI Scout.
- General-purpose password manager.
- External HR/OSINT, banking/sole-proprietor finance and specialist professional-role products.

Frozen material is retained only under [experimental RRS documentation](../experimental/rrs/README.md) or marked as a frozen reference. It must not be treated as active roadmap work, implementation authorization or v1.0 acceptance criteria.

## Reopening gate

A frozen area may be reopened only after the Stage 1 acceptance evidence is approved, the v1.0 scope is explicitly reviewed, and a new ADR records legal, security, privacy, resource, economic and implementation gates as applicable.
