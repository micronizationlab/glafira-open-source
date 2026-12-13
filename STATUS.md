# GLAFIRA / РРС — Project Status Register

**Baseline:** v0.1 / Stage 1 local integration test build.
**Architecture baseline:** owner-accepted ADR-0010–ADR-0016, 2026-12-06.
**Status snapshot:** 2026-12-13, `main` at `3945a25071f498cef692a051ec4e307d00706738`.
**Meaning:** Active = in Stage 1 delivery scope, not proof implementation is complete. Parked = retained backlog, no Stage 1 implementation. Frozen until v1.0 = explicitly excluded unless the owner changes scope.

## Architecture consistency status

**Current topology is reconciled with ADR-0010–ADR-0016.** Stage 1 is Windows Desktop + separate Python 3.12/FastAPI Core Lite + SQLite, with Android as an authenticated client. Core Lite is the sole Stage 1 shared-data authority. Stage 2 migrates shared persistence/identity/transport adapters to full Mother Core and PostgreSQL.

The older server-hosted Mother/PostgreSQL/Ollama Stage 1 wording in ADR-0007 and earlier summaries is historical and superseded where it conflicts with ADR-0010–ADR-0016. The owner-operated Windows computer is the Stage 1 host; a separate rented server is not required. Documentation acceptance does not prove implementation or release readiness.

Normative sources: [ADR index](docs/architecture/adr/README.md), [ADR-0010 — authority](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0011 — Core Lite](docs/architecture/adr/0011-core-lite-profile.md), [ADR-0012 — offline sync](docs/architecture/adr/0012-offline-sync-protocol.md), [ADR-0013 — device trust](docs/architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router](docs/architecture/adr/0014-model-router-boundary.md), [ADR-0015 — Stage 2 migration](docs/architecture/adr/0015-temporary-component-policy.md) and [ADR-0016 — authentication cryptography](docs/architecture/adr/0016-stage1-owner-authentication-cryptography.md).

## Selected Stage 1 baseline

