# GLAFIRA / РРС — Project Status Register

**Baseline:** v0.1 / Stage 1 local integration test build.
**Architecture baseline:** owner-accepted ADR-0010–ADR-0016, 2026-12-06.
**Status snapshot:** 2026-12-11, `main` at `2451eba21be65d5f8e3d7cc20324988822f1cfa6`.
**Meaning:** Active = in Stage 1 delivery scope, not proof implementation is complete. Parked = retained backlog, no Stage 1 implementation. Frozen until v1.0 = explicitly excluded unless the owner changes scope.

## Architecture consistency status

**Current topology is reconciled with ADR-0010–ADR-0016.** Stage 1 is Windows Server Desktop + separate Python 3.12/FastAPI Core Lite + SQLite, with Android as an authenticated client. Core Lite is the sole Stage 1 shared-data authority. Stage 2 migrates shared persistence/identity/transport adapters to full Mother Core and PostgreSQL.

The older server-hosted Mother/PostgreSQL/Ollama Stage 1 wording in ADR-0007 and earlier summaries is historical and superseded where it conflicts with ADR-0010–ADR-0016. The owner-operated Windows computer is the Stage 1 host; a separate rented server is not required. Documentation acceptance does not prove implementation or release readiness.

Normative sources: [ADR index](docs/architecture/adr/README.md), [ADR-0010 — authority](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0011 — Core Lite](docs/architecture/adr/0011-core-lite-profile.md), [ADR-0012 — offline sync](docs/architecture/adr/0012-offline-sync-protocol.md), [ADR-0013 — device trust](docs/architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router](docs/architecture/adr/0014-model-router-boundary.md), [ADR-0015 — Stage 2 migration](docs/architecture/adr/0015-temporary-component-policy.md) and [ADR-0016 — authentication cryptography](docs/architecture/adr/0016-stage1-owner-authentication-cryptography.md).

## Selected Stage 1 baseline

- **Windows Server Desktop:** Tauri 2 + React/TypeScript UI shell; supervises the separate Core Lite process. The renderer is not a business authority.
- **Windows Core Lite:** Python 3.12 + FastAPI modular monolith; sole owner of the shared SQLite database, shared domain logic, policy checks, durable task/operation state and receipts.
- **Android:** native Kotlin authenticated client. It owns only explicitly device-local data, owner-only credential material, local settings/drafts and a bounded durable outbox. Android never becomes a second shared Core.
- **Bridge:** Core Lite contains owner-approved device claim/approval/revocation, Ed25519 proof-bound short-lived device sessions and an optional restricted TLS listener. The packaged Desktop supervisor forwards only explicit opt-in Bridge settings and coordinates controlled restart/readiness. Owner-controlled certificate provisioning/rotation/disable is implemented; managed private keys are protected at rest with Windows EFS. Bridge remains disabled by default. Android has Keystore-backed Ed25519 identity and a signed QR pairing-claim client, but full device-session lifecycle and network operation delivery/ACK/retry remain incomplete.
- **Stage 1 model policy:** Model Router is mandatory; zero LLM adapters is the default valid configuration. Optional local llama.cpp inference is disabled by default and requires separate resource/license approval. No Ollama, server model, cloud API or model download is a Stage 1 prerequisite.
- **Stage 1 persistence:** SQLite is the shared source of truth and is accessed only by Core Lite. PostgreSQL and Redis/Valkey are not Stage 1 dependencies.
- **Stage 2:** full Mother Core + PostgreSQL + central identity/Bridge. Redis/Valkey may be ephemeral coordination only. Ollama/Qwen server inference is Stage 2 and remains capacity/provenance/license gated.
- **Frozen scope:** iOS, voice, RRS and WS13–WS16 remain outside Stage 1.

## Implementation evidence

See [docs/IMPLEMENTATION_REGISTER.md](docs/IMPLEMENTATION_REGISTER.md) for the detailed distinction between implemented code, scaffolds, specifications and missing product functions. The current evidence is summarized below; successful CI does not substitute for owner-machine acceptance.

