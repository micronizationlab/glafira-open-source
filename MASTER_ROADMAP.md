# Master Roadmap

**Status:** owner-approved Stage 1 / v0.1 delivery sequence. No calendar dates or delivery commitments are implied.

> **Current topology:** ADR-0010–ADR-0016 supersede earlier server-hosted Stage 1 proposals. Stage 1 is Windows Server Desktop + separate Python Core Lite + SQLite, with Android as an authenticated client. Full Mother Core/PostgreSQL is Stage 2. Any retained historical section or reference that describes server-hosted Mother/PostgreSQL/Ollama as a Stage 1 dependency is superseded.

**Normative sources:** [ADR index](docs/architecture/adr/README.md), [ADR-0010](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0015 — Stage 2 migration boundary](docs/architecture/adr/0015-temporary-component-policy.md) and [Product Topology](docs/architecture/PRODUCT_TOPOLOGY.md).

## Current owner-approved delivery sequence

1. **Stage 1 — local Windows + Android integration test build.** Windows Server Desktop (Tauri 2 + React/TypeScript) hosts the separate Python 3.12/FastAPI Core Lite process. Core Lite owns the SQLite database and is the sole shared-data authority. Android is an authenticated client with device-local state and a bounded durable outbox. No separate server, rented infrastructure, PostgreSQL, Redis/Valkey, Docker, Ollama or LLM is required.
2. **Stage 2 — full Mother Core migration.** Replace temporary Core Lite persistence, local identity and transport adapters with full Mother Core, PostgreSQL and central identity. Redis/Valkey may be used only for ephemeral coordination. Approved server model/runtime profiles are added behind the Model Router after capacity, provenance and license gates.
3. **Later product expansion.** Deliver the ordinary GLAFIRA Desktop profile and additional platform capabilities only after the Stage 1 client boundaries and migration contracts are stable. iOS and voice remain later/frozen scope.
4. **RRS / WS13–WS16.** Remain out of scope until GLAFIRA v1.0 acceptance and explicit owner-approved scope reopening.

## Stage 1 implementation sequence

Work is split into independent tasks. A task may proceed in parallel only when its allowed paths are disjoint and it does not depend on an unmerged contract, schema, generated client or prerequisite implementation.

1. **Windows Core Lite foundation**
   - Python 3.12 / FastAPI process starts independently from Tauri.
   - SQLite is created/migrated transactionally and accessed only by Core Lite.
   - Health/readiness, durable task/operation storage, process shutdown and restart behavior are verified.
   - Core Lite remains deterministic with no model or external service.

2. **Windows Server Desktop lifecycle and owner access**
   - Tauri supervises the packaged Core Lite process with bounded diagnostics and safe shutdown.
   - First-run owner setup, login, session status, logout and recovery use the protected native credential boundary.
   - The renderer never receives raw bearer tokens, bootstrap secrets or private keys.
   - A failed/ambiguous auth operation keeps the workspace locked until its outcome is reconciled.

3. **Android device-local foundation**
   - Native Kotlin app preserves device-local settings and owner-only credential material using platform protection.
   - Android remains a client, not a second shared business Core.
   - Local inference is optional, disabled by default and not a prerequisite for startup, pairing or sync.

4. **Authenticated Android ↔ Core Lite Bridge**
   - Owner-initiated QR pairing, Ed25519 proof of possession, TLS and certificate/key pinning.
   - Scoped short-lived sessions, permission checks, revocation and bounded request admission.
   - LAN exposure remains disabled until the complete ADR-0013 boundary is implemented and verified.

5. **Offline operation outbox and reconciliation**
   - Versioned durable operation envelopes with stable operation IDs and idempotency keys.
   - Approved aggregate Android outbox budget of 1 MiB, explicit queue-full behavior and durable visible quarantine.
   - Core Lite commits domain changes and durable receipts atomically before ACK.
   - Lost/unknown ACK is resolved by querying the same idempotency key; retries never create a new side effect.
   - Tombstones prevent stale deletion resurrection; cursor-floor rejection triggers atomic full resynchronization.
   - Initial retry/idempotency horizon is 90 days; expired uncertain operations are reconciled, never automatically replayed.

