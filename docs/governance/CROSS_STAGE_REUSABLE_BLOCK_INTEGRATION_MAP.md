# Cross-stage Reusable Block Integration Map

**Owner direction recorded:** 2026-12-15  
**Purpose:** evaluate and integrate reusable GLAFIRA building blocks across the entire product portfolio in parallel, without waiting for the currently shipping stage to finish before discovery, compatibility work, contracts, or isolated proofs of concept begin.

This document is an execution index, not a blanket approval to ship every candidate. It does not silently change an ADR, product authority boundary, legal permission, data classification, or release gate. A block can be researched, specified, prototyped, and made integration-ready now while its production activation remains gated by the applicable product/security/legal decision. No candidate is accepted merely because it appears below.

## 1. Operating rule

1. **Search and reuse first.** Inspect the repository and upstream projects before writing an equivalent subsystem.
2. **Run workstreams in parallel.** Stage labels control production rollout and dependencies, not whether we can evaluate a reusable block, define its adapter contract, build a non-production proof of concept, or prepare migration paths.
3. **Do not bundle unrelated changes.** Every implementation PR is one independent deliverable, based directly on current `main`; no stacked/dependent PRs.
4. **Do not create test-only or error-only PRs.** A defect is fixed in the same substantive feature task where it is found, or handled as a narrowly scoped maintenance action only when separately authorized by repository policy.
5. **No blind dependency imports.** Exact upstream, version/commit, direct and transitive licenses, maintenance, security, platforms, resource use, data egress, and exit path must be recorded before runtime adoption.
6. **Adapters before lock-in.** Reusable engines sit behind GLAFIRA-owned typed interfaces. Core authorization remains authoritative; protocol compatibility (including MCP) never grants permission.
7. **No silent authority or cloud fallback.** Offline client state is not Mother/Core authority. External model/provider egress remains explicitly approved and policy-controlled.
8. **Keep frozen product functions gated.** Cross-stage research and reusable infrastructure work may proceed; production collection, payments, workforce execution, token circulation, or other regulated/high-abuse functions require their own lawful-purpose, security, economic and owner gates.

## 2. Portfolio-wide block register

