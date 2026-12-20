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


## Current authority topology — owner clarification 2026-12-15

The controlling topology is the server-hosted Mother Core. It is the sole authority for shared/project data, owner and device identity, sessions, permissions and accepted operations. Android and GLAFIRA Server Desktop are authenticated clients. PostgreSQL is the authoritative Mother Core persistence baseline. Client-local SQLite is limited to permitted cache, drafts and bounded outbox state; it cannot become shared authority or silently fail over.

Windows Core Lite + SQLite is retained only as a development/test harness. It is not a product authority, production fallback, alternate writer or required Stage 1 deployment. Stage 1 / Stage 2 are architecture/deployment labels, not project phases or a delivery sequence. The following historical ADRs remain useful only within the scope explicitly preserved below; any conflicting Core Lite authority language is superseded by this topology clarification and ADR-0010.

| ADR | Preserved decision / scope | Status |
|---|---|---|
| [0010](0010-stage1-authority-model.md) | Mother Core authority, authenticated Android/Server Desktop clients, non-authoritative client storage | Accepted by owner; topology reaffirmed 2026-12-15 |
| [0011](0011-core-lite-profile.md) | Windows Core Lite + SQLite development/test harness only; no product authority | Accepted by owner; scope clarified 2026-12-15 |
| [0012](0012-offline-sync-protocol.md) | Durable operation log, idempotency, ACK and tombstones; authority remains Mother Core | Accepted by owner |
| [0013](0013-device-pairing-and-session-model.md) | Device pairing, identity and scoped sessions under Core-owned authority | Accepted by owner |
| [0014](0014-model-router-boundary.md) | Mandatory Core Model Router boundary | Accepted by owner |
| [0015](0015-temporary-component-policy.md) | Temporary/permanent component and migration policy; does not establish Core Lite authority | Accepted by owner |
| [0016](0016-stage1-owner-authentication-cryptography.md) | Owner authentication and Ed25519 verification requirements; authority remains Mother Core | Accepted within stated scope |

## Other proposed process decisions

| [0053](0053-target-platform-for-runtime.md) | Target OS/release/architecture for checksum-pinned PostgreSQL and Podman runtime artifacts | WS-12 | Proposed — owner platform decision required |

| ADR | Decision | Status |
|---|---|---|
| [0017](0017-stage1-ci-strategy.md) | Split Stage 1 validation into per-PR Fast CI and opt-in Full CI | Proposed |
| [0018](0018-stage1-parallel-work.md) | GLAFIRA-managed parallel coding tasks on disjoint paths; bots write code only and never create PRs or run checks | Proposed |
| [0019](0019-ai-review-policy.md) | GLAFIRA delta-review method; pre-existing findings remain non-blocking; only diff-attributable regressions and violations block | Proposed |
| [0020](0020-stage1-android-chat-authority-consent-lifecycle.md) | Stage 1 Android chat authority, per-message consent, device-scoped permissions, E2EE key lifecycle and 30-day chat Trash | Accepted by owner (2026-12-14) |
| [0021](0021-owner-memory-encryption-at-rest.md) | Stage 1 owner-memory encryption at rest, DPAPI portability and recovery proposal | Proposed — owner decisions outstanding |
| [0025](0025-pr-gate-live-merge-status.md) | Publish required-ci on the validated live PR merge ref without weakening merge gates | Accepted — within the standing Stage 1 delegation in AGENTS.md |

| [0024](0024-signed-core-lite-candidate.md) | Signed Core Lite dev/test harness release candidate; not a product authority or production release | Accepted — within the recorded scope |

| [0022](0022-android-compose-ui-foundation.md) | Jetpack Compose, Material 3, Navigation Compose, Activity Compose and lifecycle-aware ViewModel for the Android application shell | Accepted for Stage 1 Android UI implementation |

| [0026](0026-chat-bridge-wire-contract.md) | Versioned, ciphertext-only Stage 1 Chat Bridge wire contract, device-scoped grants, consent, idempotency and deletion semantics | Accepted — contract only; runtime implementation remains separate |

| [0023](0023-desktop-local-model-settings.md) | Owner-managed local llama.cpp Model Router settings and typed Desktop control surface | Accepted for Stage 1 implementation |

| [0027](0027-android-local-storage-encryption.md) | Proposed SQLCipher-based encryption design for Android private notes and durable outbox; no production dependency or migration yet | Proposed — compatibility POC, recovery policy and reference-device measurements pending |