6. **Stage 1 Model Router boundary**
   - Core Lite runs with zero LLM adapters.
   - Optional local llama.cpp inference is separately approved and resource-bounded; no automatic download or silent cloud fallback.
   - Server Qwen/Ollama models are Stage 2 capabilities.

7. **Backup, restore and release evidence**
   - Synchronization and backup remain separate systems.
   - Backup manifests, integrity verification, encryption/key lifecycle and restore drills are required before real user data.
   - Initial recovery objectives are RPO ≤24 hours and RTO ≤8 hours; these are targets, not guarantees until measured by restore drills.
   - Verify packaged Windows installation and Android build evidence on the supported target environments.

## Stage 1 acceptance gates

Stage 1 is not accepted merely because the individual components build. The integrated test build must demonstrate:

- Core Lite starts and recovers on the Windows host without a separate server or paid infrastructure.
- Core Lite is the only shared-data authority; the renderer and Android cannot bypass it or write its SQLite database directly.
- Owner setup/login/recovery remain fail-closed and secrets never enter WebView, logs, prompts or operation payloads.
- Android pairing authenticates the device and transport; LAN discovery alone never grants trust.
- An eligible Android operation is committed exactly once, even with duplicate delivery, lost response, process restart or reconnect.
- Android retains an operation until its own durable ACK or durable terminal quarantine state is verified.
- Device/session revocation and permission changes are rechecked when queued operations are applied.
- Android local functions remain available during Windows/Core Lite outage without claiming shared work completed.
- Backup/restore evidence demonstrates integrity and measured recovery behavior.
- CI validates the changed component scopes without weakening required checks for affected components.

## Stage 2 migration boundary

Stage 2 replaces adapters, not domain semantics:

- SQLite → PostgreSQL for shared authoritative records.
- Local owner/device identity → central Mother identity.
- Local Bridge transport → the full Mother API/Bridge deployment boundary.
- Preserve operation IDs, idempotency outcomes, receipts, tombstones, cursors, audit provenance and conflict semantics.
- Redis/Valkey remains optional ephemeral coordination only; it never becomes durable source of truth.
- Tauri remains a client shell; no second business Core is introduced in Rust or React.

Stage 2 does not begin by importing every future workstream. It follows a measured migration plan and separate owner-approved ADRs for infrastructure, model/runtime, isolation and operations.

## Product and scope freeze

- Stage 1 user-facing applications: GLAFIRA Android and GLAFIRA Server Desktop.
- GLAFIRA Mother Core is the Stage 2 successor runtime, not a Stage 1 server dependency.
- Mother Console administration functions are integrated into Server Desktop; no separate Stage 1 Console app is shipped.
- GLAFIRA Agent remains subordinate and conditional on identity, sandbox, resource, revocation and lifecycle gates.
- iOS, voice and other post-v0.1 features remain deferred until their separate acceptance gates.
- **WS13–WS16 / RRS remain frozen until v1.0.** Archived specifications are historical references, not authorization to implement legal, commercial, OSINT, distributed-workforce or token-economy features.

## Governance and verification

- One PR contains exactly one independent task and is based directly on current `main`.
- No stacked/dependent PRs. If a task depends on an unmerged contract or implementation, wait for that prerequisite to merge.
- Coding workers may write code only in GLAFIRA-assigned branches and exact allowed paths. They do not test, review, analyze CI, create PRs or merge.
- GLAFIRA owns task decomposition, branch creation, verification, PR lifecycle and merge.
- Security, device trust, backup keys, contracts/breaking changes, production infrastructure, license changes and scope expansion retain their explicit owner approval gates.

## Historical material

Older roadmap passages describing Android + Mother Desktop with two local Cores, server-hosted Mother/PostgreSQL/Ollama as Stage 1, or a separate Stage 1 Mother Console are superseded by ADR-0010–ADR-0016. They must not be used as current implementation instructions.