| Workstream | Reusable blocks to evaluate and integrate | GLAFIRA-owned boundary / integration output | Priority |
|---|---|---|---|
| 00 Governance, OSS and release | ADR lifecycle; component/license/SBOM ledger; provenance; Renovate; GitHub Actions reusable workflow kit; signed artifacts/Cosign; DCO and one-task PR controls | One authoritative component registry, exact-version/license evidence, provenance and release attestations. Keep external review bots out of the work queue. | P0 |
| 01 AI Core and agents | Typed agent/tool contracts; durable task state; planner/executor separation; policy evaluation; result verification; cancellation/checkpoint/recovery; optional LangGraph/Semantic Kernel/Agno/Koog comparisons | GLAFIRA Core owns identity, permissions, task state, approvals and audit. Frameworks may orchestrate but cannot become authority. | P0/P1 |
| 02 Model engines and routing | llama.cpp adapter; optional Ollama adapter only where explicitly selected; LiteLLM as a possible server-side proxy, not mobile sidecar; normalized streaming/tool-call adapters; model capability/resource registry | Mandatory Model Router interface with zero providers as valid configuration; no implicit cloud fallback; model weights and runtime licenses tracked separately. | P0/P1 |
| 03 Memory and knowledge | Owner memory/version history; FTS5; sqlite-vec and LanceDB comparative POC; ingestion/parsing; permission-aware retrieval; citation/provenance; optional Qdrant/pgvector only when measured | Core-owned memory authority, retention/purge/rollback, ACL-filtered retrieval and source citations. No vector DB until a measured need exists. | P0/P1 |
| 04 Workflow and task execution | Durable workflow engine comparison (Temporal, lightweight in-process orchestration); bounded retries; scheduler; event triggers; idempotent effects; compensation; task trace and cancellation | Reuse existing Core task/effect journal and state machine first; no duplicate broker or workflow engine without proof it fills a real gap. | P0 |
| 05 Integration Hub and plugins | MCP SDK adapters; FastMCP comparison; typed REST/WebSocket; plugin manifest, registry, versioning, install/disable/update; email/calendar/files/business connectors | Core validates identity, exact arguments, target resources, scopes, consent and approval on every side effect. MCP is transport/protocol only. | P1 |
| 06 Identity, security and key management | Argon2id; Ed25519; platform vaults (Android Keystore, Windows DPAPI/CNG, Apple Keychain if reopened); envelope encryption; key rotation/recovery; OPA/Casbin policy comparison; OpenBao only if a real server secret boundary requires it | Existing owner/device/session/permission/operation chain remains authoritative. No custom cryptography, covert hardware fingerprinting, or shared vault by implication. | P0 |
| 07 Bridge, sync and network | Existing operation journal/outbox/ACK/tombstone contracts; compare SyncForge/Syncular only against measured semantics; WebRTC/libp2p/Headscale for later remote links; Syncthing only as a separately evaluated file-sync adapter | Authenticated versioned Bridge; idempotency, receipts, cursor/tombstones, revocation rechecks, consent and bounded retries. No client authority failover. | P0 |
| 08 Data, files, backup and recovery | SQLite/PostgreSQL adapters; Restic/Kopia/Borg comparison; backup manifests, encryption, integrity verification, restore drills, provider adapters and retention policy | Backup is distinct from sync. Reuse existing backup/restore contract; prove restore, not merely successful archive creation. | P0 |
| 09 Android, Windows Desktop, Agent and design system | Android Compose/Material 3; Tauri 2/React/Radix/shadcn; Tauri window-state plugin; Lucide/Tabler/Phosphor; Inter/JetBrains Mono; Style Dictionary; Vico/Recharts/Chart.js; TanStack Table; accessibility and semantic UI components | Preserve native lifecycle/accessibility and existing design tokens. Shared UI packages are optional; do not introduce a second UI stack without a comparative POC. Agent remains separately permissioned and sandboxed. | P0/P1 |
| 10 Voice and multimodal | Separate STT/TTS adapters; whisper.cpp and sherpa-onnx comparison; Piper lineage/license verification; OCR/document extraction; image/audio capability routing; asset integrity/download lifecycle | Voice engines and model/voice assets have separate license/provenance checks. Microphone/background listening stays opt-in and outside the current release gate. | P2 |
| 11 Observability and quality | OpenTelemetry SDKs; privacy-safe structured logs (structlog/Kermit); Prometheus/Grafana/Loki only where operationally justified; k6; Testcontainers; deterministic AI eval fixtures | Redact before telemetry; content-free defaults; local-first telemetry; external export opt-in. Do not claim SQLite exporter is built in. | P0/P1 |
| 12 Deployment, updates and lifecycle | Tauri updater/signature verification; rollback; Cosign; Caddy; Podman/Moby/Ansible comparison for server profiles; Renovate; reproducible builds and SBOM | Signed update, staged rollout, rollback and restore compatibility; no mandatory Kubernetes/microservices. | P1 |
| 13 External Kadrovik / OSINT | Official-source adapters; source registry and terms; entity resolution; evidence/provenance/reporting; correction/appeal; abuse and purpose controls | Research adapters only until lawful-purpose, jurisdiction, source terms, privacy and anti-abuse gates are accepted. Do not enable account-enumeration tooling by default. | Gated |
| 14 Internal Kadrovik / workforce | Node capability registry; opt-in worker runtime; task leases; attestation; result verification; resource budgets; reputation/appeals; scheduler and anti-fraud controls | No third-party node execution or user-device work until opt-in, sandbox, revoke/pause, allowed task classes and independent verification are proven. | Gated |
| 15 Token economy and ledger | Append-only double-entry ledger; idempotent postings; holds/reservations; reconciliation; audit/export; pricing/fee simulation; fraud and dispute handling | Design and accounting invariants may be prepared; no issuance, balances, transfers, custody, rewards or sale until legal classification and owner economics are approved. | Gated |
| 16 B2B campaigns and service integrations | Tenant isolation; minimal API gateway; customer entitlements; campaign/task orchestration; usage metering; billing adapter; audit and dispute records | Prepare interfaces and threat model; no live customer data processing or paid transaction flow before privacy, legal, security and commercial gates. | Gated |

## 3. Reuse-first shortlist and current handling

The existing [OSS component catalogue](../../OSS_COMPONENT_CATALOG.md), [component selection process](../../COMPONENT_SELECTION.md), dependency ledger and workstream specifications remain the source records. The following are integration tracks, not new approvals:

