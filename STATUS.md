# GLAFIRA / РРС — Project Status Register

**Baseline:** owner-approved server-authoritative Mother Core topology; production implementation remains incomplete.
**Architecture baseline:** owner-accepted ADR-0010–ADR-0016, with ADR-0010/0011 controlling shared authority and Core Lite scope.
**Status snapshot:** 2026-12-18; reconciled against current repository evidence.
**Meaning:** Active = in Stage 1 delivery scope, not proof implementation is complete. Parked = retained backlog, no Stage 1 implementation. Frozen until v1.0 = explicitly excluded unless the owner changes scope.

## Architecture consistency status

**Current topology:** the server-hosted Mother Core is the sole authority for shared data, identity, permissions, task lifecycle and accepted operations; PostgreSQL is its authoritative persistence. Android and GLAFIRA Server Desktop are authenticated clients; Bridge/API is transport only. Windows Core Lite + SQLite is a development/test harness and is never a product authority or production fallback.

The current repository contains working harness code and client-side primitives, but this does not prove the production Mother Core/PostgreSQL runtime, server deployment, operational backup/restore or end-to-end client acceptance are complete. Documentation acceptance does not prove implementation or release readiness.

Normative sources: [ADR index](docs/architecture/adr/README.md), [ADR-0010 — authority](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0011 — Core Lite](docs/architecture/adr/0011-core-lite-profile.md), [ADR-0012 — offline sync](docs/architecture/adr/0012-offline-sync-protocol.md), [ADR-0013 — device trust](docs/architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router](docs/architecture/adr/0014-model-router-boundary.md), [ADR-0015 — Stage 2 migration](docs/architecture/adr/0015-temporary-component-policy.md) and [ADR-0016 — authentication cryptography](docs/architecture/adr/0016-stage1-owner-authentication-cryptography.md).

## Selected product architecture baseline

- **Server-hosted Mother Core:** Python 3.12 / FastAPI modular monolith; sole authority for shared domain logic, owner/device/session identity, permissions, durable tasks/operations, receipts and audit. PostgreSQL is authoritative persistence. Production runtime/deployment integration remains incomplete unless evidenced below.
- **GLAFIRA Server Desktop:** Tauri 2 + React/TypeScript authenticated Windows client. It does not host or supervise the product Mother Core. Current CoreSupervisor functionality is retained for the separate Core Lite development/test harness only.
- **GLAFIRA Android:** native Kotlin authenticated client. It owns explicitly device-local data, owner-only credential material, local settings/private notes/drafts and a bounded durable outbox. It never becomes a second shared Core.
- **Bridge/API:** authenticated transport between clients and Mother Core; it grants no identity, permission or authority. Existing Bridge and TLS code in the repository must be distinguished between harness/client primitives and production server deployment.
- **Windows Core Lite:** Python 3.12/FastAPI + SQLite development/test harness only. Its local owner/device registry, task APIs, local model adapter, packaging, backup and supervisor are not production authority or fallback.
- **Model policy:** Model Router is mandatory; zero LLM adapters is a valid default. Optional local/server model adapters require separate resource, license and policy approval; no silent cloud fallback.
- **Persistence:** PostgreSQL is required for product shared state. Client SQLite is restricted to permitted cache/drafts/outbox. Core Lite SQLite is disposable harness data only. Redis/Valkey may provide ephemeral coordination only.
- **Frozen scope:** iOS, voice, RRS and WS13–WS16 remain outside active scope until v1.0 and explicit reopening.

## Implementation evidence

See [docs/IMPLEMENTATION_REGISTER.md](docs/IMPLEMENTATION_REGISTER.md) for the detailed distinction between implemented code, scaffolds, specifications and missing product functions. The current evidence is summarized below; successful CI does not substitute for owner-machine acceptance.

