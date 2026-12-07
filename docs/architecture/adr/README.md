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
| [0005](0005-android-mother-desktop-sync-policy.md) | Historical Android + Mother Desktop local topology; Stage 1 replacement: [ADR-0006](0006-consolidated-owner-decisions-and-v1-scope.md), [ADR-0007](0007-core-server-bridge-security-release-decisions.md) and [client/server sync semantics](../LOCAL_FIRST_SYNC_SEMANTICS.md) | Historical / superseded |
| [0006](0006-consolidated-owner-decisions-and-v1-scope.md) | Consolidated owner decisions 1–54, RRS v1.0 freeze, Tauri 2, CRDT/domain authority, MVP boundaries | Accepted by owner |
| [0007](0007-core-server-bridge-security-release-decisions.md) | 40 follow-up decisions: Core/Server profiles, sync, memory, encryption, backup, AI, agents, UI, release and license | Accepted by owner |
| [0008](0008-privacy-backup-remote-access-and-contribution-governance.md) | Owner decisions 41–52: privacy retention, archive, backup operations, remote access, Core runtime, device revocation, assets and DCO | Accepted by owner |
| [0009](0009-mother-desktop-sync-encryption-decisions.md) | Server Desktop frontend, retained sync/ACK/encryption/worker requirements; local loopback Core and Tauri-supervised Windows Core superseded | Accepted with Stage 1 topology supersession; incorporated into [ADR-0007](0007-core-server-bridge-security-release-decisions.md) |


## Proposed Stage 1 clarifications — 2026-12-07

These proposals do not become accepted decisions merely by being added to the repository. Until explicit owner acceptance, earlier accepted ADRs remain formally in force and any conflict must be treated as an open decision gate.

| ADR | Proposal | Status |
|---|---|---|
| [0017](0017-stage1-authority-model-correction.md) | Clarify server-hosted Mother authority; Core Lite is a bounded local runtime profile, not an independent authority | Proposed; conflicts with ADR-0010/0011 until accepted |
| [0018](0018-stage1-offline-sync-protocol-refinement.md) | Explicit operation envelope, ack_state state machine, tombstones and per-operation durable ACK rule | Proposed refinement of ADR-0012 |
| [0019](0019-stage1-model-router-policy.md) | Allowlist, context budget, PII/secret handling, structured output, timeout/retry/fallback and audit policy | Proposed supplement to ADR-0014 |


## Current Stage 1 Core Lite decisions — 2026-12-06

The following accepted owner decisions supersede conflicting Stage 1 topology statements in ADR-0006, ADR-0007 and ADR-0009. Stage 1 is Windows Core Lite + Android client; Stage 2 remains the full Mother Core deployment.

| ADR | Decision | Status |
|---|---|---|
| [0010](0010-stage1-authority-model.md) | Stage 1 authority and domain ownership matrix | Accepted by owner |
| [0011](0011-core-lite-profile.md) | Windows Tauri shell + Python Core Lite + SQLite | Accepted by owner |
| [0012](0012-offline-sync-protocol.md) | Durable operation log, idempotency, ACK and tombstones | Accepted by owner |
| [0013](0013-device-pairing-and-session-model.md) | QR pairing, Ed25519 device identity and scoped sessions | Accepted by owner |
| [0014](0014-model-router-boundary.md) | Mandatory Core Model Router boundary | Accepted by owner |
| [0015](0015-temporary-component-policy.md) | Temporary/permanent components; Android lifecycle constraints | Accepted by owner |
| [0016](0016-stage1-owner-authentication-cryptography.md) | Stage 1 Argon2id owner-password hashing and Ed25519 verification dependencies | Accepted for Stage 1 implementation; merge approval gate remains |