| Area | Verified implementation | Still missing / not proven |
|---|---|---|
| Core Lite runtime | Python 3.12/FastAPI process, SQLite migrations, health/readiness, Windows process tests | Full shared product domains and production acceptance |
| Durable task/operation foundation | SQLite-backed task/effect persistence, operation IDs/idempotency, receipts, quarantine and tombstones; owner-authorized Bridge intake for allowlisted shared projects/tasks | Full dispatcher/agent executor and Android network delivery/ACK/retry/cursor reconciliation |
| Windows packaging | Packaged Core Lite executable and Server Desktop NSIS/MSI build in Windows CI | Physical owner-PC installation, upgrade and recovery acceptance |
| Tauri process supervision | Starts packaged Core Lite, verifies readiness, bounded diagnostics, safe shutdown/reap, protected local auth handoff, explicit opt-in Bridge configuration and controlled restart/readiness for certificate lifecycle | Crash watchdog/restart policy, graceful shutdown protocol, updater rollback and complete backup/restore remain unproven |
| Owner/device identity | Local owner setup/login/recovery; Core-side Ed25519 claim verification, owner approval/revocation, proof-bound short-lived device sessions and signed renewal; Android Keystore-backed Ed25519 identity and signed QR pairing-claim client; owner-controlled Bridge certificate lifecycle and Windows EFS key-at-rest protection | Android session renewal/revocation UX, owner-facing Bridge configuration UI and owner-PC end-to-end acceptance |
| Model Router | Provider-independent interface; deterministic Core works with zero adapters | No Stage 1 inference adapter or validated inference flow |
| Android shell and local sync primitives | Kotlin shell with device-local private-notes MVP; durable bounded SQLite outbox restricted to allowlisted shared project/task operations; private notes are explicitly excluded from sync; Keystore-backed Ed25519 identity and signed QR pairing-claim client; reproducible debug + AndroidTest APK assembly | Full product UI, session lifecycle, Android network delivery, automatic retry, verified durable ACK/status lookup, cursor/tombstone reconciliation, full resync and physical-device acceptance |
| CI and governance | Scope-aware Fast/Full CI, architecture/policy checks, DCO and code-only worker task entrypoint | Physical-device test evidence and complete end-to-end product acceptance |
| Backup & recovery | Core Lite SQLite snapshot/restore-to-new-path primitive, integrity checks, atomic no-overwrite publication, SHA-256 metadata and non-destructive retention planner | Backup encryption/recovery-key lifecycle, automatic scheduling/storage integration, supervisor coordination and completed owner-PC restore drill remain missing; RPO/RTO are targets, not demonstrated guarantees |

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
| WS07 Device Bridge & Network | Active minimal | @micronizationlab; GLAFIRA coordinator | Integrate Android delivery/retry/verified ACK and cursor/tombstone reconciliation over the existing restricted Bridge | Packaged opt-in Bridge configuration, owner-controlled TLS certificate lifecycle, Android signed pairing client and Core task/project operation intake exist; end-to-end sync remains absent |
| WS08 Data & Backup | Mandatory pre-production gate | @micronizationlab; GLAFIRA coordinator | Add encrypted owner-controlled backup/key lifecycle, automatic schedule/storage integration and supervised restore/rollback drill | Snapshot and non-destructive retention-planning primitives exist; encryption, key lifecycle, scheduling and measured restore drill remain missing; RPO ≤24h / RTO ≤8h remain targets |
| WS09 Client Applications & UI | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Expand Android local notes/pairing into complete user journeys and connect shared project/task flows; complete Server Desktop administration UX | Private-notes MVP and pairing claim flow exist; full product UI, session lifecycle and end-to-end shared sync remain incomplete |
| WS10 Voice & Multimodal | Parked | @micronizationlab | Preserve requirements for later | Outside Stage 1 |
| WS11 Observability & Quality | Active Stage 1 | @micronizationlab; GLAFIRA coordinator | Keep scope-aware CI and privacy-safe diagnostics; collect real device evidence when product flows exist | No physical-device thermal/battery/performance matrix |
| WS12 Deployment & Lifecycle | Active minimal — Windows Core Lite host | @micronizationlab; GLAFIRA coordinator | Maintain Core Lite packaging, Tauri supervision, install/upgrade/rollback and lifecycle | Owner-PC install and updater backup/restore acceptance remain incomplete |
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
4. Add owner-facing Desktop TLS settings UI for the existing owner-controlled certificate lifecycle; preserve default-off listener behavior and loopback-only owner/admin routes.
5. Integrate the existing bounded durable Android outbox with the Core task/project Bridge API: transport delivery/retry, verified durable receipt/ACK, status lookup and reauthorization; tombstones, cursor reconciliation and full resync remain outstanding.
6. Integrate and verify the first shared end-to-end workflow: Android → authenticated Bridge → Core Lite → SQLite commit/receipt → Android ACK.
7. Add encrypted backup/recovery-key lifecycle, automatic scheduling/storage integration and complete supervised backup/restore and updater rollback drills before real user data or release claims.
8. Validate physical-device lifecycle and Windows owner-PC install/recovery.
9. Only after Stage 1 acceptance, plan Stage 2 Mother Core/PostgreSQL migration and server model activation.

## Acceptance gates

- **Core:** Core Lite starts, migrates SQLite, persists task/operation state, recovers after restart and runs without PostgreSQL/Redis/model/cloud services.
- **Authority:** only Core Lite commits shared state; Android local cache/outbox never becomes shared authority; renderer cannot bypass Core.
- **Desktop:** installer launches, Core supervisor confirms readiness, owner setup/login is fail-closed and credentials never reach WebView or logs.
- **Android:** native app launches, local state is protected, pairing uses owner approval and device proof; outbox retains each operation until durable ACK or durable quarantine.
- **Bridge:** TLS/pinning, QR replay/expiry, session expiry, scope denial, revocation and reauthorization on reconnect are tested before LAN listener activation.
- **Offline:** device-local features continue during Core outage; shared operations remain pending; duplicate/lost-ACK/reordered delivery produces no duplicate effects.
- **Backup:** restore drill verifies integrity; RPO ≤24h and RTO ≤8h are reported only after measured results.
- **Model:** zero-adapter Core works; optional local inference is disabled by default; no silent cloud fallback.
- **CI:** affected Android APK, Core Lite build/unit tests, Desktop native build, security and contract checks remain required. Docs/governance-only changes do not trigger unrelated app builds.
- **Bot:** only code-writing workers may receive explicit task contracts; bots never test, review, analyze CI, create PRs or merge. GLAFIRA owns all verification and repository lifecycle.
- **Scope:** WS13–WS16 / RRS remain frozen until v1.0 and explicit owner-approved scope reopening.

**Last reconciled:** 2026-12-11. Update this register when main, scope, task assignment or implementation evidence changes.