- **Windows Desktop:** Tauri 2 + React/TypeScript UI shell; supervises the separate Core Lite process. The renderer is not a business authority.
- **Windows Core Lite:** Python 3.12 + FastAPI modular monolith; sole owner of the shared SQLite database, shared domain logic, policy checks, durable task/operation state and receipts.
- **Android:** native Kotlin authenticated client. It owns only explicitly device-local data, owner-only credential material, local settings/drafts and a bounded durable outbox. Android never becomes a second shared Core.
- **Bridge:** Core Lite contains owner-approved device claim/approval/revocation, Ed25519 proof-bound short-lived device sessions and an optional restricted TLS listener. The packaged Desktop supervisor forwards only explicit opt-in Bridge settings and coordinates controlled restart/readiness. Owner-controlled certificate provisioning/rotation/disable is implemented; managed private keys are protected at rest with Windows EFS. Core Lite validates and returns only the active certificate fingerprint and UTC validity interval (#438); Tauri forwards the validated non-secret metadata in PR #444. The owner-facing settings UI is implemented and merged in PR #452: it displays backend-confirmed listener states, bind endpoint and public certificate metadata; requires explicit owner confirmation for enable/rotation/disable; and uses the native Windows file picker so private-key material never enters React. Bridge remains disabled by default; Windows owner-PC operational acceptance is still pending. Android has Keystore-backed Ed25519 identity, a signed QR pairing-claim client, proof-bound session issuance and a scoped operation-delivery path with bounded retries and durable receipt reconciliation. Full owner-facing session renewal/revocation UX and Android cursor/tombstone reconciliation remain incomplete. Core Lite provides immutable, bounded, paginated full-resynchronization snapshots (PR #435); Android consumption is not yet integrated.
- **Stage 1 model policy:** Model Router is mandatory; zero LLM adapters is the default valid configuration. Optional local llama.cpp inference is disabled by default and requires separate resource/license approval. No Ollama, server model, cloud API or model download is a Stage 1 prerequisite.
- **Stage 1 persistence:** SQLite is the shared source of truth and is accessed only by Core Lite. PostgreSQL and Redis/Valkey are not Stage 1 dependencies.
- **Stage 2:** full Mother Core + PostgreSQL + central identity/Bridge. Redis/Valkey may be ephemeral coordination only. Ollama/Qwen server inference is Stage 2 and remains capacity/provenance/license gated.
- **Frozen scope:** iOS, voice, RRS and WS13–WS16 remain outside Stage 1.

## Implementation evidence

See [docs/IMPLEMENTATION_REGISTER.md](docs/IMPLEMENTATION_REGISTER.md) for the detailed distinction between implemented code, scaffolds, specifications and missing product functions. The current evidence is summarized below; successful CI does not substitute for owner-machine acceptance.

| Area | Verified implementation | Still missing / not proven |
|---|---|---|
| Core Lite runtime | Python 3.12/FastAPI process, SQLite migrations, health/readiness, Windows process tests | Full shared product domains and production acceptance |
| Durable task/operation foundation | SQLite-backed task/effect persistence, operation IDs/idempotency, receipts, quarantine and tombstones; owner-authorized Bridge intake for allowlisted shared projects/tasks; Android Bridge submit/receipt lookup, bounded retry and verified durable ACK | Full dispatcher/agent executor; Android incremental cursor/tombstone pull reconciliation and consumption of the paginated full-resynchronization protocol |
| Windows packaging | Packaged Core Lite executable and Server Desktop NSIS/MSI build in Windows CI | Physical owner-PC installation, upgrade and recovery acceptance |
| Tauri process supervision | Starts packaged Core Lite, verifies readiness, bounded diagnostics, safe shutdown/reap, protected local auth handoff, explicit opt-in Bridge configuration, controlled restart/readiness for certificate lifecycle and one bounded recovery attempt after unexpected Core Lite child exit (PR #272) | Graceful shutdown protocol, production updater rollback integration and clean-environment owner-PC recovery acceptance remain unproven |
| Owner/device identity | Local owner setup/login/recovery; Core-side Ed25519 claim verification, owner approval/revocation, proof-bound short-lived device sessions and signed renewal; Android Keystore-backed Ed25519 identity, signed QR claim and proof-bound session issuance; owner-controlled Bridge certificate lifecycle and Windows EFS key-at-rest protection; owner-facing Desktop Bridge TLS settings UI (PR #452) | Complete owner-facing Android session renewal/revocation UX and Windows owner-PC end-to-end acceptance |
| Model Router | Provider-independent interface; deterministic Core works with zero adapters | No Stage 1 inference adapter or validated inference flow |
| Android shell and local sync primitives | Kotlin shell with device-local private-notes MVP; bounded SQLite outbox restricted to allowlisted shared project/task operations; private notes excluded from sync; Bridge submit/receipt lookup, bounded retry, persisted JobScheduler execution and verified durable ACK; Keystore identity and signed QR claim | Full product UI, owner-facing session lifecycle, Android cursor/tombstone pull reconciliation and consumption of the paged full-resync protocol, plus physical-device acceptance |
| CI and governance | Scope-aware Fast/Full CI, architecture/policy checks, DCO and code-only worker task entrypoint | Physical-device test evidence and complete end-to-end product acceptance |
| Backup & recovery | AES-256-GCM encrypted archives; Windows CurrentUser DPAPI-protected recovery-key store with rotation; scheduled local backups with storage/retention governance; integrity-verified restore drill and isolated restore-generation staging | Production Desktop supervisor/updater generation switching and clean-environment owner-PC restore drill remain outstanding; RPO/RTO are targets, not demonstrated guarantees |

## Workstream register

| WS | Status | Responsible | Current task / next deliverable | Blockers |
|---|---|---|---|---|
| WS00 Governance | Active | @micronizationlab; GLAFIRA coordinator | Maintain ADRs, AGENTS.md, STATUS, task contracts and scope; one independent task per PR | Keep status synchronized with main and evidence |
| WS01 AI Core | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Continue Core Lite domain/API and durable operation foundation | Full domain coverage and client-facing contracts |
| WS02 AI Engines | Active boundary only | @micronizationlab; GLAFIRA coordinator | Keep Model Router deterministic with zero adapters; optional local adapter only after approval | No validated model adapter; device resource/license gates |
| WS03 Memory & Knowledge | Active minimal | @micronizationlab; GLAFIRA coordinator | Implement shared/local data boundaries and retention on Core Lite SQLite | Full memory/knowledge product flow and deletion/restore evidence |
| WS04 Workflow & Task Management | Active minimal | @micronizationlab; GLAFIRA coordinator | Extend durable SQLite task/operation lifecycle, retries, cancellation and receipts | Full dispatcher/executor and end-to-end client workflow |
| WS05 Integration Hub | Active — one scenario | @micronizationlab; GLAFIRA coordinator | Maintain CI policy enforcement and typed integration boundaries | Verify each affected SHA; no bot review/test authority |
| WS06 Identity & Security | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Complete Android session lifecycle, scoped authorization and end-to-end revocation/reconnect checks | Pairing claim client and protected identity exist; session lifecycle and physical-device verification remain incomplete |
| WS07 Device Bridge & Network | Active minimal | @micronizationlab; GLAFIRA coordinator | Complete Android incremental cursor/tombstone reconciliation and consumption of Core Lite's paged full-resync protocol (server API merged in PR #435); verify operation-delivery/receipt-ACK path on emulator and physical device | Core task/project intake, Android signed pairing, operation submission, bounded retry, receipt lookup and durable ACK code exist; Android cursor/tombstone pull integration and consumption of the paged full-resync protocol, plus physical-device end-to-end acceptance, remain outstanding; Core Lite snapshot transfer itself is implemented in PR #435 |
| WS08 Data & Backup | Mandatory pre-production gate | @micronizationlab; GLAFIRA coordinator | Complete clean-environment Windows owner-PC restore drill and production updater/supervisor rollback integration; measure RPO/RTO | AES-256-GCM backups, DPAPI-protected recovery-key lifecycle/rotation, automatic local scheduling, storage/retention governance and isolated restore-generation staging are implemented; owner-PC restore drill and measured RPO/RTO remain outstanding |
| WS09 Client Applications & UI | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Expand Android local notes/pairing into complete user journeys and connect shared project/task flows; validate the merged Server Desktop Bridge settings UX on the Windows owner PC | Private-notes MVP, pairing claim flow and owner-facing Bridge TLS settings UI (PR #452) exist; full product UI, Android session lifecycle and end-to-end shared sync remain incomplete |
| WS10 Voice & Multimodal | Parked | @micronizationlab | Preserve requirements for later | Outside Stage 1 |
| WS11 Observability & Quality | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Keep scope-aware CI and privacy-safe diagnostics; collect real device evidence when product flows exist | No physical-device thermal/battery/performance matrix |
| WS12 Deployment & Lifecycle | Active minimal — Windows Core Lite host | @micronizationlab; GLAFIRA coordinator | Maintain Core Lite packaging, Tauri supervision, install/upgrade/rollback and lifecycle | Owner-PC install and production updater transaction/rollback acceptance remain incomplete |
| WS13 External Kadrovik / OSINT | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS14 Internal Kadrovik / Workforce | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS15 Token Economy | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS16 Kadrovik B2B Campaigns | Frozen until v1.0 | @micronizationlab | Research only | Depends on WS13–WS15 and separate legal/tenant/payment gates |

## Current coding-worker assignment

- **Execution status:** no external coding/test/fix runner is currently verified as executable through this repository connection. Published task contracts do not mean a bot has started work.
- **Current execution:** GLAFIRA coordinator performs implementation, independent verification, CI analysis and PR lifecycle directly. No bot is claimed as assigned or running.
- **Authority:** follows `AGENTS.md`; external bot comments are not work instructions or review gates.

## Stage 1 delivery order

1. Finish Windows Core Lite + Server Desktop owner setup/login UX and local process lifecycle.
2. Extend the device-local private-notes MVP into the first complete Android local product journey without introducing a second shared authority.
3. Complete Android device-session renewal/revocation UX and physical pairing acceptance; Keystore identity, QR claim client and TLS pinning are already implemented.
4. Validate the merged owner-facing Desktop TLS settings UI on the Windows owner PC; preserve default-off listener behavior and loopback-only owner/admin routes.
5. Complete Android incremental cursor/tombstone reconciliation and consume Core Lite's immutable paged full-resync protocol (PR #435) around the implemented operation delivery/retry, receipt lookup and verified durable ACK path; preserve reauthorization and idempotency.
6. Run the first full shared end-to-end workflow on the pinned emulator and then Realme 8i: Android → authenticated Bridge → Core Lite → SQLite commit/receipt → Android durable ACK; verify reconnect, lost-ACK and revocation cases.
7. Complete the clean-environment Windows owner-PC restore drill and production updater generation-switch/rollback integration; measure RPO/RTO before making recovery guarantees.
8. Validate physical-device lifecycle and Windows owner-PC install/recovery.
9. Only after Stage 1 acceptance, plan Stage 2 Mother Core/PostgreSQL migration and server model activation.

## Acceptance gates

- **Core:** Core Lite starts, migrates SQLite, persists task/operation state, recovers after restart and runs without PostgreSQL/Redis/model/cloud services.
- **Authority:** only Core Lite commits shared state; Android local cache/outbox never becomes shared authority; renderer cannot bypass Core.
- **Desktop:** installer launches, Core supervisor confirms readiness, owner setup/login is fail-closed and credentials never reach WebView or logs.
- **Android:** native app launches, local state is protected, pairing uses owner approval and device proof; outbox retains each operation until durable ACK or durable quarantine.
- **Bridge:** TLS/pinning, QR replay/expiry, session expiry, scope denial, revocation and reauthorization on reconnect are tested before LAN listener activation.
- **Offline:** device-local features continue during Core outage; shared operations remain pending; duplicate/lost-ACK/reordered delivery produces no duplicate effects.
- **Backup:** encrypted archives, protected recovery-key rotation, local scheduling/storage governance and isolated restore-generation staging are implemented; owner-PC clean-environment drill and production updater rollback remain to be accepted. RPO ≤24h and RTO ≤8h are reported only after measurement.
- **Model:** zero-adapter Core works; optional local inference is disabled by default; no silent cloud fallback.
- **CI:** affected Android APK, Core Lite build/unit tests, Desktop native build, security and contract checks remain required. Docs/governance-only changes do not trigger unrelated app builds.
- **Bot:** only code-writing workers may receive explicit task contracts; bots never test, review, analyze CI, create PRs or merge. GLAFIRA owns all verification and repository lifecycle.
- **Scope:** WS13–WS16 / RRS remain frozen until v1.0 and explicit owner-approved scope reopening.

**Last reconciled:** 2026-12-13 against `main` base `3945a25071f498cef692a051ec4e307d00706738`. PR #452 merged the owner-facing Bridge TLS settings UI; implementation is recorded separately from pending owner-PC operational acceptance. Update this register when main, scope, task assignment or implementation evidence changes.