| Area | Verified implementation | Still missing / not proven |
|---|---|---|
| Core Lite harness runtime | Python 3.12/FastAPI process, SQLite migrations, health/readiness and Windows process tests | Production server-hosted Mother Core/PostgreSQL runtime, deployment and operational acceptance |
| Durable task/operation foundation | SQLite-backed task/effect persistence, operation IDs/idempotency, receipts, quarantine and tombstones in the Core Lite harness; Android Bridge submit/receipt lookup, bounded retry, verified durable ACK, incremental cursor/tombstone reconciliation and paged full-resynchronization client primitives | Production Mother Core/PostgreSQL journal and server-authoritative Bridge intake; full dispatcher/agent executor; emulator and physical-device end-to-end acceptance |
| Windows packaging | Packaged Core Lite development/test harness executable and Server Desktop NSIS/MSI build in Windows CI | Production Server Desktop client release path, physical owner-PC installation, upgrade and recovery acceptance |
| Tauri harness supervision | Starts the packaged Core Lite test harness, verifies readiness, bounded diagnostics, safe shutdown/reap and test-only lifecycle controls (PR #272) | Production Server Desktop is an authenticated client, not a Core Lite host; production client lifecycle, updater rollback and server recovery acceptance remain unproven |
| Owner/device identity | Core Lite harness owner setup and Ed25519 claim/session tests; Android Keystore-backed Ed25519 identity, signed QR claim and proof-bound session client; Bridge certificate-management and Desktop settings primitives | Production Mother Core identity/session authority and server-side revocation integration; complete Android session renewal/revocation UX and physical-device acceptance; Owner TLS security inputs remain gated |
| Model Router | Provider-independent interface and deterministic Core Lite harness with zero adapters; optional local llama.cpp harness adapter | Production Mother Core Model Router runtime and validated product inference flow; no adapter is mandatory |
| Android client and local sync primitives | Kotlin shell with device-local private-notes MVP; bounded SQLite outbox; Bridge submit/receipt lookup, bounded retry, persisted JobScheduler execution, verified durable ACK, Keystore identity, signed QR claim, incremental cursor/tombstone reconciliation and paged full-resync client consumption | Production Mother Core connectivity and end-to-end server-authoritative operation acceptance; full product UI, owner-facing session renewal/revocation lifecycle and pinned-emulator/physical-device acceptance |
| CI and governance | Scope-aware Fast/Full CI, architecture/policy checks, DCO and code-only worker task entrypoint | Physical-device test evidence and complete end-to-end product acceptance |
| Core Lite harness backup/recovery | AES-256-GCM encrypted archives; Windows CurrentUser DPAPI-protected recovery-key store with rotation; scheduled local harness backups, integrity verification and isolated restore-generation staging | Production Mother Core/PostgreSQL backup, server restore drill, retention and operational recovery; RPO/RTO remain targets, not demonstrated guarantees |

## Workstream register

| WS | Status | Responsible | Current task / next deliverable | Blockers |
|---|---|---|---|---|
| WS00 Governance | Active | @micronizationlab; GLAFIRA coordinator | Maintain ADRs, AGENTS.md, STATUS, task contracts and scope; one independent task per PR | Keep status synchronized with main and evidence |
| WS01 AI Core | Active | @micronizationlab; GLAFIRA coordinator | Implement server-hosted Mother Core domain/API and PostgreSQL authority; keep Core Lite as isolated harness | Production server runtime, deployment and client-facing contracts |
| WS02 AI Engines | Active boundary only | @micronizationlab; GLAFIRA coordinator | Keep Model Router deterministic with zero adapters; optional local adapter only after approval | No validated model adapter; device resource/license gates |
| WS03 Memory & Knowledge | Active | @micronizationlab; GLAFIRA coordinator | Implement shared memory and knowledge boundaries in Mother Core/PostgreSQL; keep device-local data on clients | Production memory/knowledge flow, retention and deletion/restore evidence |
| WS04 Workflow & Task Management | Active | @micronizationlab; GLAFIRA coordinator | Implement server-owned durable task/operation lifecycle, retries, cancellation and receipts; use Core Lite only for tests | Production dispatcher/executor and end-to-end client workflow |
| WS05 Integration Hub | Active — one scenario | @micronizationlab; GLAFIRA coordinator | Maintain CI policy enforcement and typed integration boundaries | Verify each affected SHA; no bot review/test authority |
| WS06 Identity & Security | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Complete Android session lifecycle, scoped authorization and end-to-end revocation/reconnect checks | Pairing claim client and protected identity exist; session lifecycle and physical-device verification remain incomplete |
| WS07 Device Bridge & Network | Active minimal | @micronizationlab; GLAFIRA coordinator | Verify the implemented Android incremental cursor/tombstone reconciliation, paged full-resync consumption and operation-delivery/receipt-ACK path on the pinned emulator and physical device | Core task/project intake, Android signed pairing, operation submission, bounded retry, receipt lookup, durable ACK and Android pull reconciliation code exist; physical-device end-to-end acceptance remains outstanding |
| WS08 Data & Backup | Mandatory pre-production gate | @micronizationlab; GLAFIRA coordinator | Complete clean-environment Windows owner-PC restore drill and production updater/supervisor rollback integration; measure RPO/RTO | AES-256-GCM backups, DPAPI-protected recovery-key lifecycle/rotation, automatic local scheduling, storage/retention governance and isolated restore-generation staging are implemented; owner-PC restore drill and measured RPO/RTO remain outstanding |
| WS09 Client Applications & UI | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Expand Android local notes/pairing into complete user journeys and connect shared project/task flows; validate the merged Server Desktop Bridge settings UX on the Windows owner PC | Private-notes MVP, pairing claim flow and owner-facing Bridge TLS settings UI (PR #452) exist; full product UI, Android session lifecycle and end-to-end shared sync remain incomplete |
| WS10 Voice & Multimodal | Parked | @micronizationlab | Preserve requirements for later | Outside Stage 1 |
| WS11 Observability & Quality | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Keep scope-aware CI and privacy-safe diagnostics; collect real device evidence when product flows exist | No physical-device thermal/battery/performance matrix |
| WS12 Deployment & Lifecycle | Active | @micronizationlab; GLAFIRA coordinator | Establish server deployment/operations and authenticated Server Desktop client release lifecycle; keep Core Lite packaging test-only | Production server install/upgrade/backup/restore and client updater rollback acceptance |
| WS13 External Kadrovik / OSINT | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS14 Internal Kadrovik / Workforce | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS15 Token Economy | Frozen until v1.0 | @micronizationlab | Research only | No implementation before explicit scope reopening |
| WS16 Kadrovik B2B Campaigns | Frozen until v1.0 | @micronizationlab | Research only | Depends on WS13–WS15 and separate legal/tenant/payment gates |

## Current coding-worker assignment

- **Execution status:** no external coding/test/fix runner is currently verified as executable through this repository connection. Published task contracts do not mean a bot has started work.
- **Current execution:** GLAFIRA coordinator performs implementation, independent verification, CI analysis and PR lifecycle directly. No bot is claimed as assigned or running.
- **Authority:** follows `AGENTS.md`; external bot comments are not work instructions or review gates.

## Product implementation order

1. Complete the server-hosted Mother Core authority and PostgreSQL persistence path, including identity, policy, durable operation journal, backup and restore evidence.
2. Complete Android as an authenticated client: device-local journeys, enrollment/session lifecycle, TLS/pinning under Owner security inputs, bounded outbox and end-to-end receipt reconciliation.
3. Complete GLAFIRA Server Desktop as an authenticated client and approved administration surface; do not make it a Core Lite host.
4. Verify client outage behavior: local functions remain available, shared mutations stay pending, and no client or Core Lite process becomes an alternate authority.
5. Run the full Android → authenticated Bridge/API → Mother Core → PostgreSQL commit/receipt → Android durable ACK workflow on pinned emulator and physical device; verify reconnect, lost-ACK and revocation cases.
6. Complete server deployment, encrypted backup/restore drills, operational recovery and measured RPO/RTO before making recovery guarantees.
7. Keep Core Lite packaging, SQLite migrations and Tauri supervision as test-harness tooling only.

## Acceptance gates

- **Core:** server-hosted Mother Core starts, connects to PostgreSQL, persists authoritative task/operation state and recovers after restart. Core Lite is test-only.
- **Authority:** only Mother Core commits shared state; Android/Server Desktop local cache/outbox never becomes shared authority; renderer cannot bypass Core.
- **Server Desktop:** authenticates to Mother Core and exposes only approved administration functions; it does not host the product Core.
- **Android:** native app launches, local state is protected, pairing uses owner approval and device proof; outbox retains each operation until durable ACK or durable quarantine.
- **Bridge:** authenticated TLS/pinning, QR replay/expiry, session expiry, scope denial, revocation and reauthorization on reconnect are tested before production client connectivity; Owner security inputs remain mandatory.
- **Offline:** device-local features continue during Mother Core outage; shared operations remain pending; duplicate/lost-ACK/reordered delivery produces no duplicate effects; Core Lite is never a fallback.
- **Backup:** production Mother Core/PostgreSQL encrypted backup, protected recovery-key lifecycle, server scheduling/retention and clean restore drills must be implemented and verified. Core Lite harness backup evidence is not production recovery evidence; RPO ≤24h and RTO ≤8h are reported only after measurement.
- **Model:** zero-adapter Core works; optional local inference is disabled by default; no silent cloud fallback.
- **CI:** affected Android APK, Core Lite build/unit tests, Desktop native build, security and contract checks remain required. Docs/governance-only changes do not trigger unrelated app builds.
- **Bot:** only code-writing workers may receive explicit task contracts; bots never test, review, analyze CI, create PRs or merge. GLAFIRA owns all verification and repository lifecycle.
- **Scope:** WS13–WS16 / RRS remain frozen until v1.0 and explicit owner-approved scope reopening.

**Last reconciled:** 2026-12-18 against owner-approved ADR-0010/0011, README and current implementation evidence. Core Lite and Windows supervision remain development/test-harness evidence; production Mother Core/PostgreSQL implementation and deployment are not claimed complete. Update this register when main, scope, task assignment or implementation evidence changes.
