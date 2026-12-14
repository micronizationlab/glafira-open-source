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


## Current Stage 1 Core Lite decisions — 2026-12-06

The following accepted owner decisions supersede conflicting Stage 1 topology statements in ADR-0006–ADR-0009, including the server-hosted Mother/PostgreSQL backup/runtime passages in ADR-0008. Stage 1 is Windows Core Lite + Android client; Stage 2 remains the full Mother Core deployment.

| ADR | Decision | Status |
|---|---|---|
| [0010](0010-stage1-authority-model.md) | Stage 1 authority and domain ownership matrix | Accepted by owner |
| [0011](0011-core-lite-profile.md) | Windows Tauri shell + Python Core Lite + SQLite | Accepted by owner |
| [0012](0012-offline-sync-protocol.md) | Durable operation log, idempotency, ACK and tombstones | Accepted by owner |
| [0013](0013-device-pairing-and-session-model.md) | QR pairing, Ed25519 device identity and scoped sessions | Accepted by owner |
| [0014](0014-model-router-boundary.md) | Mandatory Core Model Router boundary | Accepted by owner |
| [0015](0015-temporary-component-policy.md) | Temporary/permanent components; Android lifecycle constraints | Accepted by owner |
| [0016](0016-stage1-owner-authentication-cryptography.md) | Stage 1 Argon2id owner-password hashing and Ed25519 verification dependencies | Accepted for Stage 1 implementation; merge approval gate remains |


## Proposed Stage 1 process decisions

| ADR | Decision | Status |
|---|---|---|
| [0017](0017-stage1-ci-strategy.md) | Split Stage 1 validation into per-PR Fast CI and opt-in Full CI | Proposed |
| [0018](0018-stage1-parallel-work.md) | GLAFIRA-managed parallel coding tasks on disjoint paths; bots write code only and never create PRs or run checks | Proposed |
| [0019](0019-ai-review-policy.md) | GLAFIRA delta-review method; pre-existing findings remain non-blocking; only diff-attributable regressions and violations block | Proposed |
| [0020](0020-stage1-android-chat-authority-consent-lifecycle.md) | Stage 1 Android chat authority, per-message consent, device-scoped permissions, E2EE key lifecycle and 30-day chat Trash | Accepted by owner (2026-12-14) |
| [0021](0021-owner-memory-encryption-at-rest.md) | Stage 1 owner-memory encryption at rest, DPAPI portability and recovery proposal | Proposed — owner decisions outstanding |
| [0025](0025-pr-gate-live-merge-status.md) | Publish required-ci on the validated live PR merge ref without weakening merge gates | Accepted — within the standing Stage 1 delegation in AGENTS.md |

| [0024](0024-signed-core-lite-candidate.md) | Separately signed Core Lite release candidate; reuses the protected Tauri signing pipeline | Accepted — within the standing Stage 1 delegation in AGENTS.md |

| [0022](0022-android-compose-ui-foundation.md) | Jetpack Compose, Material 3, Navigation Compose, Activity Compose and lifecycle-aware ViewModel for the Android application shell | Accepted for Stage 1 Android UI implementation |

| [0026](0026-chat-bridge-wire-contract.md) | Versioned, ciphertext-only Stage 1 Chat Bridge wire contract, device-scoped grants, consent, idempotency and deletion semantics | Accepted — contract only; runtime implementation remains separate |

| [0023](0023-desktop-local-model-settings.md) | Owner-managed local llama.cpp Model Router settings and typed Desktop control surface | Accepted for Stage 1 implementation |

| [0027](0027-android-local-storage-encryption.md) | Proposed SQLCipher-based encryption design for Android private notes and durable outbox; no production dependency or migration yet | Proposed — compatibility POC, recovery policy and reference-device measurements pending |

| [0028](0028-owner-managed-memory-v01.md) | Owner-only Core Lite memory store with version history, explicit rollback, soft-delete and confirmed purge | Accepted — Stage 1 implementation in #485 |
| [0029](0029-android-tink-chat-crypto.md) | Android Tink 1.24.0 HPKE, AES-256-GCM content keys and fail-closed Android Keystore keyset storage | Accepted — subordinate to ADR-0020 |
