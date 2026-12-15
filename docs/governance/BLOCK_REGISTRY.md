# GLAFIRA Block Registry — project-wide inventory

**Registry date:** 2026-12-15
**Project license evidence:** Apache-2.0 is the selected project-level license and the root `LICENSE` file is published. The direct/transitive dependency, model, asset and notices audit remains in progress; publication of `LICENSE` does not imply third-party license clearance.
**Repository:** micronizationlab/glafira-open-source
**Purpose:** record reusable blocks explicitly selected by controlling ADRs and keep catalogue-only candidates separate. This registry is not an approval, integration, deployment, production-readiness or legal-compliance declaration.

**Priority classification:** owner-assigned P0/P1/P2 execution priorities are maintained separately in [PRIORITY_CLASSIFICATION.md](PRIORITY_CLASSIFICATION.md). Priority does not change REGISTERED/CANDIDATE status or authorize implementation.

## Registry rules and source precedence

1. `REGISTERED` means a concrete block/capability is explicitly selected by the owner in a merged controlling ADR. The ADR may remain `Proposed` where technical evidence or implementation gates remain, provided the owner choice is explicit and fixed. `REGISTERED` does **not** mean the dependency is installed, integrated, approved for distribution, or production-ready.
2. `CANDIDATE` means a catalogue item whose exact artifact/version/edition or use is not selected. A family-level owner selection may coexist with `CANDIDATE` where the exact release, provenance or license evidence remains unverified; explicitly rejected alternatives remain historical records, not open choices.
3. `NEEDS_ADR` means an accepted decision establishes a requirement/boundary but does not select a concrete implementation, exact version or library needed to safely fulfil it.
4. `BLOCKED` is reserved for a candidate with a documented incompatibility or unresolved blocking condition.
5. `UNVERIFIED` records a repository-owned design/specification/asset or research artifact whose existence is evidenced but whose implementation readiness, exact release/license clearance, or production applicability is not established. It is an inventory state, not approval.
6. A missing version/license is written as **не подтверждено**; it never causes an evidenced candidate or artifact to be omitted.
7. Every capability is registered once. Where two distinct selected blocks overlap, both are retained and marked **capability overlap**; this is not silently treated as a duplicate.
8. Version, commit, license or evidence not confirmed in repository sources is explicitly marked **не подтверждено**.
9. Package identifiers use `WW.PP`: `WW` is the workstream number from the Cross-stage Map (00–16), `PP` is a registry grouping within that workstream. The repository does not currently publish an authoritative package-subnumber taxonomy; PP values below are registry-local grouping labels, not a claim that an implementation package already exists.
10. Source tags: [ADR] controlling architecture decision with an explicit owner selection (including a merged Proposed ADR whose choice is fixed); [КАТАЛОГ] OSS candidate catalogue; [КАРТА] Owner Architecture Blocks / Cross-stage Reusable Block Integration Map; [REPO] repository implementation or lockfile; [DOC] supporting architecture/specification document.

**Selected-block inventory completeness:** the canonical primary block table currently contains **46 unique REGISTERED records**, each with a controlling ADR/evidence reference. This is an inventory count, not an implementation or production-readiness claim.

## A) Scope

- **Project scope:** Windows Desktop shell, Python Core, Android authenticated client, PostgreSQL-backed central authority, Redis transient coordination, Ollama server inference, Qwen model profiles, owner/device/session/permission identity, offline operation semantics, migration of local SQLite data and identity to central services, Bridge/API transport, chat, owner-memory, deployment and release controls. These capabilities belong to one project inventory and are evaluated in parallel.
- **Stage attribute:** the Stage column describes the deployment/integration context of a block; it is not a priority gate, work queue, approval boundary or reason to postpone evaluation. A block tagged 2 is in project scope now.
- **Cross-cutting permanent semantics:** operation identity/idempotency/durable ACK/tombstones; owner/device/session/permission boundaries; Model Router contract; migration of identity and persistence adapters.
- **Workstreams with ADR-selected blocks:** 01 Core; 02 Model engines/routing; 03 Memory; 04 Workflow/operation semantics; 06 Identity/security; 07 Bridge/sync; 08 Data/backup; 09 Android/Desktop; 12 Updates/release. Workstreams 00, 05, 10 and 11 also belong to the project inventory; unresolved implementation choices remain explicit candidates or NEEDS_ADR.
- **Excluded from this task:** RRS and WS13–WS16. No content or scope changes are made to those areas.

## A1) Workstream summary — WS-01…WS-11

Counts below are taken from the corresponding workstream maps and preserve the canonical block statuses. **GAP** counts only separately enumerated decision-gap rows explicitly recorded in a workstream map; unallocated project-wide GAPs remain unassigned rather than being guessed into a workstream. **P0/P1/P2** are not assigned in the current maps; this table does not invent priorities.

| Направление | REGISTERED | CANDIDATE | NEEDS_ADR | GAP | P0/P1/P2 |
|---|---:|---:|---:|---:|---|
| [WS-01 — AI Core](workstreams/WS-01-ai-core.md) | 2 | 8 | 0 | не распределён | не размечено |
| [WS-02 — AI Engines](workstreams/WS-02-ai-engines.md) | 8 | 4 | 0 | не распределён | не размечено |
| [WS-03 — Memory & Knowledge](workstreams/WS-03-memory-knowledge.md) | 2 | 13 | 0 | не распределён | не размечено |
| [WS-04 — Workflow & Task Management](workstreams/WS-04-workflow-task-management.md) | 3 | 8 | 0 | не распределён | не размечено |
| [WS-05 — Integration Hub](workstreams/WS-05-integration-hub.md) | 1 | 5 | 0 | не распределён | не размечено |
| [WS-06 — Identity & Security](workstreams/WS-06-identity-security.md) | 11 | 14 | 0 | не распределён | не размечено |
| [WS-07 — Device Bridge & Network](workstreams/WS-07-device-bridge-network.md) | 4 | 10 | 0 | не распределён | не размечено |
| [WS-08 — Data & Backup](workstreams/WS-08-data-backup.md) | 7 | 6 | 0 | не распределён | не размечено |
| [WS-09 — Client Applications & UI](workstreams/WS-09-client-applications-ui.md) | 21 | 32 | 0 | 4 | не размечено |
| [WS-10 — Voice & Multimodal (frozen)](workstreams/WS-10-voice-multimodal.md) | 0 | 5 | 0 | не распределён | не размечено |
| [WS-11 — Observability & Quality](workstreams/WS-11-observability-quality.md) | 1 | 14 | 0 | не распределён | не размечено |



**Canonical totals (primary block table, unique IDs): 46 REGISTERED, 134 CANDIDATE and 2 NEEDS_ADR.** WS-01…WS-11 account for 43 REGISTERED, 116 CANDIDATE and 1 NEEDS_ADR. WS-12 contributes 3 REGISTERED (GLF-BLK-030, 031, 037) and 1 NEEDS_ADR (GLF-BLK-043). GLF-BLK-030 is cross-referenced in WS-09 but excluded from WS-09 status counts and counted only under WS-12. Four WS-09 decision gaps remain unnumbered and count only as GAP. Candidate allocation is 116 unique mapped candidates plus 18 explicitly unallocated candidates = 134 unique CANDIDATE records. Multi-slot candidates GLF-CAN-132, 133 and 136 are listed as cross-workstream references; they are counted once in the canonical total, not again in secondary workstream totals.

## A2) Candidate allocation — 18 unallocated to WS-01…WS-11

The following candidate IDs exist in the canonical block table but are not listed in any of the eleven WS-01…WS-11 workstream maps. They are explicitly marked **UNALLOCATED — direction mapping not confirmed**. This is an allocation note only: no workstream, package, capability, priority or GAP_CODE is invented, and no candidate status is changed.

| Candidate | Allocation status |
|---|---|
| GLF-CAN-067 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-068 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-069 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-070 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-071 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-080 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-090 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-092 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-093 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-095 | GitHub Actions reusable workflow kit | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 00.03 | Project license direction Apache-2.0; root LICENSE published; third-party audit in progress | Reusable CI workflow patterns for trusted build, verification, attestations and maintenance boundaries | CANDIDATE | [КАРТА][REPO] |
| GLF-CAN-105 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-106 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-107 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-108 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-109 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-110 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-111 | UNALLOCATED — direction mapping not confirmed |
| GLF-CAN-124 | UNALLOCATED — direction mapping not confirmed |

## B) Block table

| ID | Название | Repo@version | Stage | Package | Лицензия | Capabilities | Статус | Источник |
|---|---|---|---|---|---|---|---|---|
| GLF-BLK-001 | Python runtime | python/cpython@3.12 (patch/build не подтверждено) | 1, 2 | 01.01 | PSF License | Core process runtime; modular monolith; deterministic execution | REGISTERED | [ADR-0010][ADR-0011][ADR-0001] |
| GLF-BLK-002 | FastAPI | fastapi/fastapi@0.165.1 (manifest + lock pin) | 1, 2 | 01.02 | MIT | HTTP API; typed request/response boundary; API routing | REGISTERED | [ADR-0010][ADR-0011][ADR-0001] |
| GLF-BLK-003 | Tauri | @tauri-apps/api + CLI@2.13.0; Rust core crate exact pin не подтверждён | 1, 2 | 09.01 | Apache-2.0 OR MIT | Windows UI shell; narrow OS integration; process lifecycle/supervision | REGISTERED | [ADR-0010][ADR-0011][ADR-0015] |
| GLF-BLK-004 | React + TypeScript | facebook/react@19.3.1; microsoft/TypeScript@7.0.2 | 1, 2 | 09.02 | React: MIT; TypeScript: не подтверждено в ADR | Desktop presentation; typed UI layer | REGISTERED | [ADR-0010][ADR-0011] |
| GLF-BLK-005 | SQLite | sqlite/sqlite@версия не подтверждена | 1 | 08.01 | Public domain | Client-local cache/drafts/bounded outbox and Core Lite dev/test harness persistence only; never shared-data authority | REGISTERED | [ADR-0011][ADR-0010] |
| GLF-BLK-006 | PostgreSQL | postgres/postgres@версия не подтверждена | 1, 2 | 08.02 | не подтверждено в controlling ADR/lockfile | Authoritative Mother Core persistence for shared/project data and operations | REGISTERED | [ADR-0010][ADR-0001] |
| GLF-BLK-007 | Redis | redis/redis@версия не подтверждена | 2 | 08.03 | не подтверждено для выбранной версии/редакции | Project-wide optional ephemeral locks; rate limits; presence/transient coordination only; never durable authority | REGISTERED | [ADR-0001][ADR-0012][ADR-0015] |
| GLF-BLK-008 | Kotlin | JetBrains/kotlin@2.0.21 (compiler pin in ADR-0022; language/runtime exact build not confirmed) | 1, 2 | 09.03 | не подтверждено в controlling ADR | Native Android client implementation; Compose compiler alignment | REGISTERED | [ADR-0002][ADR-0022] |
| GLF-BLK-009 | Jetpack Compose UI | androidx.compose.ui:ui@1.7.7 (BOM 2025.01.01) | 1, 2 | 09.04 | не подтверждено в controlling ADR; artifact notice review required | Declarative Android UI; composable screen foundation | REGISTERED | [ADR-0022] |
| GLF-BLK-010 | Material 3 | androidx.compose.material3:material3@1.3.1 | 1, 2 | 09.05 | не подтверждено в controlling ADR; artifact notice review required | Standard controls; layout; theming | REGISTERED | [ADR-0022] |
| GLF-BLK-011 | Navigation Compose | androidx.navigation:navigation-compose@2.8.8 | 1, 2 | 09.06 | не подтверждено в controlling ADR; artifact notice review required | Screen destinations; back stack; route navigation | REGISTERED | [ADR-0022] |
| GLF-BLK-012 | Activity Compose | androidx.activity:activity-compose@1.10.1 | 1, 2 | 09.07 | не подтверждено в controlling ADR; artifact notice review required | ComponentActivity.setContent host; Compose Activity integration | REGISTERED | [ADR-0022] |
| GLF-BLK-013 | Lifecycle Runtime Compose | androidx.lifecycle:lifecycle-runtime-compose@2.8.7 | 1, 2 | 09.08 | не подтверждено в controlling ADR; artifact notice review required | Lifecycle-aware StateFlow collection | REGISTERED | [ADR-0022] |
| GLF-BLK-014 | AndroidX Lifecycle ViewModel | androidx.lifecycle ViewModel@version не подтверждена отдельно | 1, 2 | 09.09 | не подтверждено в controlling ADR; artifact notice review required | Presentation state model; configuration-change retention without secret persistence | REGISTERED | [ADR-0022] |
| GLF-BLK-015 | Argon2id / argon2-cffi | hynek/argon2-cffi@25.1.0 | 1; migration path to 2 | 06.01 | MIT | Owner password hashing and verification; bounded password-hash concurrency | REGISTERED | [ADR-0016] |
| GLF-BLK-016 | cryptography (Python) | pyca/cryptography@46.0.3 | 1; migration path to 2 | 06.02 | Apache-2.0 OR BSD-3-Clause | Ed25519 device pairing-claim signature verification | REGISTERED | [ADR-0016] |
| GLF-BLK-017 | Ed25519 device identity | RFC 8032 algorithm; concrete client library/repo@version не подтверждено | 1, 2 | 06.03 | Algorithm specification; implementation license не подтверждено | Device signing identity; proof of possession; signature verification; signing-only, not encryption | REGISTERED | [ADR-0013][ADR-0016][ADR-0020] |
| GLF-BLK-018 | Android Keystore | Android platform API@API level-specific version not pinned | 1, 2 | 06.04 | Android platform terms; OSS license not applicable/не подтверждено | Generate/protect Android device keys; prevent plaintext private-key export | REGISTERED | [ADR-0013][ADR-0020][ADR-0002] |
| GLF-BLK-019 | Windows DPAPI / Credential Manager | Windows platform APIs@OS version не подтверждено | 1, 2 | 06.05 | Windows platform terms; OSS license not applicable/не подтверждено | Protect Windows device keys and credentials | REGISTERED | [ADR-0013] |
| GLF-BLK-020 | TLS + pairing-time certificate/key pinning | Android OkHttp CertificatePinner (GLF-CAN-097; exact version не подтверждено) | 1, 2 | 07.01 | Exact artifact license/notices не подтверждено | Intermediate-chain validation; backup pin; bounded rotation; fail-closed kill switch | REGISTERED | [GLF-BLK-020 owner decision 2026-12-15][ADR-0013] |
| GLF-BLK-021 | Durable Operation Log / LocalTaskQueue semantics | GLAFIRA repo@implementation commit не подтверждено | 1 Mother Core PostgreSQL authority; clients hold bounded local outbox | 04.01 | Project code Apache-2.0; root LICENSE published; third-party dependency/notices audit in progress | Stable operation ID; idempotency; durable ACK; receipts; tombstones; retries; reconciliation; conflict semantics | REGISTERED | [ADR-0012][ADR-0010][ADR-0007] |
| GLF-BLK-022 | Android durable operation outbox | GLAFIRA repo@implementation commit не подтверждено | 1, 2 | 07.02 | Project code: Apache-2.0 project-license direction per LICENSE_POLICY.md / ADR-0007 decision 39; root LICENSE published (Apache-2.0); third-party dependency/notices audit in progress; exact implementation provenance not verified | Persist pending operations; stable retry identity; ACK-based retirement; bounded offline queue | REGISTERED | [ADR-0012][ADR-0015][ADR-0002] |
| GLF-BLK-023 | Bridge/API transport boundary | GLAFIRA repo@contract version v1; exact commit не подтверждено | 1, 2 | 07.03 | Project code Apache-2.0; root LICENSE published; third-party dependency/notices audit in progress | Authenticated transport boundary to server-hosted Mother Core; transport never grants authority | REGISTERED | [ADR-0010][ADR-0012][ADR-0013] |
| GLF-BLK-024 | Model Router interface | GLAFIRA repo@ADR-0014; implementation commit не подтверждено | 1, 2 | 02.01 | Project code Apache-2.0; root LICENSE published; third-party dependency/notices audit in progress | Mandatory provider-neutral routing; zero adapters valid; capability checks; timeout/cancel; normalized errors; telemetry; policy remains in Mother Core | REGISTERED | [ADR-0014][ADR-0015] |
| GLF-BLK-025 | llama.cpp adapter | ggml-org/llama.cpp@версия/commit не подтверждены | 1 optional local; 2 optional/local profile | 02.02 | MIT | Optional local inference adapter; bounded on-device inference; no mandatory LLM | REGISTERED | [ADR-0001][ADR-0014] |
| GLF-BLK-026 | Ollama server runtime | ollama/ollama@версия не подтверждена | 2 | 02.03 | MIT (verify exact release/edition) | Project-wide self-hosted server inference runtime; model serving behind Model Router | REGISTERED | [ADR-0001][ADR-0014] |
| GLF-BLK-027 | Qwen2.5-14B-Instruct | Qwen/Qwen2.5-14B-Instruct@immutable snapshot/digest не подтверждены; Ollama tag qwen2.5:14b-instruct-q4_K_M; digest prefix 7cdf5a0187d5 only | 2 | 02.04 | Apache-2.0 model metadata recorded; exact artifact license/NOTICE and full digest не подтверждены | Primary general-purpose Mother model profile; Q4_K_M | REGISTERED | [ADR-0001][ADR-0014] |
| GLF-BLK-028 | Qwen2.5-Coder-14B / 7B | Qwen model repositories@immutable snapshots/digests не подтверждены | 2 | 02.05 | Apache-2.0 model metadata recorded; exact artifact license/NOTICE and full digests не подтверждены | Specialized coding model profiles; owner-configurable task specialization | REGISTERED | [ADR-0001][ADR-0014] |
| GLF-BLK-029 | Qwen2.5-1.5B-Instruct-GGUF | Qwen/Qwen2.5-1.5B-Instruct-GGUF@snapshot 91cad51170dc346986eccefdc2dd33a9da36ead9 | 1 optional Android-local inference | 02.06 | Apache-2.0 model metadata recorded; exact quantized artifact license/NOTICE not independently confirmed | Conditional Android local inference profile; resource-gated and disabled unless device gates pass | REGISTERED | [ADR-0001] |
| GLF-BLK-030 | Tauri updater / Minisign signing and verification | tauri-apps/tauri@2.x (exact version not confirmed); rsign2@0.6.6 | 1, 2 | 12.01 | Tauri Apache-2.0 OR MIT; rsign2 license not confirmed | Sign updater artifacts; verify signatures and trusted comments; authenticated release assets; WS-12 ownership | REGISTERED | [ADR-0024][ADR-0007] |
| GLF-BLK-031 | Signed Core Lite release candidate packaging | GLAFIRA repo@ADR-0024; implementation commit not confirmed | 1, 2 | 12.02 | Project code Apache-2.0; root LICENSE published; third-party audit in progress | Deterministic signed release-candidate packaging for non-authoritative Core Lite dev/test harness; not product authority or production release evidence | REGISTERED | [ADR-0024] |
| GLF-BLK-032 | Chat E2EE algorithm suite — pyhpke selected for Python HPKE POC | pyhpke (GLF-CAN-098); exact release/revision and RFC 9180 suite validation не подтверждены | 1, 2 | 06.06 | Exact artifact license/notices не подтверждены | Selected Python HPKE POC only; AES-256-GCM/HPKE suite, key custody, Android interoperability and production crypto suitability remain evidence gates | REGISTERED | [ADR-0020][ADR-0026][GLF-BLK-032 owner decision 2026-12-15] |
| GLF-BLK-033 | Chat Bridge contract / JSON Schema | GLAFIRA repo@Contracts v1; exact contract commit not confirmed | 1, 2 | 07.04 | Project code: Apache-2.0 project-license direction per LICENSE_POLICY.md / ADR-0007 decision 39; root LICENSE published (Apache-2.0); third-party dependency/notices audit in progress | Versioned chat wire shapes; ciphertext envelope; scoped permissions; bounded pagination; idempotent receipts; 90-day operation retention; 30-day Trash semantics | REGISTERED | [ADR-0020][ADR-0026] |
| GLF-BLK-034 | Owner-managed memory data model | GLAFIRA repo@ADR-0028; schema migration v20; implementation commit not confirmed | 1, 2 | 03.01 | Project code Apache-2.0 per ADR-0007 | Mother Core owns authoritative memory; client SQLite may retain only permitted local cache/drafts/outbox; owner-only CRUD/versioning/deletion; no automatic extraction/RAG | REGISTERED | [ADR-0028][ADR-0010] |
| GLF-BLK-035 | Encrypted backup archive / protected data set | GLAFIRA repo@existing backup contract; exact archive implementation/version not confirmed | 1, 2 | 08.04 | Project code Apache-2.0 per ADR-0007; cryptographic implementation license not confirmed | Encrypted backup/restore of authoritative Mother Core data and permitted client-local state; Core Lite harness data is non-authoritative | REGISTERED | [ADR-0008][ADR-0028][ADR-051] |