- **Already present and to be reused:** Kotlin/Compose Android shell; Tauri 2 + React/TypeScript Desktop; Python/FastAPI Core; SQLite foundation; typed Model Router boundary; durable operation journal, Android outbox and Bridge receipt reconciliation; Argon2id/Ed25519 identity; design-token scaffold; dependency/license/fingerprint controls.
- **Small ready-made blocks to verify before custom code:** official Tauri `window-state` plugin for persisted window geometry/state; existing Tauri updater/signing facilities; platform-native credential vault APIs; Kotlin serialization and existing contract generators; existing Gradle dependency locking and verification; existing Core task/effect journal.
- **Optional adapters, not mandatory dependencies:** llama.cpp; MCP SDK; structlog; Tenacity; platformdirs; OpenTelemetry; Restic; Syncthing; sqlite-vec; chart/table/icon/font libraries.
- **Comparative proofs of concept:** SyncForge vs Syncular vs current GLAFIRA outbox/Bridge; sqlite-vec vs FTS5 baseline; Temporal vs current durable task journal; whisper.cpp vs sherpa-onnx; Restic vs Kopia/Borg; Tauri/Radix UI blocks vs existing component implementation.
- **Do not import by name alone:** LangGraph, Semantic Kernel, Agno, Haystack, Koog, Dify, n8n, Node-RED, RabbitMQ/NATS, Qdrant/Milvus, Keycloak/Authentik/OpenBao, Syncthing, Piper, Grafana, MinIO, Maigret/Holehe. Verify fit, edition, exact license and operating model first.

## 4. Immediate integration sequence

This is a parallel work queue; it does not mean all tasks are one PR.

1. **Close current dependency-baseline loop:** promote the verified Android Gradle candidate through an automated, source-pinned trusted workflow; align Android promotion with the already-existing Desktop promotion pattern. Preserve the exact maintenance-branch write boundary.
2. **Desktop window-state reuse:** use the official Tauri `window-state` plugin if the current shell does not already persist geometry; remove/avoid custom duplicate persistence. Validate plugin version, Rust compatibility, configuration and state-file location before integration.
3. **Backup/restore vertical slice:** inventory actual Core/Android/Desktop data, map encryption keys and recovery, then execute a restore proof using the existing backup contract.
4. **Bridge completeness:** finish owner-facing Android session renewal/revocation and run pinned-emulator end-to-end acceptance against the exact Core/Android pair.
5. **Memory and retrieval:** complete owner-memory lifecycle and provenance; benchmark FTS5 baseline before adding vector extensions.
6. **Model Router adapters:** prepare a llama.cpp adapter behind the existing interface, but keep it disabled until minimum-device resource and model-license evidence passes.
7. **Plugin/MCP boundary:** add protocol adapter only after the Core tool authorization contract and per-call approval are executable.
8. **Operational visibility:** add privacy-safe structured events and local diagnostics without exporting user content.
9. **Cross-stage gated tracks:** produce isolated contracts/POCs for voice, OSINT, workforce, token ledger and B2B without activating collection, distributed execution or financial transactions.

## 5. Acceptance record required for every block

Each block receives one of these explicit states:

- `existing-reuse` — already present; reuse it, do not rebuild it.
- `poc-ready` — isolated compatibility proof can start.
- `under-review` — exact version/license/security evidence is incomplete.
- `accepted-adapter` — owner-approved interface and implementation scope exist.
- `integrated` — executable code, tests and implementation-register evidence exist.
- `gated-production` — implementation exists but production use is blocked by a stated gate.
- `rejected` / `replaced` — rationale and successor recorded.

Every integration PR must identify one block, one target interface, one exact upstream revision, license evidence, changed paths, compatibility proof, security/data-flow impact, rollback/removal path and implementation-register update. A dependency-only PR with no user-visible or architectural capability is not an integration deliverable.

## 6. Explicit non-goals

This map does not authorize copying code from GLAFIRA AI HUB, adding an unreviewed dependency, turning on cloud/model egress, bypassing owner consent, changing the Core authority model, enabling OSINT enumeration, executing third-party workforce tasks, issuing/transferring tokens, or shipping B2B billing. Those require their own evidence and acceptance. It does authorize evaluating and preparing reusable blocks across every workstream now, rather than discovering them only after custom code has already been built.
