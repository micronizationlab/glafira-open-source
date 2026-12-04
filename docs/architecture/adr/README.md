# Architecture Decision Records

Store one ADR for each material architecture, dependency, security, platform, data-format, or deployment decision.

## Lifecycle

- **Proposed:** alternatives and evidence are being gathered.
- **Accepted:** owner decision recorded; implementation may proceed subject to stated conditions.
- **Rejected:** not selected; retain rationale to avoid repeating the same evaluation.
- **Superseded:** replaced by a later ADR; link the successor.

Never infer acceptance from a merge, dependency declaration, package directory, or candidate catalogue entry.

Use [0000-template.md](0000-template.md). Record exact component versions and direct/transitive license findings. Link validation evidence, issues, and implementation PRs.


## Mandatory decision quality checklist

Every material ADR must include:
- at least two viable alternatives where they exist, plus defer/do nothing;
- rejected alternatives and the specific evidence/reason for rejection (not merely a preference statement);
- exact upstream repository, version/revision, platform support and license/usage terms;
- security, privacy, accessibility, resource, battery/thermal, maintenance and total-cost consequences;
- reproducible proof-of-concept or benchmark method, including hardware and workload;
- migration/exit strategy, compatibility impact and explicit owner decision.

For model-backed features, the runtime license and model-weight license are separate review items. See MODEL_LICENSE_LEDGER.md. A proposed ADR or merged research document is not approval to add a runtime dependency or distribute weights.


## Accepted owner decisions

| ADR | Decision | Status |
|---|---|---|
| [0003](0003-first-release-platform-and-core-bridge-boundaries.md) | Q85–Q86 first-release scope, minimum Android device, Core Foundation, Bridge and Desktop boundaries | Accepted |
| [0004](0004-independent-owner-accounts-and-isolation.md) | Independent owners; private personal GLAFIRA environments; no base shared-team or cross-owner access | Accepted |
| [0005](0005-android-mother-desktop-sync-policy.md) | Current Android + Mother Desktop two-app test topology, offline autonomy, sync authority, queue and retention policy | Accepted by owner |
| [0006](0006-consolidated-owner-decisions-and-v1-scope.md) | Consolidated owner decisions 1–54, RRS v1.0 freeze, Tauri 2, CRDT/domain authority, MVP boundaries | Accepted by owner |
| [0007](0007-core-server-bridge-security-release-decisions.md) | 40 follow-up decisions: Core/Server profiles, sync, memory, encryption, backup, AI, agents, UI, release and license | Accepted by owner |
| [0008](0008-privacy-backup-remote-access-and-contribution-governance.md) | Owner decisions 41–52: privacy retention, archive, backup operations, remote access, Core runtime, device revocation, assets and DCO | Accepted by owner |
| [0009](0007-core-server-bridge-security-release-decisions.md#owner-approved-implementation-refinements-2026-12-04--adr-0009) | Mother Desktop frontend, loopback HTTP/SSE, Tauri-supervised Windows Core, operation log + tombstones, durable ACK, SQLCipher acceptance gate and capability-based agent isolation | Accepted by owner; incorporated as a dated refinement in ADR-0007 |