| GLF-BLK-036 | ModelEnvironment loopback validation + environment allowlist | micronizationlab/glafira-open-source@f7b72e37435f6e6f2a1f5b0cba0a0f5d890afb3b (PR #475 merge commit) | 1, 2 | 02.10 | Project license direction Apache-2.0; root LICENSE published (Apache-2.0); third-party dependency/notices audit in progress | Validate literal IPv4 loopback endpoint; allowlisted environment forwarding; prevent arbitrary endpoint configuration | REGISTERED | [ADR-0023][REPO] |
| GLF-BLK-037 | CoreSupervisor | micronizationlab/glafira-open-source@f7b72e37435f6e6f2a1f5b0cba0a0f5d890afb3b (PR #475 merge commit) | 1, 2 | 12.07 | Project license direction Apache-2.0; root LICENSE published; third-party dependency/notices audit in progress | Supervise Core Lite dev/test harness startup/readiness; bounded restart; rollback failed model-settings restart; never supervise product authority | REGISTERED | [ADR-0023][REPO] |
| GLF-BLK-038 | Tauri owner command guard + auth serialization + active-generation guard | micronizationlab/glafira-open-source@repo commit не подтверждено | 1, 2 | 06.14 | Project license direction Apache-2.0; root LICENSE published (Apache-2.0); third-party dependency/notices audit in progress | Owner-session authorization; serialized privileged operations; block settings mutation during active generation/Bridge lifecycle | REGISTERED | [ADR-0023][REPO] |
| GLF-BLK-039 | Atomic pending-record replacement helper | micronizationlab/glafira-open-source@repo commit не подтверждено | 1, 2 | 08.09 | Project license direction Apache-2.0; root LICENSE published (Apache-2.0); third-party dependency/notices audit in progress | Atomic settings/recovery-record persistence; safe replacement reuse | REGISTERED | [ADR-0023][REPO] |
| GLF-BLK-040 | Core Lite loopback model health probe | micronizationlab/glafira-open-source@repo commit не подтверждено | 1, 2 | 02.11 | Project license direction Apache-2.0; root LICENSE published; third-party dependency/notices audit in progress | Development/test harness-only GET health check; no product authority, external endpoint or cloud fallback | REGISTERED | [ADR-0023][REPO] |
| GLF-BLK-041 | Central Mother identity authority — Core-owned | GLAFIRA Core-owned identity; implementation repo@commit не подтверждено | 1, 2 | 06.15 | Project license direction Apache-2.0; exact implementation/license evidence not confirmed | One Core-owned owner identity authority across Desktop/Android/server; device enrollment, session lifecycle, revocation, recovery and authorization delegation; no external IdP required; no client-side authority split | REGISTERED | [ADR-049][ADR-0013][ADR-0016][ADR-0001] |
| GLF-BLK-042 | SQLite → PostgreSQL migration — project-owned idempotent runner | GLAFIRA-owned, tool-neutral idempotent runner; implementation repo@commit не подтверждено | 1, 2 | 08.10 | Project code license direction Apache-2.0 per ADR-0007; exact implementation provenance not confirmed | Versioned mappings, deterministic dry-runs, idempotent batches/checkpoints, reconciliation and reports; preserve owner/device/session/operation IDs, ACKs, tombstones, memory history and rollback; no third-party migration framework selected | REGISTERED | [ADR-050][ADR-0010][ADR-0015][ADR-0028] |
| GLF-BLK-043 | Project-wide server deployment profile | PostgreSQL/Redis/Ollama selected blocks GLF-BLK-006/007/026; deployment/supervisor/IaC repo@version не выбраны | 1, 2 | 12.08 | не подтверждено для deployment tooling and upstream images | Reproducible server-hosted Mother Core profile: pinned PostgreSQL/Redis/Ollama versions, secrets, TLS, backup/restore, health/readiness, resource limits, upgrade/rollback | NEEDS_ADR | [ADR-0010][ADR-0001][ADR-0014][ADR-0015] |
| GLF-BLK-044 | MCP Python SDK / plugin runtime | modelcontextprotocol/python-sdk (GLF-CAN-022; exact release не подтверждено) | 1, 2 | 05.01 | Exact artifact license/notices не подтверждено | MCP integration; Core-owned manifest trust, authorization, permissions and sandbox | REGISTERED | [GLF-BLK-044 owner decision 2026-12-15] |
| GLF-BLK-045 | OpenTelemetry SDK + structlog observability | OpenTelemetry SDK (GLF-CAN-096) + structlog (GLF-CAN-075); exact releases не подтверждены | 1, 2 | 11.01 | Exact artifact licenses/notices не подтверждены | Correlated logs/traces; redaction; bounded retention; explicit consent | REGISTERED | [GLF-BLK-045 owner decision 2026-12-15] |
| GLF-BLK-046 | Retrieval baseline / vector-need assessment | SQLite FTS5 (GLF-CAN-094; exact build не подтверждено); no vector DB selected | 1, 2 | 03.02 | SQLite public domain; exact build evidence не подтверждено | FTS5 + structured retrieval baseline; need-evidence before any vector DB | REGISTERED | [GLF-BLK-046 owner decision 2026-12-15] |
| GLF-BLK-047 | Backup / restore — restic engine selected | restic/restic@exact version/commit не подтверждены; owner-selected engine | 1, 2 | 08.11 | BSD-2-Clause per catalogue note; exact release/provenance/notices not independently confirmed | Portable encrypted backup using restic; local disk + offsite media; owner key + offline escrow; no cloud destination; DB consistency and restore evidence remain gates | REGISTERED | [ADR-051][GLF-BLK-047] |
| GLF-BLK-057 | Workflow task scheduling — taskito | Canonical upstream/repository and exact artifact не подтверждены в ADR-0034 | 1, 2 | 04.08 | Exact release license/notices не подтверждены | Scoped workflow/task scheduling; Mother Core durable operation log remains authoritative; no second durable operation store | REGISTERED | [ADR-0034] |
| GLF-BLK-058 | Bounded transient retries — Tenacity | jd/tenacity@exact release/revision не подтверждены | 1, 2 | 04.09 | Exact release license/notices не подтверждены | Bounded retries for transient/idempotent operations; deadlines, cancellation and idempotency remain application contracts | REGISTERED | [ADR-0035] |
| GLF-BLK-059 | Python OS credential-store adapter — keyring | jaraco/keyring@exact release/revision не подтверждены | 1, 2 | 06.18 | MIT package metadata; exact release and backend licenses/notices require verification | OS credential-store adapter only; Core-owned sessions, policy and identity authority remain authoritative | REGISTERED | [ADR-0036] |
| GLF-BLK-060 | Tauri Desktop secure-store adapter | Canonical upstream/repository and exact artifact не подтверждены в ADR-0037 | 1, 2 | 06.19 | Exact artifact license/notices не подтверждены | Desktop secret-storage adapter only; does not replace Core identity/session/policy authority | REGISTERED | [ADR-0037] |
| [WS-09 — Client Applications & UI](workstreams/WS-09-client-applications-ui.md) | 21 | 32 | 0 | 4 | не размечено |
| GLF-BLK-065 | Design token transformation — Style Dictionary | amazon/style-dictionary@exact release/revision не подтверждены | 1, 2 | 09.28 | Exact release, transitive licenses and notices не подтверждены | Selected token transformation/build tooling direction; integration and platform bindings remain unimplemented and unauthorized | REGISTERED | [WS09 token ADR owner addendum 2026-12-15] |
| GLF-BLK-066 | Typography family — Inter | rsms/inter@exact font/package artifact не подтвержден | 1, 2 | 09.29 | Exact font files, asset provenance, redistribution terms and notices не подтверждены | Selected typography family; no font asset integration or platform rendering claim | REGISTERED | [WS09 font/icon ADR owner addendum 2026-12-15] |
| GLF-BLK-067 | Typography family — JetBrains Mono | JetBrains/JetBrainsMono@exact font/package artifact не подтвержден | 1, 2 | 09.30 | Exact font files, asset provenance, redistribution terms and notices не подтверждены | Selected monospace typography family; no font asset integration or platform rendering claim | REGISTERED | [WS09 font/icon ADR owner addendum 2026-12-15] |
| GLF-BLK-068 | Icon family — Lucide | lucide-icons/lucide@exact package/assets не подтверждены | 1, 2 | 09.31 | Exact release, glyph provenance, asset licenses and notices не подтверждены | Selected icon family; Tabler and Phosphor remain unselected; no asset integration authorized | REGISTERED | [WS09 font/icon ADR owner addendum 2026-12-15] |
| GLF-BLK-069 | Theme Profile Boundary — GLF-CAN-130 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.32 | Project documentation Apache-2.0; third-party asset audit separate | Isolated base, personal/test, dark and high-contrast profiles; prevent personal/test palette leakage; no authority changes | REGISTERED | [ADR-0042] |
| GLF-BLK-070 | Semantic Status Projection — GLF-CAN-131 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.33 | Project documentation Apache-2.0; third-party asset audit separate | Consistent semantic status mapping across client surfaces; presentation does not infer or grant authority | REGISTERED | [ADR-0043] |
| GLF-BLK-071 | Operation Lifecycle Presentation Adapter — GLF-CAN-132 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.34 | Project documentation Apache-2.0; third-party asset audit separate | Present queued/running/accepted/failed/reconciled operation states without owning durable lifecycle | REGISTERED | [ADR-0044] |
| GLF-BLK-072 | Approval-to-Core Binding Contract — GLF-CAN-133 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.35 | Project documentation Apache-2.0; third-party asset audit separate | Bind explicit user approval to the corresponding Core operation; no client-side authorization authority | REGISTERED | [ADR-0045] |
| GLF-BLK-073 | Cross-platform Token Binding Contract — GLF-CAN-134 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.36 | Project documentation Apache-2.0; third-party asset audit separate | Map semantic tokens to platform surfaces with deterministic precedence and traceability | REGISTERED | [ADR-0046] |
| GLF-BLK-074 | Accessibility Evidence Matrix — GLF-CAN-135 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.37 | Project documentation Apache-2.0; third-party asset audit separate | Track platform-specific accessibility evidence; no WCAG conformance claim without rendered and assistive-technology validation | REGISTERED | [ADR-0047] |
| GLF-BLK-075 | Error & Recovery Presentation Contract — GLF-CAN-136 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.38 | Project documentation Apache-2.0; third-party asset audit separate | Map Core/Bridge failures to safe messages/actions; distinguish transient/permanent failures and retry eligibility | REGISTERED | [ADR-0048] |
| GLF-BLK-076 | Localization & Dynamic Layout Contract — GLF-CAN-137 | Project-owned GLAFIRA contract; implementation/version not applicable/not authorized | 1, 2 | 09.39 | Project documentation Apache-2.0; third-party asset audit separate | Define localization, long-text, font-scaling and responsive behavior for statuses, confirmations and warnings | REGISTERED | [ADR-0049] |
| GLF-BLK-048 | Android Ed25519 API 26–32 compatibility | Bouncy Castle (GLF-CAN-099; exact artifact/version не подтверждено); direct instance; software custody | 1, 2 | 06.16 | Exact artifact license/notices не подтверждено | Ed25519 device signing; no global provider replacement; explicit software-key custody | REGISTERED | [GLF-BLK-048 owner decision 2026-12-15] |

**Primary block arithmetic:** GLF-BLK-001–040 (40) + GLF-BLK-041–043 (3) + GLF-BLK-044–048 (5) = **48 unique primary block records**. Repeated references in secondary tables do not create additional records.

### Catalogue/map-only candidates (not ADR-selected)

The following are listed for discovery traceability only. Unless an owner-selected use is recorded in a merged controlling ADR, they remain `CANDIDATE`; a family-level selection does not pin an exact release, commit or license. The catalogue's own license notes are preserved where present.

| ID | Название | Repo@version | Stage | Package | Лицензия | Capabilities | Статус | Источник |
|---|---|---|---|---|---|---|---|---|
| GLF-CAN-001 | LangGraph | langchain-ai/langgraph@не подтверждено | 1/2 | 01.03 | не подтверждено | Agent orchestration; graph workflows | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-002 | Microsoft Semantic Kernel | microsoft/semantic-kernel@не подтверждено | 1/2 | 01.04 | не подтверждено | Agent orchestration; planners/connectors | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-003 | Agno | agno-agi/agno@не подтверждено | 1/2 | 01.05 | не подтверждено | Agent framework/orchestration | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-004 | Haystack | deepset-ai/haystack@не подтверждено | 1/2 | 01.06 | не подтверждено | Retrieval and RAG pipelines | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-005 | Koog | JetBrains/koog@не подтверждено | 1/2 | 01.07 | не подтверждено | Kotlin agent framework | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-006 | vLLM | vllm-project/vllm@не подтверждено | 2 | 02.07 | не подтверждено | Server model inference/serving | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-007 | LocalAI | mudler/LocalAI@не подтверждено | 2 | 02.08 | не подтверждено | Self-hosted model serving | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-008 | LiteLLM | BerriAI/litellm@не подтверждено | 2 | 02.09 | edition/version license не подтверждены | Model proxy/router; potential external provider adapter | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-009 | sqlite-vec | asg017/sqlite-vec@не подтверждено | 1/2 | 03.02 | не подтверждено | SQLite vector search | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-010 | LanceDB | lancedb/lancedb@не подтверждено | 1/2 | 03.03 | не подтверждено | Embedded/vector retrieval; mobile compatibility unproven | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-011 | Mem0 | mem0ai/mem0@не подтверждено | 1/2 | 03.04 | не подтверждено | Memory management/extraction | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-012 | Qdrant | qdrant/qdrant@не подтверждено | 2 | 03.05 | не подтверждено | Vector search service | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-013 | Milvus | milvus-io/milvus@не подтверждено | 2 | 03.06 | не подтверждено | Vector database | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-014 | pgvector | pgvector/pgvector@не подтверждено | 2 | 03.07 | не подтверждено | PostgreSQL vector extension | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-015 | LlamaIndex | run-llama/llama_index@не подтверждено | 1/2 | 03.08 | не подтверждено | Retrieval/index orchestration | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-016 | RAGFlow | infiniflow/ragflow@не подтверждено | 2 | 03.09 | edition/version license не подтверждены | RAG/document pipeline | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-017 | Temporal | temporalio/temporal@не подтверждено | 2 | 04.02 | не подтверждено | Durable workflow engine | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-018 | n8n | n8n-io/n8n@не подтверждено | 1/2 | 04.03 | source/edition license не подтверждены | Workflow automation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-019 | Node-RED | node-red/node-red@не подтверждено | 1/2 | 04.04 | не подтверждено | Event-driven automation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-020 | NATS | nats-io/nats-server@не подтверждено | 2 | 04.05 | не подтверждено | Messaging/event transport | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-021 | RabbitMQ | rabbitmq/rabbitmq-server@не подтверждено | 2 | 04.06 | не подтверждено | Message broker | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-022 | MCP Python SDK | modelcontextprotocol/python-sdk@exact release не подтверждено | 1/2 | 05.01 | Exact artifact license/notices не подтверждено | MCP protocol SDK; transport/invocation only, never Core trust or authorization | CANDIDATE — owner-selected family; exact release pending | [КАТАЛОГ][КАРТА][GLF-BLK-044] |
| GLF-CAN-023 | FastMCP | jlowin/fastmcp@не подтверждено | 1/2 | 05.02 | не подтверждено | MCP server/client tooling | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-024 | Apache APISIX | apache/apisix@не подтверждено | 2 | 05.03 | не подтверждено | API gateway | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-025 | Envoy | envoyproxy/envoy@не подтверждено | 2 | 05.04 | не подтверждено | Proxy/gateway/data plane | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-026 | Keycloak | keycloak/keycloak@не подтверждено | 2 | 06.07 | не подтверждено | Central identity provider | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-027 | Authentik | goauthentik/authentik@не подтверждено | 2 | 06.08 | edition/version license не подтверждены | Identity provider | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-028 | OpenBao | openbao/openbao@не подтверждено | 2 | 06.09 | не подтверждено | Secrets management | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-029 | OPA | open-policy-agent/opa@не подтверждено | 1/2 | 06.10 | не подтверждено | Policy evaluation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-030 | Casbin | casbin/casbin@не подтверждено | 1/2 | 06.11 | не подтверждено | Authorization policy library | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-031 | age | FiloSottile/age@не подтверждено | 1/2 | 06.12 | не подтверждено | File encryption format/tooling | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-032 | libsodium | jedisct1/libsodium@не подтверждено | 1/2 | 06.13 | не подтверждено | Cryptographic primitives | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-033 | SyncForge | Arsenoal/syncforge@не подтверждено | 1 | 07.05 | Apache-2.0 (catalogue metadata; release artifact unverified) | Kotlin Multiplatform offline sync; ACK/tombstone evaluation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-034 | Syncular | syncular/syncular@не подтверждено | 1/2 | 07.06 | Apache-2.0 (catalogue metadata; exact release unverified) | Offline-first sync engine; upstream self-hosted server requirement | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-035 | offline-sync-sdk | PyPI offline-sync-sdk@не подтверждено | 1 | 07.07 | MIT (PyPI metadata; source provenance unconfirmed) | Python SQLite outbox/gateway | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-036 | Syncthing | syncthing/syncthing@не подтверждено | 2 | 07.08 | MPL-2.0 (catalogue correction; exact release unverified) | File synchronization adapter | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-037 | libp2p | libp2p/go-libp2p@не подтверждено | 2 | 07.09 | не подтверждено | Peer-to-peer networking | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-038 | WebRTC | webrtc-mirror/webrtc@не подтверждено | 2 | 07.10 | не подтверждено | Real-time peer transport | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-039 | Headscale | juanfont/headscale@не подтверждено | 2 | 07.11 | не подтверждено | Self-hosted coordination for private networking | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-040 | Matrix Synapse | matrix-org/synapse@не подтверждено | 2 | 07.12 | не подтверждено | Federated messaging server | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-041 | restic | restic/restic@не подтверждено | 1/2 | 08.05 | BSD-2-Clause (catalogue correction; exact release unverified) | Owner-selected backup engine family for GLF-BLK-047; exact artifact/version pin remains unverified | CANDIDATE — exact release not pinned | [КАТАЛОГ][КАРТА][ADR-051] |
| GLF-CAN-042 | Kopia | kopia/kopia@не подтверждено | 1/2 | 08.06 | не подтверждено | Backup/snapshot tool | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-043 | BorgBackup | borgbackup/borg@не подтверждено | 1/2 | 08.07 | не подтверждено | Deduplicated backup tool | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-044 | MinIO | minio/minio@не подтверждено | 2 | 08.08 | source/edition license не подтверждены | Object storage | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-045 | Tauri window-state plugin | tauri-apps/plugins-workspace@2.5.1 (map reference; exact package repository/tag verification pending) | 1 | 09.10 | не подтверждено | Persist/restore window geometry, position and state | CANDIDATE | [КАРТА] |
| GLF-CAN-046 | Radix UI | radix-ui/primitives@не подтверждено | 1/2 | 09.11 | не подтверждено | Accessible React primitives | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-047 | shadcn/ui | shadcn-ui/ui@не подтверждено | 1/2 | 09.12 | not a single package license; component/source notices require review | React component source patterns | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-048 | Tailwind CSS | tailwindlabs/tailwindcss@не подтверждено | 1/2 | 09.13 | не подтверждено | Utility-first CSS styling | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-049 | Lucide | lucide-icons/lucide@не подтверждено | 1/2 | 09.14 | не подтверждено | Icon library | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-050 | Tabler Icons | tabler/tabler-icons@не подтверждено | 1/2 | 09.15 | не подтверждено | Icon library | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-051 | Phosphor Icons | phosphor-icons/core@не подтверждено | 1/2 | 09.16 | не подтверждено | Icon library | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-052 | Style Dictionary | amzn/style-dictionary@не подтверждено | 1/2 | 09.17 | не подтверждено | Design token transformation/build tooling | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-053 | Inter font | rsms/inter@не подтверждено | 1/2 | 09.18 | не подтверждено | UI typography | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-054 | JetBrains Mono | JetBrains/JetBrainsMono@не подтверждено | 1/2 | 09.19 | не подтверждено | Monospaced UI typography | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-055 | Vico | patrykandpatrick/vico@не подтверждено | 1/2 | 09.20 | не подтверждено | Native Android charts | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-056 | Recharts | recharts/recharts@не подтверждено | 1/2 | 09.21 | не подтверждено | React charts | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-057 | Chart.js | chartjs/Chart.js@не подтверждено | 1/2 | 09.22 | не подтверждено | Canvas/SVG charts | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-058 | TanStack Table | TanStack/table@не подтверждено | 1/2 | 09.23 | не подтверждено | Data table/headless table | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-059 | Whisper.cpp | ggml-org/whisper.cpp@не подтверждено | frozen until v1.0 | 10.01 | не подтверждено | Local speech-to-text | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-060 | sherpa-onnx | k2-fsa/sherpa-onnx@не подтверждено | frozen until v1.0 | 10.02 | не подтверждено | Local speech/audio inference | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-061 | OpenTelemetry Collector | open-telemetry/opentelemetry-collector@не подтверждено | 1/2 | 11.01 | не подтверждено | Telemetry collection/export | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-062 | Prometheus | prometheus/prometheus@не подтверждено | 2 | 11.02 | не подтверждено | Metrics collection | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-063 | Grafana | grafana/grafana@не подтверждено | 2 | 11.03 | edition/version license не подтверждены | Dashboards/observability | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-064 | Loki | grafana/loki@не подтверждено | 2 | 11.04 | edition/version license не подтверждены | Log aggregation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-065 | k6 | grafana/k6@не подтверждено | 1/2 | 11.05 | не подтверждено | Load/performance testing | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-066 | Testcontainers | testcontainers/testcontainers-java@не подтверждено | 1/2 | 11.06 | не подтверждено | Integration test infrastructure | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-067 | Renovate | renovatebot/renovate@не подтверждено | 1/2 | 00.01 | AGPL-3.0 (verify exact release/hosted offering) | Dependency update automation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-068 | Cosign | sigstore/cosign@не подтверждено | 1/2 | 12.03 | не подтверждено | Artifact signing/verification | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-069 | Podman | containers/podman@не подтверждено | 2 | 12.04 | не подтверждено | Container runtime for future server profile | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-070 | Ansible | ansible/ansible@не подтверждено | 2 | 12.05 | не подтверждено | Server configuration automation | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-071 | Caddy | caddyserver/caddy@не подтверждено | 2 | 12.06 | не подтверждено | Server reverse proxy/HTTPS termination | CANDIDATE | [КАТАЛОГ][КАРТА] |

| GLF-CAN-072 | kotlinx.serialization | Kotlin/kotlinx.serialization@не подтверждено | 1 | 09.24 | Apache-2.0 (catalogue metadata; exact release unverified) | Typed Kotlin serialization; possible contract payload/settings serializer | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-073 | Tink Java / Android | google/tink@не подтверждено | 1 | 06.15 | Apache-2.0 (catalogue metadata; exact release unverified) | Audited cryptographic primitives; envelope encryption candidate only | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-074 | Pydantic | pydantic/pydantic@2.14.4 (transitive pin recorded; source repo tag verification pending) | 1 | 01.08 | MIT (catalogue metadata) | Existing FastAPI transitive request/schema validation; direct dependency not selected | CANDIDATE | [КАТАЛОГ][REPO] |
| GLF-CAN-075 | structlog | hynek/structlog@не подтверждено | 1 | 11.07 | MIT OR Apache-2.0 (catalogue metadata; exact release unverified) | Structured local logging with redaction-friendly event fields | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-076 | Tenacity | jd/tenacity@не подтверждено | 1 | 04.07 | Apache-2.0 (catalogue metadata; exact release unverified) | Bounded retries for transient idempotent operations | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-077 | platformdirs | tox-dev/platformdirs@не подтверждено | 1 | 08.10 | MIT (catalogue metadata; exact release unverified) | Windows per-user config/state/data directory resolution | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-078 | pytest | pytest-dev/pytest@не подтверждено | 1 | 11.08 | MIT (catalogue metadata; exact release unverified) | Deterministic Python test runner; test-only, not runtime | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-079 | local-engine-router | rxxusp/local-engine-router@не подтверждено | 1 | 02.12 | MIT (catalogue metadata; exact tag unverified) | Optional local model process/router candidate | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-080 | AndroidX Gradle dependency locking / verification | Gradle build tooling@version не подтверждена | 1 | 00.02 | не подтверждено | Dependency lock and artifact verification controls | CANDIDATE | [КАРТА] |
| GLF-CAN-081 | Native platform credential vault APIs | Android Keystore / Windows DPAPI-CNG / Apple Keychain@version не подтверждена | 1/2 | 06.16 | не подтверждено; platform terms, OSS license not applicable | Native credential/key protection alternatives and adapters | CANDIDATE | [КАРТА] |

| GLF-CAN-082 | Dify | langgenius/dify@не подтверждено | 1/2 | 05.05 | не подтверждено | AI application/workflow platform; integration hub | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-083 | Compose Multiplatform | JetBrains/compose-multiplatform@не подтверждено | 1/2 | 09.25 | не подтверждено | Cross-platform UI framework; alternative to native AndroidX baseline | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-084 | Flutter | flutter/flutter@не подтверждено | 1/2 | 09.26 | не подтверждено | Cross-platform UI framework alternative | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-085 | fl_chart | imaNNeo/fl_chart@не подтверждено | 1/2 | 09.27 | не подтверждено | Flutter charting | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-086 | Whisper | openai/whisper@не подтверждено | frozen until v1.0 | 10.03 | не подтверждено | Speech-to-text model/software; model artifacts separately licensed | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-087 | Vosk | alphacep/vosk-api@не подтверждено | frozen until v1.0 | 10.04 | не подтверждено | Offline speech recognition | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-088 | Piper | OHF-Voice/piper1-gpl@не подтверждено | frozen until v1.0 | 10.05 | не подтверждено; exact version/license/voice assets require verification | Local text-to-speech | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-089 | Kermit | touchlab/Kermit@не подтверждено | 1/2 | 11.09 | не подтверждено | Kotlin logging facade | CANDIDATE | [КАТАЛОГ][КАРТА] |
| GLF-CAN-090 | Moby | moby/moby@не подтверждено | 2 | 12.08 | не подтверждено | Container engine candidate for future server profile | CANDIDATE | [КАТАЛОГ][КАРТА] |



| GLF-CAN-091 | Valkey | valkey-io/valkey@не подтверждено | 2 | 08.03 | не подтверждено для выбранной версии/редакции | Alternative ephemeral coordination store; evaluate separately from Redis; never durable authority | CANDIDATE | [КАРТА][ADR-0001] |
| GLF-CAN-092 | Maigret | soxoj/maigret@не подтверждено | gated | 13.03 | не подтверждено | OSINT username/source research adapter; no automated collection enabled | CANDIDATE | [КАТАЛОГ] |
| GLF-CAN-093 | Holehe | megadose/holehe@не подтверждено | gated | 13.03 | не подтверждено | Account-existence research tool; high-abuse capability; no automated use enabled | CANDIDATE | [КАТАЛОГ] |

| GLF-CAN-094 | SQLite FTS5 | sqlite/sqlite@same SQLite runtime family; exact deployed build not confirmed | 1/2 | 03.10 | SQLite public-domain project; exact extension/build evidence not confirmed | Local full-text search baseline for owner memory/knowledge before vector retrieval | CANDIDATE | [КАРТА][КАТАЛОГ] |
| GLF-CAN-095 | GitHub Actions reusable workflow kit | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 00.03 | Project license direction Apache-2.0; root LICENSE published; third-party audit in progress | Reusable CI workflow patterns for trusted build, verification, attestations and maintenance boundaries | CANDIDATE | [КАРТА][REPO] |
| GLF-CAN-096 | OpenTelemetry SDKs (Python / Java) | open-telemetry/opentelemetry-python + open-telemetry/opentelemetry-java@не подтверждено | 1/2 | 11.10 | не подтверждено для exact SDK artifacts/versions in repository evidence | Application instrumentation SDKs; local structured events and optional exporter adapters | CANDIDATE | [КАРТА][КАТАЛОГ] |
| ID | Название | Repo@version | Package / Stage | License | Capabilities | Status | Source |
|---|---|---|---|---|---|---|---|
| GLF-CAN-097 | OkHttp CertificatePinner | https://github.com/square/okhttp | 07/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | TLS pinning for Bridge (GLF-BLK-020); risk: Pin rotation, backup pin, minSdk 26. | CANDIDATE | [OWNER] |
| GLF-CAN-098 | pyhpke | https://github.com/dajiaji/pyhpke | 06/1,2 | MIT — не подтверждено для точного релиза/артефакта | Python HPKE RFC 9180 for Core (GLF-BLK-032); risk: Small maintainer base, test vectors, interoperability. | CANDIDATE | [OWNER] |
| GLF-CAN-099 | Bouncy Castle (bcprov) | bouncycastle/bc-java@exact artifact/version не подтверждено | 06.16/1 | Exact artifact license/notices не подтверждено | Ed25519 provider for Android API 26–32; direct instance; explicit software custody; no global provider registration | CANDIDATE — owner-selected family; exact artifact pending | [GLF-BLK-048] |
| GLF-CAN-100 | MarkItDown | https://github.com/microsoft/markitdown | 03/1,2 | MIT — не подтверждено для точного релиза/артефакта | PDF/DOCX/PPTX/XLSX/HTML to Markdown for RAG (GLF-BLK-046); risk: Prompt injection, sandboxing. | CANDIDATE | [OWNER] |
| GLF-CAN-102 | fastembed | https://github.com/qdrant/fastembed | 03/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | CPU embeddings via ONNX, paired with sqlite-vec; risk: Model-weight licensing/provenance, RAM and CPU. | CANDIDATE | [OWNER] |
| GLF-CAN-104 | RapidOCR | https://github.com/RapidAI/RapidOCR | 03/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | ONNX OCR, including Russian-language workloads; risk: Model weights; evaluate quality. Tesseract intentionally excluded. | CANDIDATE | [OWNER] |
| GLF-CAN-105 | pip-audit | https://github.com/pypa/pip-audit | 00/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | Vulnerability checks for Python lockfiles; risk: Advisory database coverage; non-blocking evaluation. | CANDIDATE | [OWNER] |
| GLF-CAN-106 | OSV-Scanner | https://github.com/google/osv-scanner | 00/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | Cross-ecosystem vulnerability scanning; risk: Advisory database coverage; overlap with pip-audit. | CANDIDATE | [OWNER] |
| GLF-CAN-107 | Syft + Grype | https://github.com/anchore/syft ; https://github.com/anchore/grype | 00/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | SBOM generation and vulnerability scanning; risk: Compare with CycloneDX toolchain; network/advisory dependencies. | CANDIDATE | [OWNER] |
| GLF-CAN-108 | cargo-deny | https://github.com/EmbarkStudios/cargo-deny | 00/1,2 | MIT OR Apache-2.0 — не подтверждено для точного релиза/артефакта | Rust license/advisory/source policy checks; risk: Policy must follow LICENSE_POLICY.md. | CANDIDATE | [OWNER] |
| GLF-CAN-109 | ScanCode Toolkit | https://github.com/aboutcode-org/scancode-toolkit | 00/1,2 | Apache-2.0 for toolkit; detection-data licensing not confirmed — не подтверждено для точного релиза/артефакта | License evidence and package/source analysis; risk: Heavy tool; output is evidence, not legal advice. | CANDIDATE | [OWNER] |
| GLF-CAN-110 | zizmor | https://github.com/zizmorcore/zizmor | 00/1,2 | MIT — не подтверждено для точного релиза/артефакта | Static security analysis for GitHub Actions workflows; risk: Canonical upstream URL/repository location must be verified. | CANDIDATE | [OWNER] |
| GLF-CAN-111 | actionlint | https://github.com/rhysd/actionlint | 00/1,2 | MIT — не подтверждено для точного релиза/артефакта | GitHub Actions workflow syntax linting; risk: Complements zizmor; distinct lint/security roles. | CANDIDATE | [OWNER] |
| GLF-CAN-112 | Maestro | https://github.com/mobile-dev-inc/maestro | 11/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | Android end-to-end UI flow testing; risk: Separate emulator test lane; local CLI evaluation. | CANDIDATE | [OWNER] |
| GLF-CAN-113 | tauri-driver | https://github.com/tauri-apps/tauri | 11/1,2 | Apache-2.0 OR MIT — не подтверждено для точного релиза/артефакта | Desktop end-to-end automation/WebDriver integration; risk: Windows Edge WebDriver compatibility and version pinning. | CANDIDATE | [OWNER] |
| GLF-CAN-114 | Paparazzi | https://github.com/cashapp/paparazzi | 09/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | JVM screenshot tests for Compose UI; risk: Compatibility with Compose 1.7.7 and Kotlin 2.0.21; Roborazzi explicitly excluded. | CANDIDATE | [OWNER] |
| GLF-CAN-115 | LeakCanary | https://github.com/square/leakcanary | 11/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | Android memory-leak detection for development/debug; risk: Debug-only integration; avoid release dependency. | CANDIDATE | [OWNER] |
| GLF-CAN-116 | Storybook | https://github.com/storybookjs/storybook | 09/1,2 | MIT — не подтверждено для точного релиза/артефакта | Desktop design-system component development/documentation; risk: Large development dependency tree; lockfile pinning. | CANDIDATE | [OWNER] |
| GLF-CAN-117 | i18next + react-i18next | https://github.com/i18next/i18next | 09/1,2 | MIT — не подтверждено для точного релиза/артефакта | RU/EN localization for React UI; risk: Bundle translation resources locally. | CANDIDATE | [OWNER] |
| GLF-CAN-118 | react-hook-form | https://github.com/react-hook-form/react-hook-form | 09/1,2 | MIT — не подтверждено для точного релиза/артефакта | React form state and validation; risk: Never handle or persist private keys in React forms. | CANDIDATE | [OWNER] |
| GLF-CAN-119 | clsx | https://github.com/lukeed/clsx | 09/1,2 | MIT — не подтверждено для точного релиза/артефакта | Conditional class-name utility; risk: Low technical risk; verify exact pinned release if evaluated. | CANDIDATE | [OWNER] |
| GLF-CAN-120 | tauri-plugin-notification + tauri-plugin-autostart | https://github.com/tauri-apps/plugins-workspace | 09/1,2 | Apache-2.0 OR MIT — не подтверждено для точного релиза/артефакта | Desktop notifications and optional autostart; risk: Permission scope; autostart must be explicit opt-in. | CANDIDATE | [OWNER] |
| GLF-CAN-121 | AndroidX DataStore | https://developer.android.com/jetpack/androidx/releases/datastore | 09/1,2 | Apache-2.0 — не подтверждено для точного релиза/артефакта | Non-secret Android application settings; risk: Secrets remain in Android Keystore; DataStore is not secret storage. | CANDIDATE | [OWNER] |
| GLF-CAN-122 | uuid-utils UUIDv7 | https://github.com/aminalaee/uuid-utils | 01/1,2 | BSD-3-Clause — не подтверждено для точного релиза/артефакта | Time-sortable UUIDv7 identifiers; risk: Identifier-format compatibility; evaluate future standard-library UUIDv7. | CANDIDATE | [OWNER] |
| GLF-CAN-123 | filelock | https://github.com/tox-dev/filelock | 01/1,2 | Unlicense — не подтверждено для точного релиза/артефакта | Cross-platform file locking; risk: Does not replace SQLite transactions. | CANDIDATE | [OWNER] |
| GLF-CAN-124 | EditorConfig | https://github.com/editorconfig | 00/1,2 | MIT-style; exact repository license evidence not confirmed — не подтверждено для точного релиза/артефакта | Shared whitespace and encoding rules; risk: Low risk; verify canonical implementation/distribution. | CANDIDATE | [OWNER] |

| GLF-CAN-125 | rfc9180-py | PyPI: https://pypi.org/project/rfc9180-py/ | 1/2 | 06.17 | не подтверждено — verify PyPI metadata, source provenance and release license | Python HPKE implementation for RFC 9180; compare with pyhpke as a competing implementation for the GLF-BLK-032 HPKE primitive | CANDIDATE | [OWNER] |
| GLF-CAN-126 | hpke-http | PyPI: https://pypi.org/project/hpke-http/ | 1/2 | 07.13 | не подтверждено — verify PyPI metadata, source provenance and release license | HTTP-layer E2EE middleware for FastAPI/aiohttp/httpx; a distinct transport/middleware slot, not an HPKE primitive and not a replacement for pyhpke or rfc9180-py | CANDIDATE | [OWNER] |
| GLF-CAN-128 | docfold | PyPI: https://pypi.org/project/docfold/ | 1/2 | 11.11 | не подтверждено — verify PyPI metadata, source provenance and release license | Evaluation harness for comparing OCR/document parsing engines; evaluation tooling only, not a runtime dependency | CANDIDATE | [OWNER] |
| GLF-CAN-129 | Mnemosyne (mnemosyne-rag) | PyPI: https://pypi.org/project/mnemosyne-rag/ | 2 | 03.11 | не подтверждено — verify PyPI metadata, source provenance and release license | Alternative local RAG stack (LangChain + FAISS + Ollama); compare against sqlite-vec + fastembed before ADR-046; not selected | CANDIDATE | [OWNER] |
| GLF-CAN-130 | Theme Profile Boundary | Project-owned architecture contract; no external provider/repository selected | 1/2 | 09.05 | Not applicable to a conceptual contract; no external dependency selected | Separate shared token source from base, personal/test, dark and high-contrast theme profiles; prevent personal/test palette leakage into public-facing UI. No theme compiler or runtime provider selected. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-131 | Semantic Status Projection | Project-owned architecture contract; no external provider/repository selected | 1/2 | 09.05 | Not applicable to a conceptual contract; no external dependency selected | Project authoritative Mother Core states into consistent text labels, icons and semantic color roles across Android and Desktop; UI presentation does not create or alter authority. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-132 | Operation Lifecycle Presentation Adapter | Project-owned architecture contract; no external provider/repository selected | 1/2 | 04.01 / 09.05 | Not applicable to a conceptual contract; no external dependency selected | Map Durable Operation Log, Android Outbox and Bridge events to pending-send, sent, accepted, acknowledged, failed and recovery-required presentation; preserve authoritative ACK/idempotency semantics. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-133 | Approval-to-Core Binding Contract | Project-owned architecture contract; no external provider/repository selected | 1/2 | 06.17 / 09.05 | Not applicable to a conceptual contract; no external dependency selected | Bind ApprovalCard confirmation to exact Core policy decision, operation identity, target, arguments and consequence; UI interaction alone never grants permission. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-134 | Cross-platform Token Binding Contract | Project-owned architecture contract; no external provider/repository selected | 1/2 | 09.05 | Not applicable to a conceptual contract; no external dependency selected | Specify tokens.json role mapping, version compatibility and missing-token behavior for Android and Tauri/React; does not select a compiler or platform provider. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-135 | Accessibility Evidence Matrix | Project-owned architecture contract; no external provider/repository selected | 1/2 | 09.05 | Not applicable to a conceptual contract; no external dependency selected | Trace token/component/platform checks and evidence; distinguish automated HEX-pair calculations from rendered UI, assistive technology and native accessibility evidence. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-136 | Error & Recovery Presentation Contract | Project-owned architecture contract; no external provider/repository selected | 1/2 | 04.01 / 09.05 | Not applicable to a conceptual contract; no external dependency selected | Map Core/Bridge failures to user messages and safe actions; distinguish transient/permanent failures, retry eligibility, idempotent replay and verified recovery. | CANDIDATE | [OWNER][PROPOSED] |
| GLF-CAN-137 | Localization & Dynamic Layout Contract | Project-owned architecture contract; no external provider/repository selected | 1/2 | 09.05 | Not applicable to a conceptual contract; no external dependency selected | Specify localization, long-text, font scaling and responsive behavior for statuses, confirmation controls and warnings; no localization provider selected. | CANDIDATE | [OWNER][PROPOSED] |

| GLF-CAN-140 | taskito | Upstream/repository not confirmed in ADR-0034 | 04/1,2 | не подтверждено | Workflow task scheduling; selected capability has a separate REGISTERED block; exact upstream, release and license remain open | CANDIDATE | [OWNER][ADR-0034] |
| GLF-CAN-141 | pulse-queue | Upstream/repository not confirmed | 04/1,2 | не подтверждено | Alternative queue candidate; explicitly unselected by owner | CANDIDATE | [КАТАЛОГ] |

| GLF-CAN-142 | Python keyring | https://github.com/jaraco/keyring | 06/1,2 | MIT metadata; exact release/backend licenses not confirmed | OS credential-store adapter; selected family has a separate REGISTERED block; exact release/provenance/backend license evidence pending | CANDIDATE | [OWNER][ADR-0036] |
| GLF-CAN-143 | tauri-plugin-secure-store | Canonical upstream/repository not confirmed in ADR-0037 | 06/1,2 | не подтверждено | Tauri secure-store adapter; selected capability has a separate REGISTERED block; upstream/artifact/license evidence pending | CANDIDATE | [OWNER][ADR-0037] |
> **Owner exclusions:** GLF-CAN-127 (Occular-OCR) is intentionally not allocated or listed: model weights use Modified AI Pubs OpenRAIL-M, which the owner has determined incompatible with the project's Apache-2.0 direction. Tesseract is also intentionally excluded per owner direction; RapidOCR remains the OCR candidate. These exclusions are not candidate records and must not be reintroduced by catalogue synchronization.



**Candidate boundary:** WS13–WS16 are frozen for production/implementation. Maigret and Holehe are individually inventoried as gated research candidates only; they are not authorized for automated collection. Voice/multimodal entries are later-gated research candidates, not Stage 1 or Stage 2 implementation selections.


## Block-level mandatory metadata detail

The compact B-table is the required index. The following trace tables supply the remaining mandatory per-block fields without expanding the index into an unreadable 10+ column table. A range applies only to the listed IDs.

### Platforms, offline/local behavior and resource profile

| Block ID(s) | Platforms / deployment | Offline / local behavior | Resource notes |
|---|---|---|---|
| GLF-BLK-001–002 | Server-hosted Mother Core runtime; authenticated Android and Server Desktop clients | Mother Core API is the single shared authority; Core Lite is dev/test-only and not a product server | Runtime resource benchmarks and server sizing not confirmed |
| GLF-BLK-003–004 | Windows Server Desktop client; Tauri webview shell | Local UI only; no authority in renderer; authenticated Bridge/API to Mother Core | UI/runtime footprint benchmark not confirmed |
| GLF-BLK-005 | Windows Core Lite host | Local SQLite file; offline from external network; one host owns writes | Single-host DB; schema and WAL/disk resource limits not benchmarked here |
| GLF-BLK-006–007 | Mother Core authoritative persistence and transient coordination | PostgreSQL is authoritative from the current topology; client SQLite is local-only; Redis complements PostgreSQL for ephemeral coordination. |
| GLF-BLK-008–014 | Android client; Android API/minSdk 26 context from ADR-0022 | UI and local presentation operate device-side; no authority for shared state | Compose adds runtime/APK size; ADR-0022 requires measurement on Realme 8i 4 GB RAM; benchmark evidence not confirmed |
| GLF-BLK-015–016 | Python 3.12 server-hosted Mother Core | Core-owned owner authentication and signature verification; no external identity provider required | Argon2id uses 64 MiB per verification; two-slot gate caps hash memory at about 128 MiB excluding process overhead; cryptography cost not benchmarked |
| GLF-BLK-017–019 | Android + Server Desktop clients; central Mother Core identity authority | Signing keys remain device-local/protected; bearer sessions are not durable identity; Core owns session and permission authority | Lightweight signature operations; key-store latency and hardware compatibility evidence not confirmed |
| GLF-BLK-020–023 | Authenticated transport, offline operation delivery and authority boundary | OkHttp CertificatePinner is selected for Android; Bridge/API authenticates to Mother Core; durable Operation Log and client outbox preserve protocol semantics. |
| GLF-BLK-024 | Core domain boundary, Windows Stage 1 and server Stage 2 | Valid with zero model adapters; deterministic Core does not require network/model access | Router overhead and adapter latency not benchmarked |
| GLF-BLK-025 | Optional local adapter; desktop/Android platform target depends on approved build | Local inference only; disabled unless explicitly configured and resource/license gates pass | Android target around 1B parameters; Qwen 1.5B is conditional exception; device memory/thermal/battery evidence not confirmed |
| GLF-BLK-026–028 | Server-hosted Mother Core model runtime | Self-hosted local network runtime behind Model Router; external APIs disabled by default | Qwen2.5-14B Q4_K_M estimated about 9 GB in ADR-0001; concurrent workloads depend on measured RAM/VRAM/CPU/GPU; current capacity proof not confirmed |
| GLF-BLK-029 | Android-local optional inference | On-device; no server authority; disabled unless resource gates pass | Exact model memory/thermal/battery measurements not confirmed |
| GLF-BLK-030–031 | Windows release build and GitHub release pipeline for Core Lite dev/test harness artifacts | Offline verification possible after artifact/signature/public key are available; signed package does not establish product authority or production release | Release packaging/signing runtime and artifact-size benchmarks not confirmed |
| GLF-BLK-032–033 | Android + Server Desktop authenticated clients of Mother Core | Ciphertext-only transport; selected conversation sync only; plaintext analysis requires separate one-time consent | Ciphertext/message payload cap 1 MiB; crypto throughput, battery and key-rotation benchmarks not confirmed |
| GLF-BLK-034–035 | Owner-controlled authoritative memory and recovery | Mother Core owns shared memory; SQLite is permitted client-local cache/drafts/outbox; encrypted backup/restore protects data; excludes vector DB/RAG and automatic extraction. |
| GLF-BLK-036–040 | Core Lite development/test harness and Windows client shell | Loopback-only harness model settings/health; no product authority, external endpoint or cloud fallback | Bounded restart and settings size are defined in ADR-0023; measured resource/latency evidence not confirmed |

### Requirements, replacement and complement mapping

| Block ID(s) | Requirements addressed | Existing candidates/components replaced or complemented |
|---|---|---|
| GLF-BLK-001–005 | ADR-0010/0011; Mother Core authority with client-local SQLite only | Server-hosted Mother Core is the sole shared authority; Core Lite/SQLite is dev/test harness only |
| GLF-BLK-006–007 | Project-wide durable authority and transient coordination | PostgreSQL replaces Stage 1 SQLite for shared persistence; Redis/Valkey complements PostgreSQL for ephemeral coordination and must not replace durable records. |
| GLF-BLK-008–014 | Native Android presentation and lifecycle | Compose/Material/Navigation replace the bespoke Views/navigation direction; AndroidX components complement the existing Kotlin client and do not add a second UI framework. |
| GLF-BLK-015–019 | Owner authentication, device identity and key protection | Argon2id replaces custom/weak password hashing; cryptography provides the selected Ed25519 verifier; platform vaults complement key handling. No key migration/export is authorized. |
| GLF-BLK-020–023 | Authenticated transport, offline operation delivery and authority boundary | TLS/pinning complements Bridge; durable Operation Log and Android outbox preserve protocol semantics; no SyncForge/Syncular/offline-sync-sdk candidate is selected as a replacement. |
| GLF-BLK-024–029 | Provider-independent inference and optional model capability | Model Router replaces direct provider calls from domain services; llama.cpp is optional local adapter; Ollama/Qwen are project-wide server runtime/model blocks, not a second authority. |
| GLF-BLK-030–031 | Authenticated update/release artifacts | Reuses Tauri signer and rsign2; explicitly rejects unsigned CI artifacts and creating a second signing key. |
| GLF-BLK-032–033 | Private chat transport, selected sync and typed wire compatibility | Adds chat-specific contract shapes to Contracts v1; does not replace general operation/idempotency semantics. |
| GLF-BLK-034–035 | Owner-controlled persistent memory and recovery | Reuses SQLite and existing encrypted backup archive; explicitly excludes vector DB/RAG and automatic extraction. |
| GLF-BLK-036–040 | Safe owner-managed local model settings | Reuses ModelEnvironment, CoreSupervisor, owner command guards and atomic replacement; avoids a new HTTP client, storage plugin or custom endpoint parser. |

### Evidence and provenance per selected block

| Block ID(s) | Documentary evidence | Test evidence | Benchmark evidence | Real deployment evidence | Provenance |
|---|---|---|---|---|---|
| GLF-BLK-001–007 | ADR-0001, 0010, 0011, 0015 | ADRs define validation/adapter tests; executed run evidence not linked in this registry | Not confirmed | Stage 1 architecture selected; project deployment not confirmed | Owner-accepted ADRs; 2026-12-04 to 2026-12-06 |
| GLF-BLK-008–014 | ADR-0002, 0022; exact versions listed in ADR-0022 | ADR-0022 specifies Compose navigation/note UI tests and CI compile/test gates; passing run evidence not linked | Physical-device performance explicitly not claimed in ADR-0022 | UI foundation selected; physical-device acceptance not confirmed | Owner-accepted ADR-0022; 2026-12-14 |
| GLF-BLK-015–019 | ADR-0013, 0016; exact Argon2/cryptography versions and parameters in ADR-0016 | ADR-0016 specifies password/session/concurrency/security test categories; passing run evidence not linked | Argon2 memory bound documented; no latency benchmark supplied | Implementation/deployment state not inferred from ADR acceptance | Owner-accepted ADR-0013/0016; 2026-12-06 |
| GLF-BLK-020–023 | ADR-0002, 0012, 0013, 0015 | Protocol validation categories described; end-to-end evidence not confirmed | Not confirmed | Local Bridge deployment/acceptance not confirmed by this registry | Owner-accepted ADRs; 2026-12-06 |
| GLF-BLK-024–029 | ADR-0001, 0014, 0015 | Deterministic no-model and adapter test requirements described; passing CI evidence not linked | Qwen size estimate appears in ADR-0001; current hardware capacity benchmark not confirmed | Ollama/model deployment not confirmed | Owner-accepted ADR-0001/0014; 2026-12-04 to 2026-12-06 |
| GLF-BLK-030–031 | ADR-0024; rsign2 0.6.6 explicitly referenced | Packaging/workflow tests specified; protected signing run is explicitly a later release acceptance gate | Not confirmed | Signed Core Lite production release not confirmed | Owner-accepted ADR-0024; 2026-12-14 |
| GLF-BLK-032–033 | ADR-0020, 0026; Contracts v1 and JSON Schema | Positive/negative contract fixtures described; runtime E2EE and API test pass evidence not confirmed | Not confirmed | Chat runtime deployment not confirmed | Owner decision recorded in ADR-0020/0026; 2026-12-14 |
| GLF-BLK-034–035 | ADR-0028; schema migration v20 and existing encrypted backup archive described | ADR-0028 states regression tests verify memory/version backup/restore; exact CI run evidence not linked | Restore time/size benchmark not confirmed | Live DB encryption explicitly absent; production restore drill not confirmed | Owner-accepted ADR-0028; 2026-12-14 |
| GLF-BLK-036–040 | ADR-0023; PR #475 is identified as prerequisite | Rust/Python/Desktop test categories described in ADR-0023; passing run evidence not linked | Health-check latency/restart resource benchmark not confirmed | Protected model runtime deployment not confirmed | Owner-accepted ADR-0023; 2026-12-14 |

**Candidate evidence rule:** GLF-CAN-001–090 have only catalogue/map discovery provenance unless a specific row says otherwise. Exact platform compatibility, offline behavior, resource use, tests, benchmarks and deployments are **не подтверждено** until a source-specific review or proof exists. Candidate rows do not inherit evidence from a similarly named registered block.

## C) Requirements coverage

| Requirement | Block(s) | Status |
|---|---|---|
| Server-hosted Mother Core is the sole shared authority; Android and Server Desktop are authenticated clients | GLF-BLK-001, 002, 006, 041 | COVERED_BY_BLOCK |
| Stage 1 / Stage 2 are architecture/deployment labels; both use Mother Core authority and PostgreSQL persistence | GLF-BLK-001, 002, 006 | COVERED_BY_BLOCK |
| Desktop shell must not own business authority | GLF-BLK-003, 004 | COVERED_BY_BLOCK |
| Native Android UI and lifecycle-safe presentation | GLF-BLK-008–014 | COVERED_BY_BLOCK |
| Owner password hashing and device signature verification | GLF-BLK-015–017 | COVERED_BY_BLOCK |
| Protected device private keys | GLF-BLK-018, 019 | COVERED_BY_BLOCK |
| Authenticated transport and certificate pinning | GLF-BLK-020 | COVERED_BY_BLOCK |
| Durable offline operation semantics and reconciliation | GLF-BLK-021, 022, 023 | COVERED_BY_BLOCK |
| Mandatory provider-neutral Model Router; no mandatory LLM | GLF-BLK-024 | COVERED_BY_BLOCK |
| Optional local inference | GLF-BLK-025, 029 | COVERED_BY_BLOCK |
| Server-hosted Mother Core inference runtime and model profiles | GLF-BLK-026–028 | COVERED_BY_BLOCK |
| Signed Core Lite release candidate | GLF-BLK-030, 031 | COVERED_BY_BLOCK |
| Ciphertext-only chat contract and device-scoped key envelopes | GLF-BLK-032, 033 | NEEDS_ADR |
| Owner-managed persistent memory with version history | GLF-BLK-034 | COVERED_BY_BLOCK |
| Encrypted backup/restore with verifiable recovery | GLF-BLK-035 | COVERED_BY_BLOCK |
| Exact Android pinning component selected; exact artifact/version and server TLS deployment profile remain evidence gates | GLF-BLK-020, 043 | PARTIAL |
| Audited HPKE/AES implementation and Android API compatibility | none | GAP |
| Exact PostgreSQL/Ollama/Redis release pins and tested migration/deployment profile | GLF-BLK-006, 007, 026 | GAP |
| Exact Qwen model artifact digests, tokenizer/config/NOTICE and reproducible weight provenance | GLF-BLK-027–029 | GAP |
| Central Mother Core identity implementation and lifecycle evidence | GLF-BLK-041 | COVERED_BY_BLOCK |
| MCP Python SDK and Core-owned trust/authorization boundary | GLF-BLK-044 | COVERED_BY_BLOCK |
| Voice/STT/TTS runtime | none | GAP (not selected; outside current implementation scope) |
| OpenTelemetry SDK + structlog with redaction, retention and consent | GLF-BLK-045 | COVERED_BY_BLOCK |
| Production readiness / actual deployment evidence | none | GAP |

A `COVERED_BY_BLOCK` entry means an accepted architecture block addresses the requirement. It is not evidence that implementation or acceptance tests have passed.

## D) Duplicates and conflicts

- **One entry for one capability:** Compose UI, Material 3, Navigation Compose, Activity Compose, Lifecycle Runtime Compose and ViewModel are separate packages with separate capabilities, not duplicate UI frameworks.
- **Model runtime overlap:** llama.cpp and Ollama both provide inference runtimes, but their ADR-defined scopes differ (optional local adapter vs Stage 2 server runtime). Retain both; mark capability overlap, not duplication.
- **SQLite/PostgreSQL:** distinct authority boundaries. PostgreSQL is the authoritative Mother Core store; SQLite is limited to client-local cache/drafts/outbox and isolated Core Lite dev/test harness data. No stage-based authority handoff exists.
- **Redis/Valkey:** alternative implementations of ephemeral coordination; one logical block entry, no durable authority role.
- **Cryptography:** Ed25519 identity signatures and AES/HPKE message encryption are distinct purposes. Never reuse Ed25519 signing keys as encryption keys.
- **Candidate duplication:** SyncForge, Syncular and offline-sync-sdk overlap offline-sync capabilities; remain separate candidates for comparative evaluation and do not replace accepted operation semantics.
- **Vector retrieval candidates:** sqlite-vec, LanceDB, Qdrant, Milvus and pgvector remain unselected. SQLite FTS5 is the selected lexical baseline; vector DB consideration requires prior need-evidence.
- **Catalog vs ADR:** the catalogue's broad list is not promoted to REGISTERED merely because the Cross-stage Map calls it an integration track.
- **Topology reconciliation:** Mother Core is the sole shared authority for all applicable architecture/deployment labels. Core Lite + SQLite is dev/test-only. Older statements that describe Core Lite as product authority are superseded by ADR-0010 and the 2026-12-15 owner clarification.
- **Potential licence conflict:** Ansible (GPL-3.0-or-later) and k6 (AGPL-3.0) are catalogue candidates only; their inclusion does not authorize dependency adoption under the project's Apache-2.0 distribution model.

## E) Risks

1. **Apache-2.0 compatibility:** project license is Apache-2.0 [ADR-0007]. MIT, BSD, ISC, Apache-2.0 and public-domain components are generally permissive, but every exact version, transitive dependency, NOTICE and distribution artifact still needs a license audit. OR-dual licenses require selecting and recording the chosen option. GPL/AGPL candidates need separate legal review and may be incompatible with intended distribution.
2. **Model license is not runtime license:** Ollama/llama.cpp code licenses do not determine Qwen weight terms. Preserve exact model snapshot, digest, tokenizer/config, model card, license and NOTICE for each distributed or deployed artifact.
3. **Cryptographic implementation gap:** ADR-0020/0026 name algorithms but deliberately do not choose an audited HPKE implementation. No custom crypto. Until a compatible library and API support matrix are reviewed, this remains NEEDS_ADR/GAP.
4. **TLS implementation evidence:** Android pinning component is owner-selected; exact artifact, pin values, server TLS profile and physical-device validation remain evidence gates.
5. **Authority boundary:** Mother Core is the only shared authority; Core Lite and client-local stores are non-authoritative.
6. **Architecture-label boundary:** Stage 1/Stage 2 are labels, not project phases. Mother Core remains the authority; no Core Lite-to-Mother authority promotion or silent failover is permitted.
7. **Maintenance/version drift:** several selected blocks have only major/minor pins or no exact patch. Lockfile verification and upgrade policy remain required.
8. **Evidence quality:** ADR acceptance proves a decision, not a benchmark or real deployment. Physical-device, load, restore, key-recovery and protected-release evidence must be separately produced.
9. **Data at rest:** ADR-0028 explicitly states live SQLite is not encrypted at rest by that change; encrypted backup is not live-database encryption.
10. **Workstream scope:** WS13–WS16 and RRS are excluded and remain untouched.

## F) NEEDS_ADR / decision queue

The following items are not approved dependencies and must not be represented as such:

1. **TLS and certificate pinning:** Android OkHttp CertificatePinner is owner-selected; intermediate certificate, backup pin, bounded rotation and fail-closed kill switch remain evidence gates. Server TLS deployment profile remains under GLF-BLK-043.
2. **Chat E2EE library:** choose an audited implementation of AES-256-GCM and HPKE X25519/HKDF-SHA256/AES-128-GCM; confirm Android API support, key lifecycle, rotation, backup/recovery and license. ADR-0020/0026 explicitly prohibit custom crypto and defer the library choice.
3. **Stage 2 Redis vs Valkey:** ADRs permit Redis/Valkey as optional ephemeral coordination but do not select one exact implementation/version for deployment.
4. **Exact PostgreSQL and Ollama pins:** architecture choices exist, but release pins, deployment profile and server verification are not fixed.
5. **Model artifact lock:** full immutable Qwen digests and exact model-license/NOTICE evidence are missing; no mutable tag alone is a reproducible artifact pin.
6. **Central Mother identity implementation:** owner-selected Core-owned identity is recorded; concrete implementation/version and lifecycle evidence remain open, not a Stage 2 migration decision.

No ADR numbers are assigned here. This list only identifies decisions that need a future focused ADR or an explicitly authorized selection record.

## G) Missing for an ideal registry

- [НЕТ ДАННЫХ] one canonical, owner-maintained complete selected-block list covering every stage.
- Authoritative package sub-number taxonomy for `WW.PP`; this registry uses clearly marked local grouping numbers.
- Exact commit/tag and immutable artifact digest for every selected upstream dependency.
- A machine-verifiable direct/transitive license ledger, SPDX identifiers, NOTICE inventory and SBOM links for exact release artifacts.
- Exact versions for Python patch, FastAPI, Tauri, React, SQLite, PostgreSQL, Redis/Valkey, Ollama, llama.cpp and AndroidX ViewModel.
- Full Qwen model snapshot hashes, quantization artifacts, tokenizer/config provenance and per-artifact license proof.
- Test evidence links and reproducible benchmark data (Windows host, Android reference device, memory/CPU/thermal/battery, startup, latency and storage).
- Deployment and restore evidence for the server-hosted Mother Core, PostgreSQL, identity lifecycle and backup recovery.
- Evidence linking each accepted block to current executable implementation paths and passing CI jobs; ADR acceptance alone is not implementation proof.

## Evidence and provenance index

| Source | What it establishes |
|---|---|
| [ADR-0001] `docs/architecture/adr/0001-mvp-stack-and-models.md` | Python/FastAPI, PostgreSQL, Redis ephemeral-only, Ollama, Qwen profiles, optional llama.cpp and model metadata |
| [ADR-0002] `docs/architecture/adr/0002-python-backend-kotlin-android-client.md` | Python backend/Kotlin Android boundary, Compose, HTTPS/SSE/WebSocket, platform APIs |
| [ADR-0007 decision 39] `docs/architecture/adr/0007-core-server-bridge-security-release-decisions.md` and `LICENSE_POLICY.md` | Apache-2.0 project-license direction; repository LICENSE file is not present in the inspected tree |
| [ADR-0010] `docs/architecture/adr/0010-stage1-authority-model.md` | Server-hosted Mother Core authority; Android/Server Desktop authenticated clients; Core Lite dev/test harness only |
| [ADR-0011] `docs/architecture/adr/0011-core-lite-profile.md` | Windows Core Lite + SQLite dev/test harness profile only; not product authority |
| [ADR-0012] `docs/architecture/adr/0012-offline-sync-protocol.md` | Operation Log, idempotency, durable ACK, tombstones, PostgreSQL/Redis boundary |
| [ADR-0013] `docs/architecture/adr/0013-device-pairing-and-session-model.md` | QR, Ed25519, TLS/pinning, device sessions and platform key protection |
| [ADR-0014] `docs/architecture/adr/0014-model-router-boundary.md` | Mandatory Model Router, optional llama.cpp, Stage 2 Qwen/Ollama |
| [ADR-0015] `docs/architecture/adr/0015-temporary-component-policy.md` | Temporary/permanent adapter classification; architecture/deployment label and replacement policy |
| [ADR-0016] `docs/architecture/adr/0016-stage1-owner-authentication-cryptography.md` | argon2-cffi 25.1.0 and cryptography 46.0.3; direct/transitive license evidence |
| [ADR-0020] `docs/architecture/adr/0020-stage1-android-chat-authority-consent-lifecycle.md` | Chat authority, selected sync, consent, E2EE algorithm constraints and key separation |
| [ADR-0022] `docs/architecture/adr/0022-android-compose-ui-foundation.md` | Exact Compose/Material/Navigation/Activity/Lifecycle versions and UI selection |
| [ADR-0023] `docs/architecture/adr/0023-desktop-local-model-settings.md` | Existing ModelEnvironment/CoreSupervisor/owner-auth/atomic-write reuse; no new external block selected |
| [ADR-0024] `docs/architecture/adr/0024-signed-core-lite-candidate.md` | Existing Tauri signer, rsign2 0.6.6, deterministic Core Lite release candidate |
| [ADR-0026] `docs/architecture/adr/0026-chat-bridge-wire-contract.md` | Contracts v1 / JSON Schema, chat wire shapes, bounded operations, algorithm identifiers |
| [ADR-0028] `docs/architecture/adr/0028-owner-managed-memory-v01.md` | SQLite owner memory, versioning, encrypted backup inclusion and at-rest limitation |
| [КАРТА] `docs/governance/CROSS_STAGE_REUSABLE_BLOCK_INTEGRATION_MAP.md` | Workstreams 00–16, shortlist, reusable blocks and candidate disposition |
| [КАРТА] `docs/governance/OWNER_ARCHITECTURE_BLOCKS_INTEGRATION.md` | Existing artifact reuse, conflicts and governance process |
| [КАТАЛОГ] `OSS_COMPONENT_CATALOG.md` | Candidate inventory and explicit candidate/license caveats |
| [REPO] dependency manifests/lockfiles | Exact installed versions and package hashes where present; each pin must be independently checked against the current default branch before release |

## Provenance

- **Source of record:** merged controlling ADRs with explicit owner decisions, OSS catalogue and two architecture-block maps in this repository.
- **Proposed by:** repository owner direction in the current task; no external contributor attribution inferred.
- **Registration date:** 2026-12-15.
- **Method:** static repository review and cross-reference; no code, dependency, runtime or platform changes were made.
- **Evidence limitation:** this registry does not claim independent upstream release/license verification beyond the facts explicitly recorded in the cited ADR/catalogue. Unverified facts remain marked.


## H) Subprojects — coverage map

This section maps every top-level workstream in `SUBPROJECTS.md` to registered blocks, candidate blocks and explicit decision gaps. It is a coverage index, not a declaration that every WBS leaf is implemented. `GAP_CODE` is used only where the repository has no reusable block and no pending decision that covers the capability; no confirmed `GAP_CODE` is asserted by this inventory. Frozen WS13–WS16 remain frozen.

| SUBPROJECTS.md | Registered blocks covering it | Candidate / unverified blocks | Status and remaining GAP / NEEDS_ADR |
|---|---|---|---|
| 00 Project Governance | GLF-BLK-030–031 (signed release path); registry rules and provenance | GLF-CAN-067 Renovate; GLF-CAN-068 Cosign; GLF-CAN-080 Gradle locking; GLF-CAN-095 reusable workflow kit | PARTIAL. NEEDS_ADR: governance automation/SBOM/provenance implementation selection. No GAP_CODE confirmed; repository policies and workflows already exist. |
| 01 AI Core | GLF-BLK-001–002 Python/FastAPI; GLF-BLK-021 operation journal; GLF-BLK-038 owner command guard | GLF-CAN-001–005 agent frameworks; GLF-CAN-074 Pydantic | COVERED_BASELINE. NEEDS_ADR only if a separate planner/agent framework is required; no framework adoption implied. No GAP_CODE confirmed. |
| 02 AI Engines | GLF-BLK-024 Model Router; GLF-BLK-025 llama.cpp; GLF-BLK-026 Ollama; GLF-BLK-027–029 Qwen profiles; GLF-BLK-036/040 model environment and health probe | GLF-CAN-006–008 vLLM/LocalAI/LiteLLM; GLF-CAN-079 local-engine-router | COVERED_BY_BLOCK for runtime boundary. Candidate adapters remain optional; no GAP_CODE confirmed. |
| 03 Memory & Knowledge | GLF-BLK-034 owner-managed memory; GLF-BLK-005 SQLite persistence | GLF-CAN-009–016 vector/RAG/memory options; GLF-CAN-094 FTS5 baseline | PARTIAL. NEEDS_ADR before any vector/RAG engine is adopted; FTS5/vector retrieval evidence must be benchmarked against an actual requirement. No GAP_CODE confirmed. |
| 04 Workflow & Task Management | GLF-BLK-021 durable operation log/idempotency/ACK/tombstones; GLF-BLK-037 CoreSupervisor | GLF-CAN-017–021 workflow/messaging; GLF-CAN-076 Tenacity | COVERED_BY_BLOCK for durable operation semantics. NEEDS_ADR only for a separate workflow engine/broker; do not duplicate Core journal. No GAP_CODE confirmed. |
| 05 Integration Hub | GLF-BLK-023 Bridge/API boundary; GLF-BLK-033 chat contract | GLF-CAN-022–025 MCP/FastMCP/APISIX/Envoy; GLF-CAN-082 Dify | NEEDS_ADR: concrete MCP/plugin runtime, manifest/install isolation and protocol adapter selection. Core authorization remains authoritative. No GAP_CODE confirmed. |
| 06 Identity & Security | GLF-BLK-015 Argon2id; GLF-BLK-016 cryptography; GLF-BLK-017 Ed25519 identity; GLF-BLK-018 Android Keystore; GLF-BLK-019 Windows protected storage; GLF-BLK-038 owner command guard | GLF-CAN-026–032 identity/policy/crypto candidates; GLF-CAN-073 Tink; GLF-CAN-081 platform vault APIs | PARTIAL. NEEDS_ADR: Android Ed25519 support below API 33 and concrete client key implementation compatibility with minSdk 26. Do not replace the accepted algorithm decision. No GAP_CODE confirmed. |
| 07 Device Bridge & Network | GLF-BLK-022 Android outbox contract; GLF-BLK-023 Bridge/API; GLF-BLK-033 chat Bridge contract | GLF-CAN-033–040 sync/network candidates | NEEDS_ADR: concrete TLS/pinning implementation and policy; any alternate sync/network transport remains candidate-only. No GAP_CODE confirmed. |
| 08 Data & Backup | GLF-BLK-005 SQLite; GLF-BLK-006 PostgreSQL target; GLF-BLK-035 encrypted backup archive; GLF-BLK-039 atomic record replacement; GLF-BLK-042 project-owned idempotent migration runner; GLF-BLK-047 restic backup engine | GLF-CAN-041–044 restic/Kopia/Borg/MinIO historical catalogue; GLF-CAN-077 platformdirs | PARTIAL. Owner-selected migration approach and backup engine are REGISTERED. NEEDS_ADR remains for server deployment profile and unresolved operational details; migration mapping/rollback and backup restore/key/destination evidence remain gates. Backup remains distinct from synchronization. No GAP_CODE confirmed. |
| 09 Client Applications & UI | GLF-BLK-003–014 Desktop/Android UI foundations; GLF-BLK-030 updater; design artifacts GLF-UI-001–011 (section I) | GLF-CAN-045–058; GLF-CAN-072; GLF-CAN-083–085 | PARTIAL. NEEDS_ADR: platform framework decisions where not already controlled by accepted ADRs, token compiler, font/icon package selection and per-platform component implementation. Existing design direction/tokens are not full screen implementation. No GAP_CODE confirmed. |
| 10 Voice & Multimodal | Voice is inventoried as a frozen candidate; no production voice block is selected | GLF-CAN-059–060 and GLF-CAN-086–088 | FROZEN/PARKED by Product Scope Freeze. No current GAP_CODE; reopening requires scope approval, model/voice asset provenance and separate license/privacy review. |
| 11 Observability & Quality | Existing local diagnostics, CI and test infrastructure; GLF-BLK-037 CoreSupervisor health/readiness | GLF-CAN-061–066; GLF-CAN-075; GLF-CAN-078–089; GLF-CAN-096 OpenTelemetry SDKs | PARTIAL. NEEDS_ADR only for external telemetry/metrics/log stack; telemetry export and content collection remain opt-in. No GAP_CODE confirmed. |
| 12 Deployment & Lifecycle | GLF-BLK-030 signed updater; GLF-BLK-031 Core Lite release packaging; GLF-BLK-037 supervisor | GLF-CAN-067–071; GLF-CAN-068; GLF-CAN-090 | PARTIAL. NEEDS_ADR: project host/supervisor/container deployment profile and exact deployment tooling; Deployment profile is a project-wide requirement; containerization remains a decision to evaluate, not a stage gate. No GAP_CODE confirmed. |
| 13 External Kadrovik / OSINT | No active implementation blocks; WBS/research documents only | GLF-CAN-092 Maigret and GLF-CAN-093 Holehe are individually listed gated research candidates; official-source categories (FSSP, Fedresurs, GAS Pravosudie) remain source categories, not reusable software packages. | FROZEN until v1.0. No GAP_CODE assigned while scope is frozen. Reopening requires lawful-purpose, source-terms, privacy and anti-abuse ADRs. |
| 14 Internal Kadrovik / workforce | No active implementation blocks; WBS/data-model research only | Capability registry, scheduler, attestation, verification and anti-fraud are research areas, not selected packages | FROZEN until v1.0. No GAP_CODE assigned while scope is frozen. Reopening requires consent, sandbox, task policy, verification and security decisions. |
| 15 Token Economy and Settlement | No active ledger/settlement implementation block; WBS/schema research only | Append-only double-entry ledger and accounting components remain unselected research | FROZEN until v1.0. No GAP_CODE assigned while scope is frozen. Reopening requires legal classification, custody, accounting and owner-economics ADRs. |
| 16 Kadrovik B2B Campaign Platform | No active campaign/billing implementation block; WBS proposal only | Tenant isolation, campaign builder, usage metering, billing and webhook components remain research | FROZEN until v1.0. No GAP_CODE assigned while scope is frozen. Reopening requires privacy, security, legal and commercial ADRs. |

## I) Design/UI block and artifact register

The following items are separate inventory entries, not a claim that the visual system is fully implemented. Internal documents/assets use repository snapshot evidence; external font/icon/framework licenses remain unconfirmed until their exact package and asset-level notices are audited. Research-only and historical artifacts are labelled explicitly.

| ID | Block / artifact | Repo@version | Stage | Package | License | Capabilities | Requirements / limits | Evidence | Provenance | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| GLF-UI-001 | Visual design system & UI architecture proposal | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 | Project documentation; publication license not independently confirmed | Cross-platform visual language, component contracts, state/locality semantics, accessibility target | Research/specification only; platform framework and detailed screen implementation are not authorized by this document | docs/design/DESIGN_SYSTEM_PROPOSAL.md §§1–9 | Owner-approved direction dated 2026-12-04; no runtime package | UNVERIFIED |
| GLF-UI-002 | Design token scaffold | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 / 09.06 | Project documentation/data; root LICENSE published under Apache-2.0; third-party audit in progress | Semantic light-theme palette, typography placeholders, spacing/radius/motion and contrast fixtures | Token compiler/platform bindings not selected; dark-theme mappings absent; Inter/JetBrains Mono remain font candidates | docs/design/tokens.json; docs/design/tokens.schema.json; scripts/validate_design_tokens.py | Owner-approved starter token source; schema/validator enforce declared subset only | UNVERIFIED |
| GLF-UI-003 | GLAFIRA brand identity & visual principles | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 | Project documentation; publication license not independently confirmed | Canonical green five-petal mark; light canvas/white panels; compact friendly visual language; semantic status separation | Does not authorize third-party ICQ artwork/wordmarks; trademark/legal review remains separate | docs/design/BRAND.md; docs/design/DESIGN_PRINCIPLES.md | Owner-approved design direction recorded in repository | UNVERIFIED |
| GLF-UI-004 | Original GLAFIRA flower source snapshot | micronizationlab/glafira-open-source@7cb5f8f20c1ad0a3dd5b9f2ca963f1095dfed721 | 1/2 | 09.05 | Owner-confirmed project-owned source; separate legal/trademark review pending | Five-petal Compose Canvas drawing and StatusFlower source reference | Historical source only; not itself a production Android component or framework approval | docs/design/source/android/GlafiraFlowerLogo.kt; docs/design/asset-ledger.csv | Original owner-approved GLAFIRA AI HUB PR #860, merge 5985933b078fa665372d51cd5441871a0efaba5 | UNVERIFIED |
| GLF-UI-005 | Derived GLAFIRA flower SVG | micronizationlab/glafira-open-source@7cb5f8f20c1ad0a3dd5b9f2ca963f1095dfed721 | 1/2 | 09.05 | Owner-authorized derived project asset; separate legal/trademark review pending | Scalable five-petal visual mark | Derived reconstruction, not historical original binary; use only with provenance intact | docs/design/assets/glafira-flower.svg; docs/design/asset-ledger.csv | Derived from the archived Compose source snapshot | UNVERIFIED |
| GLF-UI-006 | Owner-supplied GLAFIRA emblem PNG | micronizationlab/glafira-open-source@main (asset dated 2026-12-08) | 1 | 09.05 | Owner-authorized project asset; separate legal/trademark review pending | Transparent 64×64 Windows Desktop packaged emblem | No inference of trademark clearance beyond owner authorization | docs/design/asset-ledger.csv; docs/design/assets/glafira-logo.png | Owner-supplied source; SHA-256 recorded in asset ledger | UNVERIFIED |
| GLF-UI-007 | Design asset provenance ledger | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 | Project documentation; publication license not independently confirmed | Source/revision/ownership/modification/permitted-use/platform provenance | Every new font/icon/illustration must be added before distribution; no blanket third-party asset grant | docs/design/asset-ledger.csv; docs/design/ASSETS_LEDGER.md | Repository-maintained provenance record | UNVERIFIED |
| GLF-UI-008 | Design token schema and contrast validation | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 | Project code Apache-2.0 under ADR-0007; root LICENSE published; third-party audit in progress | Token schema validation, palette-bound contrast fixture checks and regression tests | Validator supports a declared subset; does not establish rendered-product WCAG compliance | docs/design/tokens.schema.json; scripts/validate_design_tokens.py; scripts/verify_wcag_contrast.py; tests/test_design_token_validation.py | Existing repository implementation and PR Gate references | CANDIDATE |
| GLF-UI-009 | GLAFIRA Android flower/status component integration proposal | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1 | 09.05 | Internal task specification; project license direction not independently published | Reuse owner-approved flower geometry in accessible Android Compose component | Task specification is not proof of production call site; no new dependency intended | .autonomy/tasks/active/android-brand-flower-components-001.json | Reuse-first task references existing source and accepted ADR-0022 | UNVERIFIED |
| GLF-UI-010 | Project-wide isolated design-system foundation proposal | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 2 | 09.05 / 09.06 | Internal task specification; project license direction not independently published | Proposed typed token exports and dependency-free Button/Panel/Badge/TextField primitives | Pending-backend task; isolated module only; no Stage 1 import, no manifest/lockfile changes | .autonomy/tasks/pending-backend/stage2-design-system-foundation-001.json | Explicitly pending; based on approved tokens and visual proposal | UNVERIFIED |
| GLF-UI-011 | Semantic UI component contract set | micronizationlab/glafira-open-source@main (snapshot e9f8e1d) | 1/2 | 09.05 | Project documentation; publication license not independently confirmed | StatusChip, ApprovalCard, AgentCard, ModelBadge, DiagnosticsPanel, TaskCard, QuotaMeter, MemorySnippet, TraceRow, ErrorBanner, RecoveryBanner | Contract/design level only; no claim all components exist in runtime | docs/design/DESIGN_SYSTEM_PROPOSAL.md §4; SUBPROJECTS.md 09.05.03 | Design proposal component catalogue | UNVERIFIED |

## J) Project-wide reusable blocks and unresolved decisions

This section expands the unresolved implementation choices identified in requirements coverage and the decision queue. Stage is an inventory attribute only. Discovery, compatibility assessment, contract design, isolated evaluation and migration planning can proceed now. CANDIDATE does not mean approved for runtime; NEEDS_ADR means the project requirement exists but a concrete choice or policy must be decided. Existing candidate IDs are referenced rather than duplicated.

| Блок | Requirement | Статус | Что требуется | repo@version | Лицензия | Ссылка на каталог |
|---|---|---|---|---|---|---|
| MCP / plugin runtime (GLF-BLK-044) | MCP Python SDK (GLF-CAN-022) selected; FastMCP not selected. | REGISTERED — owner selection in Proposed ADR | Core-owned signed-manifest trust, publisher revocation, deny-by-default permissions, owner consent and out-of-process sandbox remain mandatory | modelcontextprotocol/python-sdk@exact release не подтверждено | Exact artifact license/notices не подтверждено | [GLF-BLK-044 draft]; GLF-CAN-022, 023, 082 |
| Voice / STT / TTS (GLF-CAN-059–060; GLF-CAN-086–088) | Replaceable speech input/output adapters, local/remote options and explicit microphone/voice-data consent | CANDIDATE — frozen until v1.0 | Preserve candidate inventory only; before reopening, verify runtime/model/voice-asset licenses, offline capability, language quality, privacy, consent, retention and resource footprint | repos and exact versions не подтверждены | не подтверждено; model and voice asset licenses require separate verification | [OSS_COMPONENT_CATALOG.md](../../OSS_COMPONENT_CATALOG.md); GLF-CAN-059, 060, 086–088 |
| Observability stack (GLF-BLK-045) | OpenTelemetry SDK (GLF-CAN-096) + structlog (GLF-CAN-075); Prometheus/Grafana/Loki not selected. | REGISTERED — owner selection in Proposed ADR | Redaction before serialization, deny-by-default fields, retention/TTL, explicit consent for debug/export, local-first handling | Exact releases не подтверждены | Exact licenses/notices pending; AGPLv3 alternatives excluded by owner | [GLF-BLK-045 draft]; GLF-CAN-075, 096 |
| Vector search / RAG (GLF-BLK-046) | SQLite FTS5 (GLF-CAN-094) selected as lexical baseline; no vector DB selected. | REGISTERED — owner selection in Proposed ADR; need-evidence gate remains | Benchmark FTS5 + structured retrieval first; vector DB only after proven semantic need and separate owner decision | SQLite FTS5; exact build не подтверждено | SQLite public domain; exact FTS5 build evidence pending | [GLF-BLK-046 draft]; GLF-CAN-094 |
| TLS / certificate and key pinning (GLF-BLK-020; GLF-CAN-097) | OkHttp CertificatePinner selected for Android; platform TLS validation retained. | REGISTERED — owner selection in Proposed ADR | Intermediate certificate, backup pin, bounded rotation and fail-closed kill switch | Exact artifact version/pins не подтверждены | Exact artifact license/notices pending | [GLF-BLK-020 draft]; GLF-CAN-097 |
| HPKE mechanism (GLF-BLK-032) | Per-device envelope key encapsulation for E2EE key distribution and rotation | NEEDS_ADR | Select and audit an HPKE implementation/profile compatible with RFC 9180 suite requirements; validate X25519/HKDF-SHA256, interoperability vectors, key lifecycle and rotation | HPKE is a protocol mechanism; implementation repo@version не выбран | Protocol is not an implementation license; implementation license не подтверждено | [OSS_COMPONENT_CATALOG.md](../../OSS_COMPONENT_CATALOG.md); GLF-BLK-032 |
| AES / AEAD primitive (GLF-BLK-032; GLF-BLK-035) | Authenticated content encryption; AES-GCM is the AEAD used by the selected HPKE suite and separately used for content/backup encryption as specified by ADRs | NEEDS_ADR for concrete audited implementation/provider, not for algorithm name | Keep AES distinct from HPKE: confirm AES-GCM profiles, nonce uniqueness, key separation, provider implementation, platform acceleration, test vectors and backup compatibility; HPKE uses AES-GCM as its AEAD | AES is an algorithm/primitive, not a repository package; concrete crypto provider repo@version не подтверждено | Algorithm standard has no package license; provider license не подтверждено | [OSS_COMPONENT_CATALOG.md](../../OSS_COMPONENT_CATALOG.md); GLF-BLK-032, 035 |
| Backup / restore engine (GLF-BLK-047) | Portable encrypted file/repository backup with integrity and tested restore | REGISTERED — restic selected by owner in ADR-051; Kopia and Borg rejected | Use restic only after database-consistent SQLite/PostgreSQL snapshots are proven; restore drill, key custody/recovery, retention, integrity/tamper checks and RPO/RTO evidence remain gates; destination remains unselected | restic/restic selected; exact version not confirmed | BSD-2-Clause per catalogue note; exact release/notices not independently confirmed | [ADR-051]; GLF-BLK-047; GLF-CAN-041–044 historical inventory |
| PostgreSQL / Redis / Ollama deployment pins (GLF-BLK-006, 007, 026–029; GLF-CAN-091) | Reproducible project-wide server runtime with PostgreSQL durable authority, Redis transient coordination and Ollama behind Model Router | NEEDS_ADR for operational profile and exact pins; selected block identities remain REGISTERED | Choose exact supported versions/digests, Redis edition/license, backup/restore, HA boundaries, network exposure, health checks, resource budgets, upgrade/rollback and compatibility matrix; Valkey remains a separate CANDIDATE, not a Redis alias | postgres/postgres; redis/redis; ollama/ollama@exact versions/digests не подтверждены | Exact Redis/Ollama release and edition notices require verification; do not infer from project name | [OSS_COMPONENT_CATALOG.md](../../OSS_COMPONENT_CATALOG.md); GLF-BLK-006, 007, 026–029; GLF-CAN-091 |
| Central identity (GLF-BLK-041; GLF-CAN-026–027) | One Core-owned owner identity authority and session/device lifecycle across clients and server | REGISTERED — Core-owned identity selected by owner in ADR-049; Keycloak and Authentik rejected | Preserve the accepted owner/device/session/permission authority boundary, enrollment, recovery, revocation, step-up and offline semantics; exact implementation and security evidence remain separate gates | GLAFIRA Core-owned identity; no external IdP selected | Exact implementation/library/license evidence not confirmed | [ADR-049]; GLF-BLK-041; GLF-CAN-026–027 retained as historical rejected alternatives |
| SQLite → PostgreSQL migration (GLF-BLK-042) | Move local durable records and owner/device identity into central PostgreSQL without loss, duplicate operations or authority ambiguity | REGISTERED — project-owned idempotent runner selected by owner in ADR-050 | Complete versioned mapping, deterministic dry-run, idempotent checkpoints, exact ACK/tombstone reconciliation, checksums, interruption recovery and rollback evidence before migration/cutover; no third-party migration framework selected | GLAFIRA-owned tool-neutral idempotent runner; PostgreSQL target GLF-BLK-006 | Project implementation provenance/version not confirmed | [ADR-050]; GLF-BLK-042 |
| Project-wide server deployment profile (GLF-BLK-043) | Operable and reproducible deployment of central identity, PostgreSQL, Redis, Ollama, Bridge/API, observability and backup/restore | NEEDS_ADR | Define topology, OS/container choice, pinned image digests, secrets/TLS, network policy, health/readiness, resource quotas, backups, restore drills, upgrades, rollback and disaster recovery; assess deployment blocks in parallel with client work | containers/podman and other deployment candidates@versions не подтверждены; selected orchestration/IaC repo not confirmed | не подтверждено | [OSS_COMPONENT_CATALOG.md](../../OSS_COMPONENT_CATALOG.md); GLF-BLK-043; GLF-CAN-067–071, 090 |
| Android Ed25519 compatibility (GLF-BLK-048) | Bouncy Castle (GLF-CAN-099) selected for API 26–32; direct instance and explicit software custody. | REGISTERED — owner selection in Proposed ADR | Preserve minSdk 26 and Ed25519; document software custody, persistence, device compatibility, rotation and recovery; no global provider registration | Bouncy Castle bcprov; exact artifact/version не подтверждено | Exact license/notices pending | [GLF-BLK-048 draft]; GLF-CAN-099 |

Existing candidate IDs are referenced above and are not duplicated or promoted to REGISTERED. Stage values in section B are descriptive deployment attributes only; they do not defer the workstreams listed here.

## K) Targeted status and evidence corrections

| Topic | Registry correction / diagnostic | Evidence and consequence |
|---|---|---|
| Redis vs Valkey | GLF-BLK-007 now records Redis only, as selected by ADR-0001. Valkey is a separate GLF-CAN-091 candidate, not a synonym or silently accepted replacement. | ADR-0001 selects Redis. Valkey remains unselected; exact version/license must be verified before any ADR. |
| FastAPI version | Record observed repository pin 0.165.1; keep this distinct from an ADR-level selection and recheck lock/manifest consistency on each dependency-baseline update. | apps/mother-core/pyproject.toml and requirements.lock pin fastapi==0.165.1. |
| Tauri / React versions | Record @tauri-apps/api and CLI 2.13.0 and React 19.3.1 as manifest pins; do not infer that every Rust Tauri crate or plugin has the same version. | apps/mother-desktop/package.json. |
| Argon2id / cryptography | Record argon2-cffi 25.1.0 and cryptography 46.0.3 as current Core pins; keep transitive packages separately inventoried. | apps/mother-core/pyproject.toml and requirements.lock. |
| Ed25519 algorithm vs client implementation | The algorithm is selected; Android private-key generation is implemented through Keystore only for API 33+. The concrete cross-platform key provider below API 33 is not covered by the current Android implementation. | ADR-0013 and ADR-0016; DeviceIdentityStore.kt explicitly rejects SDK < 33. |
| Android minSdk mismatch | Current app minSdk is 26, while DeviceIdentityStore requires API 33 for Ed25519 Android Keystore identity. This is a real supported-device mismatch, not a reason to silently raise minSdk or change cryptography. | apps/android/app/build.gradle (minSdk 26); DeviceIdentityStore.kt (SDK_INT < 33 unsupported). Requires explicit compatibility decision / NEEDS_ADR before claiming pairing works across minSdk. |
| Design framework decision conflict | DESIGN_SYSTEM_PROPOSAL.md and DESIGN_PRINCIPLES.md say Android production UI framework is undecided, while accepted ADR-0022 and current Android dependencies select Compose UI/Material 3 for the Android foundation. | Reconcile documentation against accepted ADR-0022 in a separate documentation task; this registry task does not alter design docs or code. |
| Project license file | Root LICENSE is published under Apache-2.0; direct/transitive dependency, model, asset and notices audit remains in progress. | Root LICENSE and LICENSE_POLICY.md; publication does not clear third-party artifacts. |
| Bouncy Castle | GLF-CAN-099 is allocated as a candidate and owner-selected for API 26–32 in GLF-BLK-048; exact artifact/version/license remain unconfirmed. | Direct instance, explicit software custody, no global provider replacement. |
| fastembed vs sqlite-vec | Keep them distinct: fastembed is an embedding-model inference/runtime candidate; sqlite-vec is a SQLite vector-search/storage extension. They may be evaluated together as a pipeline, but are not duplicate blocks. No fastembed candidate ID is allocated in this update. | Existing GLF-CAN-009–016 cover vector/RAG storage/retrieval candidates; embedding generation needs its own evidence and compatibility comparison before ADR-046. |

> **Owner-specified exclusions / duplicate handling for this batch:** GLF-CAN-099 is now allocated to Bouncy Castle bcprov by owner decision; GLF-CAN-101 Docling and GLF-CAN-103 Tesseract remain intentionally omitted. GLF-CAN-114 is Paparazzi; Roborazzi is not added. GLF-CAN-127 Occular-OCR remains excluded due to the stated OpenRAIL-M incompatibility. fastembed (embedding generation) and sqlite-vec (vector storage/search) remain distinct pipeline roles.


## L) Unloaded items and reasons

- The 90 baseline catalogue/map candidates GLF-CAN-001–090 remain individually registered; none is promoted to REGISTERED. Additional separately identified map/research entries are GLF-CAN-091–096.
- GLF-CAN-091 is the separately tracked Valkey alternative because Redis and Valkey are different upstream projects. GLF-CAN-092/093 are separately tracked gated OSINT research tools; GLF-CAN-094–096 capture FTS5, reusable CI workflow patterns and OpenTelemetry SDKs named by the integration map.
- UI artifacts GLF-UI-001–011 are added separately; they do not replace the 90 external technology candidates.
- Fonts (Inter, JetBrains Mono), icon families (Lucide, Tabler, Phosphor), chart/table libraries and cross-platform UI frameworks remain external candidates with exact version and asset/package license not confirmed; no upstream versions are invented.
- WBS leaves under WS13–WS16 are mapped as frozen research areas, not implementation backlog. No source adapter, worker runtime, token ledger or B2B billing block is approved by this inventory.
- No additional block is marked GAP_CODE merely because an external candidate has not been selected. Where a required implementation choice is unresolved, the subproject map records NEEDS_ADR or frozen scope.


## N) Candidate links to existing NEEDS_ADR records — 2026-12-15

This section records traceability only. Every GLF-CAN item below remains **CANDIDATE**. No candidate is promoted to REGISTERED, no dependency is selected, and no implementation is authorized. A candidate link means “evaluate as evidence/alternative for this requirement,” not “technically compatible” or “approved.”

| NEEDS_ADR block | Candidate links | Relationship and limits |
|---|---|---|
| GLF-BLK-020 — TLS and pairing-time pinning | GLF-CAN-097 | Owner-selected Android pinning component: OkHttp CertificatePinner. Intermediate certificate, backup pin, bounded rotation, fail-closed kill switch and exact artifact/license remain evidence gates. |
| GLF-BLK-020 — TLS and pairing-time pinning | GLF-CAN-033–040 | Adjacent network/synchronization transport candidates only. They may affect transport topology, but none is treated as a TLS/pinning implementation or a replacement for the authenticated Bridge contract. |
| GLF-BLK-032 — chat E2EE / HPKE | GLF-CAN-032, GLF-CAN-073, GLF-CAN-098, GLF-CAN-125 | Crypto primitive/library candidates for evaluation. CAN-098 and CAN-125 are competing Python HPKE candidates; CAN-032 and CAN-073 are broader crypto candidates. Exact RFC 9180 suite compatibility, interop, key custody and licenses remain unverified. |

| GLF-BLK-032 — chat E2EE / HPKE integration | GLF-CAN-126 | HTTP-layer HPKE middleware candidate for FastAPI/aiohttp/httpx. Evaluate only as a transport/integration wrapper around an independently selected and validated HPKE profile; it is not itself proof of RFC 9180 primitive correctness, key custody, TLS pinning, or Bridge authorization. Exact provenance, release and license remain unverified. |
| GLF-BLK-041 — central Mother identity/provider boundary | GLF-CAN-026, GLF-CAN-027 | Owner selected Core-owned identity in ADR-049; Keycloak and Authentik are rejected and retained only as historical catalogue records. Lifecycle, recovery, revocation and implementation evidence remain required. |
| GLF-BLK-041 — central Mother identity/provider boundary | GLF-CAN-028–030 | Supporting secrets/policy candidates (OpenBao, OPA, Casbin), not identity providers and not substitutes for the central identity authority decision. |
| GLF-BLK-042 — SQLite to PostgreSQL migration | No third-party candidate linked; owner-selected project-owned idempotent runner in ADR-050 | Backup candidates GLF-CAN-041–044 are not migration tooling. The migration approach is REGISTERED; mapping, reconciliation, interruption recovery, rollback and cutover evidence remain required. |
| GLF-BLK-044 — MCP/plugin runtime | GLF-CAN-022 selected; GLF-CAN-023/082 not selected | MCP Python SDK selected. FastMCP is not selected. Core-owned signed-manifest trust, permission checks, owner consent and sandbox remain mandatory; SDK is not authority. |
| GLF-BLK-045 — project-wide observability | GLF-CAN-096 + GLF-CAN-075 selected; GLF-CAN-062–064 not selected | OpenTelemetry SDK + structlog. Prometheus/Grafana/Loki excluded by owner decision. Redaction, retention and explicit consent are mandatory. |
| GLF-BLK-045 — project-wide observability | GLF-CAN-065, GLF-CAN-066, GLF-CAN-078, GLF-CAN-112, GLF-CAN-113, GLF-CAN-115 | Validation/development support only (load testing, containers/test runner, E2E automation, leak detection); not observability backends or telemetry standards. |
| GLF-BLK-046 — retrieval baseline | GLF-CAN-094 selected; vector candidates GLF-CAN-009–016 remain unselected | SQLite FTS5 baseline; need-evidence first. Vector DB only after proven necessity and separate owner decision. |
| GLF-BLK-047 — backup/restore adapter | restic selected; Kopia/Borg not selected as engines; MinIO not selected | restic; destination local disk + offsite media; key custody owner key + offline escrow; cloud excluded. Restore, retention and exact release evidence remain required. |
| GLF-BLK-048 — Android Ed25519 API compatibility | GLF-CAN-099 selected; GLF-CAN-032/073/081 not selected | Bouncy Castle direct instance for API 26–32 with explicit software custody; no global provider replacement and no Android Keystore as this provider. |

**Traceability boundary:** GLF-BLK-020, 044, 045, 046 and 048 are REGISTERED by explicit owner selections recorded in their controlling Proposed ADR drafts; evidence/implementation gates remain open. GLF-BLK-041, 042 and 047 retain their previously selected status. GLF-CAN-099 is a candidate record for the selected Bouncy Castle family; exact artifact/version remains unpinned. No implementation is authorized.
