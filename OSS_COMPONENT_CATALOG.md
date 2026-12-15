# OSS Component Candidate Catalogue

> **Selected-block decisions are recorded separately:** see [BLOCK_REGISTRY.md](docs/governance/BLOCK_REGISTRY.md). This catalogue remains a candidate/research inventory; catalogue listing is not selection or approval.


**This catalogue contains research candidates and a project-wide integration map.** Candidate entries are not approved dependencies; verify exact upstream version, license, maintenance, security and platform support before implementation or distribution.

| Area | Candidate projects |
|---|---|
| AI orchestration/agents | [LangGraph](https://github.com/langchain-ai/langgraph), [Semantic Kernel](https://github.com/microsoft/semantic-kernel), [Agno](https://github.com/agno-agi/agno), [Haystack](https://github.com/deepset-ai/haystack), [Koog](https://github.com/JetBrains/koog) |
| Model runtimes/routing | [Ollama](https://github.com/ollama/ollama), [llama.cpp](https://github.com/ggml-org/llama.cpp), [vLLM](https://github.com/vllm-project/vllm), [LocalAI](https://github.com/mudler/LocalAI), [LiteLLM](https://github.com/BerriAI/litellm) |
| Memory/vector/RAG | [sqlite-vec](https://github.com/asg017/sqlite-vec), [LanceDB](https://github.com/lancedb/lancedb), [Mem0](https://github.com/mem0ai/mem0), [Qdrant](https://github.com/qdrant/qdrant), [Milvus](https://github.com/milvus-io/milvus), [pgvector](https://github.com/pgvector/pgvector), [LlamaIndex](https://github.com/run-llama/llama_index), [RAGFlow](https://github.com/infiniflow/ragflow) |
| Workflow/messaging | [Temporal](https://github.com/temporalio/temporal), [n8n](https://github.com/n8n-io/n8n), [Node-RED](https://github.com/node-red/node-red), [NATS](https://github.com/nats-io/nats-server), [RabbitMQ](https://github.com/rabbitmq/rabbitmq-server) |
| Integration/API gateway | [MCP](https://github.com/modelcontextprotocol), [FastMCP](https://github.com/jlowin/fastmcp), [Dify](https://github.com/langgenius/dify), [Apache APISIX](https://github.com/apache/apisix), [Envoy](https://github.com/envoyproxy/envoy) |
| Identity/security | [Keycloak](https://github.com/keycloak/keycloak), [Authentik](https://github.com/goauthentik/authentik), [OpenBao](https://github.com/openbao/openbao), [OPA](https://github.com/open-policy-agent/opa), [Casbin](https://github.com/casbin/casbin), [age](https://github.com/FiloSottile/age), [libsodium](https://github.com/jedisct1/libsodium) |
| Device bridge/network | [Syncthing](https://github.com/syncthing/syncthing), [libp2p](https://github.com/libp2p/go-libp2p), [WebRTC](https://github.com/webrtc-mirror/webrtc), [Headscale](https://github.com/juanfont/headscale), [Matrix Synapse](https://github.com/matrix-org/synapse) |
| Data/backup | [SQLite](https://github.com/sqlite/sqlite), [PostgreSQL](https://github.com/postgres/postgres), [restic](https://github.com/restic/restic), [Kopia](https://github.com/kopia/kopia), [BorgBackup](https://github.com/borgbackup/borg), [MinIO](https://github.com/minio/minio) |
| Clients/UI | [Kotlin](https://github.com/JetBrains/kotlin), [Compose Multiplatform](https://github.com/JetBrains/compose-multiplatform), [Flutter](https://github.com/flutter/flutter), [Tauri](https://github.com/tauri-apps/tauri), [Vico](https://github.com/patrykandpatrick/vico), [fl_chart](https://github.com/imaNNeo/fl_chart), [Radix UI](https://github.com/radix-ui/primitives), [shadcn/ui](https://github.com/shadcn-ui/ui), [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss), [Lucide](https://github.com/lucide-icons/lucide), [Tabler Icons](https://github.com/tabler/tabler-icons), [Phosphor](https://github.com/phosphor-icons/core), [Style Dictionary](https://github.com/amzn/style-dictionary), [Inter](https://github.com/rsms/inter), [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), [Recharts](https://github.com/recharts/recharts), [Chart.js](https://github.com/chartjs/Chart.js), [TanStack Table](https://github.com/TanStack/table) |
| Voice/multimodal | [Whisper](https://github.com/openai/whisper), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [Vosk](https://github.com/alphacep/vosk-api), [Piper](https://github.com/OHF-Voice/piper1-gpl), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) |
| Observability/testing | [OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-collector), [Prometheus](https://github.com/prometheus/prometheus), [Grafana](https://github.com/grafana/grafana), [Loki](https://github.com/grafana/loki), [k6](https://github.com/grafana/k6), [Testcontainers](https://github.com/testcontainers/testcontainers-java), [Kermit](https://github.com/touchlab/Kermit) |
| Deployment/lifecycle | [Moby](https://github.com/moby/moby), [Podman](https://github.com/containers/podman), [Ansible](https://github.com/ansible/ansible), [Caddy](https://github.com/caddyserver/caddy), [Cosign](https://github.com/sigstore/cosign), [Renovate](https://github.com/renovatebot/renovate) |

## Research constraints recorded

- LiteLLM is a Python proxy/router; do not assume it is an embedded mobile sidecar. Verify core vs commercial/separately licensed features.
- LanceDB mobile/Kotlin support is unproven. Compare sqlite-vec for mobile and LanceDB for desktop/self-hosted.
- Syncthing is MPL-2.0; Restic is BSD-2-Clause. These are corrections to earlier draft license claims.
- Piper repository lineage and license require exact-version verification; voice-model licenses are separate.
- OpenTelemetry has no built-in SQLite exporter by default; local persistence needs an adapter/implementation.
- Design-system candidates (Compose/Material 3, Flutter, Tauri/Radix/shadcn/Tailwind, chart libraries, icon families, Inter/JetBrains Mono and Style Dictionary) are research options only; verify exact repository/version/license and accessibility/platform behavior.
- Font, icon and illustration licenses do not automatically grant rights to a derived brand/logo mark; maintain an asset provenance ledger.
- Candidate listing does not imply endorsement or acceptance.

## Mandatory candidate review

Record exact upstream project and version; direct/transitive licenses; release activity and governance; security advisories; supported platforms; offline/local behavior; resource profile; data handling; deployment complexity; API stability; community/support; integration effort; migration/exit path; total cost.

## License caution

Some candidates may use copyleft, source-available, dual or custom terms. Do not assume n8n, MinIO, Piper or Grafana-related projects have permissive or interchangeable licenses. Verify exact repository, version, edition and intended use with legal review. The project's own license is Apache-2.0; the root `LICENSE` file is published. Direct/transitive dependency, model, asset and notices review remains in progress.

Catalogue entries are not endorsements. Add alternatives and record every status change as a decision.


## Architecture-tagged candidates

All rows below are **candidate-stage1** research entries, not approved dependencies. They are scoped to the server-authoritative Mother Core architecture with Android and Server Desktop as authenticated clients. Candidate adoption must be evaluated against that topology, the owner/device authority boundary and the relevant security/license evidence. Pin versions and audit direct/transitive licenses before adoption.

| Status | Candidate | Upstream / source | License | Purpose | Target | Risk / review |
|---|---|---|---|---|---|---|
| candidate-stage1 | SyncForge | https://github.com/Arsenoal/syncforge | Apache-2.0 (repository metadata; verify release artifact) | Kotlin Multiplatform offline-sync candidate; evaluate durable ACK, tombstones and Room compatibility | Android | Medium — verify maturity, artifact provenance and conflict semantics |
| candidate-stage1 | Syncular | https://github.com/syncular/syncular | Apache-2.0 (verify exact release) | Reusable offline-first sync engine; upstream describes a self-hosted sync server, so assess whether its runtime/adapters can be embedded without adding a server before considering it compatible | Android / Desktop | Medium — Rust/TypeScript core, server requirement and adapter fit need a small proof of concept |
| candidate-stage1 | offline-sync-sdk | https://pypi.org/project/offline-sync-sdk/ | MIT (PyPI metadata; source provenance needs confirmation) | Python outbox/gateway candidate for server-side synchronization integration; evaluate against Mother Core authority and the approved operation journal | Mother Core | Medium — beta API; verify source repository, atomicity, idempotency and tombstone behavior |
| candidate-stage1 | local-engine-router | https://github.com/rxxusp/local-engine-router | MIT (verify exact tag) | Optional local model process/router selection behind the Core-owned Model Router; must remain disabled when no approved adapter is installed | Mother Core | Medium — verify process isolation, allowlist and no-cloud-fallback behavior |
| candidate-stage1 | kotlinx.serialization | https://github.com/Kotlin/kotlinx.serialization | Apache-2.0 | Typed Kotlin JSON serialization for Android settings, queue records and contract payloads | Android | Low — keep schemas aligned with Contracts v1 |
| candidate-stage1 | Bouncy Castle (bcprov; GLF-CAN-099) | https://github.com/bcgit/bc-java | License depends on exact artifact/version; verify direct/transitive notices | Owner-selected Ed25519 provider family for Android API 26–32; instantiate directly, explicit software custody, no global provider registration or platform-wide BC replacement | Android | Medium — software-key custody, API 26–32 behavior, exact artifact/version and license evidence remain mandatory; selection does not authorize dependency addition |
| candidate-stage1 | Tink Java / Android | https://github.com/tink-crypto/tink-java | Apache-2.0 | Reviewed cryptographic primitives for envelope encryption and authenticated data; use established key-management design, not custom crypto | Android | Medium — key lifecycle and migration require security review |
| existing transitive dependency; candidate for explicit direct use | Pydantic | https://github.com/pydantic/pydantic | MIT | Already present transitively through FastAPI and pinned at 2.14.4 in `apps/mother-core/requirements.lock`; consider explicit direct dependency/schema-generation use separately | Mother Core | Low — distinguish current transitive use from any future direct-dependency decision; verify schema compatibility |
| candidate-stage1 | structlog | https://github.com/hynek/structlog | MIT OR Apache-2.0 | Structured, context-bound server-side logs with redaction-friendly event fields | Mother Core | Low — define secret redaction before adding fields |
| candidate-stage1 | Tenacity | https://github.com/jd/tenacity | Apache-2.0 | Bounded backoff for transient server-side sync/IO failures; retry only idempotent operations and never duplicate a committed write | Mother Core | Low — explicit stop limits and exception allowlist required |
| candidate-stage1 | platformdirs | https://github.com/tox-dev/platformdirs | MIT | Resolve per-user config, state and data directories for the Windows Server Desktop client without hard-coded paths | Server Desktop | Low — keep secrets in OS-protected storage, not ordinary config files |
| candidate-stage1 | pytest | https://github.com/pytest-dev/pytest | MIT | Lightweight deterministic tests for queue replay, recovery and API validation | Mother Core / CI | Low — test dependency only; do not ship at runtime |

**Current architecture boundary:** the server-hosted Mother Core is the sole authority for shared data, identity, permissions and accepted operations. Android and Server Desktop are authenticated clients. PostgreSQL is the authoritative server persistence baseline; any client-local SQLite is limited to permitted cache, drafts and bounded outbox state. A Windows Core Lite harness, if retained, is development/test-only and never an alternate authority or production fallback. Listing a candidate does not authorize adding it to runtime dependencies; any candidate must pass a focused compatibility/security/license review first.


## WS13–WS15 research candidates and open areas

| Workstream | Candidate / area | Current status and required review |
|---|---|---|
| WS13 External OSINT | [Maigret](https://github.com/soxoj/maigret) | User-supplied research candidate. Verify exact version, license, source coverage/terms, privacy and abuse risks, false positives, rate limits and permitted use. |
| WS13 External OSINT | [Holehe](https://github.com/megadose/holehe) | User-supplied research candidate. Account-existence discovery is high-abuse; require strict lawful-purpose gates, anti-enumeration controls and legal/security review. Do not enable by default. |
| WS13 External OSINT | FSSP, Fedresurs, GAS "Pravosudie" | Source categories named for investigation. Prefer official interfaces and documented access terms; verify data restrictions, personal-data handling, freshness and redistribution rights individually. |
| WS14 Internal workforce | Capability registry, task scheduler, result verification, reputation/fraud controls | No implementation candidate selected. Compare mature queue/scheduler, attestation, policy, telemetry and anti-abuse components only after task protocol and threat model are defined. |
| WS15 Token economy | Append-only ledger / double-entry accounting | No ledger engine selected. Compare database-backed ledger designs and mature accounting components after transferability, custody and legal classification are decided. |

All entries are research leads only. A project name or source category in this table is not permission to collect data or deploy a component.

## Candidate proposal completeness

The entries above are screening leads, not adoption proposals. The fields below complete the minimum proposal record; values not yet established are explicitly marked unknown rather than inferred.

| Candidate | Requirement addressed | Resource / operating cost | Integration and migration effort | Alternatives |
|---|---|---|---|---|
| SyncForge | Durable offline operation sync, ACKs, tombstones and conflict handling on Android | Unknown; measure APK/RAM/CPU and any service cost in a focused proof of concept | Medium; verify Kotlin Multiplatform artifacts, Room integration and recovery semantics | Syncular; a project-owned Android outbox and Bridge adapter |
| Syncular | Reusable offline-first synchronization engine | Unknown; upstream describes a self-hosted sync server, so server cost and fit are unresolved | Medium–high; embedding without adding a server is unproven | SyncForge; project-owned outbox plus Bridge |
| offline-sync-sdk | Server-side outbox/gateway integration for Mother Core | Unknown; measure storage, CPU and maintenance burden | Medium–high; beta API and source provenance require verification before a compatibility test | Mother Core server-side operation journal plus project-owned replay adapter |
| local-engine-router | Optional local model process selection and routing when a local model is installed | Unknown; depends on selected model/runtime and hardware | Medium; verify process isolation, allowlisting and explicit no-cloud-fallback behavior | Project-owned Model Router interface with optional llama.cpp adapter |
| kotlinx.serialization | Typed Kotlin serialization for Android settings and contract payloads | Unknown; measure APK impact and runtime allocation | Low–medium; verify generated schema compatibility with Contracts v1 | Android platform JSON APIs or another contract-compatible serializer |
| Tink Java / Android | Established cryptographic primitives for authenticated data and envelope encryption | Unknown; measure binary footprint and supported-platform constraints | High; key lifecycle, Android Keystore integration and migration require security review | Android Keystore and platform cryptographic APIs with reviewed protocols |
| Pydantic | Existing Core request-model validation; possible future explicit direct dependency/schema-generation use | Current transitive dependency is already pinned; incremental direct-use cost unknown | Low–medium; verify schema output and compatibility before changing dependency declarations | Existing FastAPI/Pydantic transitive use; explicit project-owned validation only where justified |
| structlog | Structured Mother Core server logs with context and redaction-friendly fields | Unknown; measure runtime overhead and log volume | Low; define and test secret redaction before adoption | Python standard-library logging with structured fields |
| Tenacity | Bounded retries for transient, idempotent Mother Core operations | Unknown; measure retry latency and operational impact | Low; configure stop limits and exception allowlist; ensure no retry of non-idempotent writes | Small project-owned bounded retry helper |
| platformdirs | Resolve Windows per-user config, state and data directories | Unknown; expected to be small but verify package footprint | Low; map existing paths and test upgrade/migration behavior | Python standard library and Windows known-folder APIs |
| pytest | Deterministic test coverage for queue replay, recovery and validation | Unknown; test-only dependency, not shipped at runtime | Low–medium; evaluate migration only if it materially improves the current unittest suite | Python unittest, already used by Mother Core |

No candidate is approved by this completeness record. Unknown cost, version, compatibility or license details remain selection blockers and must be measured or verified before adoption.

## Architecture-label disposition map (Stage 1 / Stage 2)

**Stage 1 and Stage 2 are architecture/deployment labels only. They are not project phases, a delivery sequence, priority gates, or reasons to defer work.** The project is developed as a whole; all non-frozen capabilities are evaluated in parallel within their own owner-approved boundaries.

- **Current authority topology:** the server-hosted Mother Core is the single shared-data and identity authority. GLAFIRA Android and GLAFIRA Server Desktop are authenticated clients.
- **Server persistence:** PostgreSQL is the authoritative Mother Core persistence baseline. Redis is transient coordination only where applicable. Model runtime/adapters remain subject to their recorded owner decisions and evidence gates.
- **Client persistence:** client-local SQLite, if used, is limited to permitted cache, drafts and bounded outbox state. It is not shared authority and cannot silently take over when Mother Core is unavailable.
- **Core Lite:** Windows Core Lite + SQLite is not the current product authority. A Core Lite harness may be retained for development/test purposes only, without production authority or silent failover.
- **Stage 1 label:** identifies the server-authoritative Mother Core topology with Android and Server Desktop as authenticated clients.
- **Stage 2 label:** identifies additional deployment/runtime capabilities of the same project architecture; it does not describe a later migration from Windows Core Lite or a separate project phase.

| Capability | Current architecture treatment | Candidate/selection boundary |
|---|---|---|
| Python / FastAPI | Mother Core server runtime baseline | Exact pins and deployment evidence remain separately controlled |
| PostgreSQL | Authoritative Mother Core persistence | Exact server version/configuration evidence remains separate |
| SQLite | Permitted client-local cache/draft/outbox or migration source only | Not a shared-data authority |
| Android / Server Desktop | Authenticated clients of Mother Core | Client-local state never grants shared authority |
| Bridge/API | Authenticated transport boundary to Mother Core | Transport does not grant authority; security/pinning requirements remain |
| Identity and permissions | Core-owned authority in Mother Core | Owner decisions in ADR-041/049; lifecycle/security evidence remains governed by those ADRs |
| Migration | Owner-selected project-owned idempotent runner and mapping/reconciliation contract | Migration/cutover not authorized by this catalogue |
| Backup | Owner-selected restic engine and operating model | Exact release pin and restore evidence remain open |
| MCP/plugin runtime | Requirement only; no runtime/provider selected | GLF-BLK-044 remains NEEDS_ADR |
| Observability stack | Requirement only; no backend selected | GLF-BLK-045 remains NEEDS_ADR |
| Vector/RAG | No automatic memory extraction or default vector dependency | GLF-BLK-046 remains NEEDS_ADR; necessity evidence required |
| Voice | Frozen/parked | No implementation, runtime or model selection authorized |
| RRS / WS13–WS16 | Frozen/out of active scope | No work reopened by this catalogue |

## Adoption and evidence rules

- Exact versions, direct/transitive licenses, provenance, security advisories, supported platforms and resource impact must be verified before adoption.
- An architecture-label value is metadata, not a chronological stage, priority or implementation approval.
- A selected architecture/capability does not mean its implementation, host OS, supervisor, deployment boundary, migration/cutover procedure or production evidence is complete.
- Do not install or download every candidate automatically. A new runtime, external provider, gateway, database, crypto library or material dependency requires a focused compatibility/security/license review and a separate ADR where required.
- Keep frozen WS13–WS16 as research archive material, not active implementation assignments. Voice remains frozen.


## Owner-added candidate records — 2026-12-15

These 11 entries are CANDIDATE-only inventory records. Their presence does not authorize dependency adoption. Exact upstream identity, versions, release provenance and license evidence remain unverified where stated.

| ID | Candidate | Workstream | Purpose / evidence boundary | Status |
|---|---|---|---|---|
| GLF-CAN-138 | openapi-typescript | 09 Clients/UI | TypeScript OpenAPI type generation; exact release/license review required. | CANDIDATE |
| GLF-CAN-139 | Fabrikt | 09 Clients/UI | Kotlin OpenAPI client generation; exact upstream/version/license review required. | CANDIDATE |
| GLF-CAN-140 | taskito | 04 Workflow | Task/workflow candidate; canonical upstream and license not yet verified. | CANDIDATE |
| GLF-CAN-141 | pulse-queue | 04 Workflow | Queue candidate; canonical upstream and license not yet verified. | CANDIDATE |
| GLF-CAN-142 | keyring (Python) | 06 Identity | OS credential-store abstraction; backend custody and exact release licenses require review. | CANDIDATE |
| GLF-CAN-143 | tauri-plugin-secure-store | 06 Identity | Tauri secure-storage candidate; canonical upstream and platform semantics require verification. | CANDIDATE |
| GLF-CAN-144 | tracing + tracing-subscriber | 11 Observability | Rust structured tracing; redaction and data-export boundaries remain mandatory. | CANDIDATE |
| GLF-CAN-145 | qrcode (Python) / qrcode.react (TS) | 07 Bridge | QR enrollment presentation; QR payload must not expose reusable secrets. | CANDIDATE |
| GLF-CAN-146 | kotlinx-datetime | 07 Bridge | Kotlin date/time contract representation; exact artifact review required. | CANDIDATE |
| GLF-CAN-147 | pydantic-settings | 01 AI Core | Typed Core configuration; secrets must remain redacted and out of logs. | CANDIDATE |
| GLF-CAN-148 | alembic | 08 Data/Backup | Schema migration candidate; does not replace owner-selected project data-import runner. | CANDIDATE |