| [0028](0028-owner-managed-memory-v01.md) | Owner-managed authoritative memory data model with version history, explicit rollback, soft-delete and confirmed purge; Mother Core owns shared state | Accepted within the data-model scope; local SQLite is not shared authority |

## Owner-selected component ADRs — 2026-12-15

The following component selections are recorded in Proposed ADRs. A Proposed ADR records the owner selection but does not authorize dependency addition or implementation; evidence gates remain in each ADR.

| ADR | Owner-selected component / contract | Workstream | Status |
|---|---|---|---|
| [0029](0029-openapi-typescript-client-contract.md) | openapi-typescript | WS-01 | Proposed — owner selection recorded |
| [0030](0030-fabrikt-kotlin-client-contract.md) | Fabrikt | WS-01 | Proposed — owner selection recorded |
| [0031](0031-pydantic-settings-core-configuration.md) | pydantic-settings | WS-01 | Proposed — owner selection recorded |
| [0032](0032-uuid-utils-identifier-generation.md) | uuid-utils | WS-01 | Proposed — owner selection recorded |
| [0033](0033-filelock-core-file-coordination.md) | filelock | WS-01 | Proposed — owner selection recorded |
| [0034](0034-taskito-workflow-task-scheduling.md) | taskito | WS-04 | Proposed — owner selection recorded |
| [0035](0035-tenacity-bounded-retries.md) | Tenacity | WS-04 | Proposed — owner selection recorded |
| [0036](0036-python-keyring-secret-storage.md) | Python keyring | WS-06 | Proposed — owner selection recorded |
| [0037](0037-tauri-secure-store-plugin.md) | tauri-plugin-secure-store | WS-06 | Proposed — owner selection recorded |
| [0038](0038-qrcode-enrollment-presentation.md) | qrcode / qrcode.react | WS-07 | Proposed — owner selection recorded |
| [0039](0039-kotlinx-datetime-bridge-time-contract.md) | kotlinx-datetime | WS-07 | Proposed — owner selection recorded |
| [0040](0040-alembic-schema-migration-management.md) | Alembic | WS-08 | Proposed — owner selection recorded |
| [0041](0041-platformdirs-core-path-resolution.md) | platformdirs | WS-08 | Proposed — owner selection recorded |
| [0042](0042-theme-profile-boundary.md) | Theme Profile Boundary (GLF-CAN-130) | WS-09 | Proposed — owner selection recorded |
| [0043](0043-semantic-status-projection.md) | Semantic Status Projection (GLF-CAN-131) | WS-09 | Proposed — owner selection recorded |
| [0044](0044-operation-lifecycle-presentation-adapter.md) | Operation Lifecycle Presentation Adapter (GLF-CAN-132) | WS-09 | Proposed — owner selection recorded |
| [0045](0045-approval-to-core-binding-contract.md) | Approval-to-Core Binding Contract (GLF-CAN-133) | WS-09 | Proposed — owner selection recorded |
| [0046](0046-cross-platform-token-binding-contract.md) | Cross-platform Token Binding Contract (GLF-CAN-134) | WS-09 | Proposed — owner selection recorded |
| [0047](0047-accessibility-evidence-matrix.md) | Accessibility Evidence Matrix (GLF-CAN-135) | WS-09 | Proposed — owner selection recorded |
| [0048](0048-error-recovery-presentation-contract.md) | Error & Recovery Presentation Contract (GLF-CAN-136) | WS-09 | Proposed — owner selection recorded |
| [0049](0049-localization-dynamic-layout-contract.md) | Localization & Dynamic Layout Contract (GLF-CAN-137) | WS-09 | Proposed — owner selection recorded |
| [0050](0050-rust-tracing-subscriber-instrumentation.md) | tracing + tracing-subscriber | WS-11 | Proposed — owner selection recorded |
| [0051](0051-kermit-kotlin-logging.md) | Kermit | WS-11 | Proposed — owner selection recorded |

Existing controlling drafts also record owner selections for pyhpke (GLF-BLK-032), OkHttp CertificatePinner (GLF-BLK-020), restic (GLF-BLK-047), Bouncy Castle (GLF-BLK-048), OpenTelemetry SDK + structlog (GLF-BLK-045), SQLite FTS5 (GLF-BLK-046) and MCP Python SDK (GLF-BLK-044). Podman deployment selection is tracked in the GLF-BLK-043 draft and its separate PR.
