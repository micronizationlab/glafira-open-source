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


## Stage 1 candidates

All rows below are **candidate-stage1** research entries, not approved dependencies. They are scoped to the local Android + Windows Core Lite Stage 1 profile. Candidate adoption must not introduce a hosted sync service or a new server; verify each candidate's runtime and adapter requirements against that boundary before treating it as topology-compatible. Pin versions and audit direct/transitive licenses before adoption.

| Status | Candidate | Upstream / source | License | Purpose | Target | Risk / review |
|---|---|---|---|---|---|---|
| candidate-stage1 | SyncForge | https://github.com/Arsenoal/syncforge | Apache-2.0 (repository metadata; verify release artifact) | Kotlin Multiplatform offline-sync candidate; evaluate durable ACK, tombstones and Room compatibility | Android | Medium — verify maturity, artifact provenance and conflict semantics |
| candidate-stage1 | Syncular | https://github.com/syncular/syncular | Apache-2.0 (verify exact release) | Reusable offline-first sync engine; upstream describes a self-hosted sync server, so assess whether its runtime/adapters can be embedded without adding a server before considering it compatible | Android / Desktop | Medium — Rust/TypeScript core, server requirement and adapter fit need a small proof of concept |
| candidate-stage1 | offline-sync-sdk | https://pypi.org/project/offline-sync-sdk/ | MIT (PyPI metadata; source provenance needs confirmation) | Python outbox/gateway candidate for local SQLite-backed synchronization | Core Lite | Medium — beta API; verify source repository, atomicity, idempotency and tombstone behavior |
| candidate-stage1 | local-engine-router | https://github.com/rxxusp/local-engine-router | MIT (verify exact tag) | Optional local model process/router selection; must remain disabled when no LLM is installed | Desktop / Core Lite | Medium — verify process isolation, allowlist and no-cloud-fallback behavior |
| candidate-stage1 | kotlinx.serialization | https://github.com/Kotlin/kotlinx.serialization | Apache-2.0 | Typed Kotlin JSON serialization for Android settings, queue records and contract payloads | Android | Low — keep schemas aligned with Contracts v1 |
| candidate-stage1 | Tink Java / Android | https://github.com/tink-crypto/tink-java | Apache-2.0 | Reviewed cryptographic primitives for envelope encryption and authenticated data; use established key-management design, not custom crypto | Android | Medium — key lifecycle and migration require security review |
| existing transitive dependency; candidate for explicit direct use | Pydantic | https://github.com/pydantic/pydantic | MIT | Already present transitively through FastAPI and pinned at 2.14.4 in `apps/mother-core/requirements.lock`; consider explicit direct dependency/schema-generation use separately | Core Lite | Low — distinguish current transitive use from any future direct-dependency decision; verify schema compatibility |
| candidate-stage1 | structlog | https://github.com/hynek/structlog | MIT OR Apache-2.0 | Structured, context-bound local logs with redaction-friendly event fields | Core Lite | Low — define secret redaction before adding fields |
| candidate-stage1 | Tenacity | https://github.com/jd/tenacity | Apache-2.0 | Bounded backoff for transient sync/IO failures; retry only idempotent operations and never duplicate a committed write | Core Lite | Low — explicit stop limits and exception allowlist required |
| candidate-stage1 | platformdirs | https://github.com/tox-dev/platformdirs | MIT | Resolve per-user config, state and data directories for Windows Core Lite without hard-coded paths | Core Lite | Low — keep secrets in OS-protected storage, not ordinary config files |
| candidate-stage1 | pytest | https://github.com/pytest-dev/pytest | MIT | Lightweight deterministic tests for queue replay, recovery, API validation and Windows-independent Core Lite logic | Core Lite / CI | Low — test dependency only; do not ship at runtime |

**Stage 1 boundary:** no mandatory model router, no hosted sync service, no new server, and no Stage 2 gateway. Core Lite has a local SQLite operation journal, but it is a persistence foundation—not a complete synchronization engine or an Android outbox fallback. The Android operation outbox, Bridge client and shared-data synchronization are not implemented yet. Listing a candidate does not authorize adding it to runtime dependencies; any candidate must pass a focused compatibility test first.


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
| offline-sync-sdk | SQLite-backed Python outbox/gateway for Core Lite | Unknown; measure storage, CPU and maintenance burden | Medium–high; beta API and source provenance require verification before a compatibility test | Core Lite SQLite journal plus a project-owned replay adapter |
| local-engine-router | Optional local model process selection and routing when a local model is installed | Unknown; depends on selected model/runtime and hardware | Medium; verify process isolation, allowlisting and explicit no-cloud-fallback behavior | Project-owned Model Router interface with optional llama.cpp adapter |
| kotlinx.serialization | Typed Kotlin serialization for Android settings and contract payloads | Unknown; measure APK impact and runtime allocation | Low–medium; verify generated schema compatibility with Contracts v1 | Android platform JSON APIs or another contract-compatible serializer |
| Tink Java / Android | Established cryptographic primitives for authenticated data and envelope encryption | Unknown; measure binary footprint and supported-platform constraints | High; key lifecycle, Android Keystore integration and migration require security review | Android Keystore and platform cryptographic APIs with reviewed protocols |
| Pydantic | Existing Core request-model validation; possible future explicit direct dependency/schema-generation use | Current transitive dependency is already pinned; incremental direct-use cost unknown | Low–medium; verify schema output and compatibility before changing dependency declarations | Existing FastAPI/Pydantic transitive use; explicit project-owned validation only where justified |
| structlog | Structured local Core Lite logs with context and redaction-friendly fields | Unknown; measure runtime overhead and log volume | Low; define and test secret redaction before adoption | Python standard-library logging with structured fields |
| Tenacity | Bounded retries for transient, idempotent Core Lite operations | Unknown; measure retry latency and operational impact | Low; configure stop limits and exception allowlist; ensure no retry of non-idempotent writes | Small project-owned bounded retry helper |
| platformdirs | Resolve Windows per-user config, state and data directories | Unknown; expected to be small but verify package footprint | Low; map existing paths and test upgrade/migration behavior | Python standard library and Windows known-folder APIs |
| pytest | Deterministic test coverage for queue replay, recovery and validation | Unknown; test-only dependency, not shipped at runtime | Low–medium; evaluate migration only if it materially improves the current unittest suite | Python unittest, already used by Core Lite |

No candidate is approved by this completeness record. Unknown cost, version, compatibility or license details remain selection blockers and must be measured or verified before adoption.

## Owner-approved Stage 1 / Stage 2 disposition map

This map applies the accepted architecture in ADR-0010–ADR-0016. The catalogue is not a second architecture authority: ADRs and executable contracts remain normative.

**Normative sources:** [ADR index](docs/architecture/adr/README.md), [ADR-0010 — Stage 1 authority](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0011 — Core Lite profile](docs/architecture/adr/0011-core-lite-profile.md), [ADR-0012 — offline sync](docs/architecture/adr/0012-offline-sync-protocol.md), [ADR-0013 — device trust](docs/architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router](docs/architecture/adr/0014-model-router-boundary.md), [ADR-0015 — temporary components and Stage 2 migration](docs/architecture/adr/0015-temporary-component-policy.md) and [ADR-0016 — authentication cryptography](docs/architecture/adr/0016-stage1-owner-authentication-cryptography.md).

### Delivery topology

- **Stage 1:** Windows Server Desktop = Tauri 2 + React/TypeScript UI shell; it supervises a separate Python 3.12/FastAPI Core Lite process. Core Lite owns SQLite and is the sole shared-data authority. Android is an authenticated client with device-local storage and a required but not yet implemented durable outbox (aggregate budget 1 MiB).
- **Bridge:** authenticated Android-to-Core Lite transport. The listener remains loopback-only until QR pairing, Ed25519 proof of possession, TLS/certificate pinning, scoped sessions, authorization and revocation are implemented and verified.
- **Stage 1 exclusions:** no separate server, PostgreSQL, Redis/Valkey, Docker, Ollama, server model, GPU or paid service is required. Model Router works with zero adapters; optional local llama.cpp is separately gated and disabled by default.
- **Stage 2:** full Mother Core replaces Core Lite as shared authority; PostgreSQL replaces SQLite; owner/device identity and Bridge/API move to the central Mother boundary. Redis/Valkey may be ephemeral coordination only. Ollama with approved Qwen profiles is the accepted server-runtime baseline under ADR-0014, subject to model digest, provenance, license and measured-capacity gates.
- **Permanent semantics:** domain interfaces, operation IDs/envelopes, idempotency outcomes, durable receipts/ACKs, tombstones, domain-specific conflict rules, authorization boundaries, Model Router contract and audit provenance survive the adapter migration.

### Component disposition

| Component / candidate group | Stage 1 | Stage 2 | Binding decision |
|---|---|---|---|
| Python 3.12 / FastAPI | **Selected / active** Core Lite runtime | Retained for full Mother Core | ADR-0010, ADR-0011 |
| Tauri 2 / React / TypeScript | **Selected / active** Windows UI shell; no business authority | Retained as Desktop client | ADR-0011 |
| SQLite | **Selected / active**; Core Lite is sole owner | Replaced by PostgreSQL through a verified migration | ADR-0011, ADR-0015 |
| PostgreSQL | Not required | **Selected** authoritative Mother persistence | ADR-0015 |
| Redis / Valkey | Not required | Optional ephemeral locks/rate limits/presence only; never durable authority | ADR-0012, ADR-0015 |
| Kotlin / Jetpack Compose | Selected Android production-client direction; current demo shell is not complete | Retained Android client | ADR-0003, ADR-0010 |
| Core operation journal / LocalTaskQueue | SQLite-backed durable records are active; not a full dispatcher | PostgreSQL durable task/operation store; Redis remains transient | ADR-0012, ADR-0015 |
| Android durable outbox | Required target, 1 MiB aggregate budget; not implemented yet | Retain client outbox and permanent operation semantics | ADR-0012 |
| Owner/device cryptography | Argon2id and Ed25519 verification dependencies are selected for Core Lite; Android private keys stay in Keystore | Central Mother identity; rotate sessions, never migrate bearer tokens or private keys | ADR-0013, ADR-0016 |
| Model Router | **Mandatory**; zero adapters is the default; optional local llama.cpp only after explicit resource/license gates | Retain boundary and add approved server adapters | ADR-0014 |
| Ollama / Qwen server profiles | Not required or activated | Accepted Stage 2 runtime/model baseline, subject to capacity, provenance and model-weight license gates | ADR-0014 |
| SyncForge / Syncular / offline-sync-sdk | Research candidates only; none selected. Syncular's self-hosted server requirement is not compatible with the no-new-server Stage 1 profile without a proven embedded mode | Alternatives only; no adoption decision | ADR-0012, ADR-0015 |
| local-engine-router | Not selected; use the project-owned Model Router interface | Re-evaluate only if a measured need justifies another runtime | ADR-0014 |
| kotlinx.serialization | Candidate only; no serializer dependency selected by this catalogue | Requires contract compatibility and dependency review | ADR-0012 |
| Tink Java / Android | Not selected as a blanket crypto dependency; use platform protected storage and the approved cryptographic boundary | Consider only for a distinct protocol need after security review | ADR-0013, ADR-0016 |
| Pydantic / structlog / Tenacity / platformdirs / pytest | Pydantic is already transitive through FastAPI; direct use is not separately approved. Other packages remain candidates, not selected additions. pytest is test-only. | Re-evaluate only for a measured requirement; no automatic runtime additions | ADR-0011, ADR-0015 |
| LangGraph / Semantic Kernel / Agno / Haystack / Koog | Not selected; deterministic Core and explicit workflow interfaces first | Alternatives only if measured orchestration need justifies a separate ADR | No orchestration framework selected |
| sqlite-vec / LanceDB / Mem0 / Qdrant / Milvus / pgvector / RAG frameworks | Not selected; structured SQLite records first, no vector DB/RAG dependency | Re-evaluate after PostgreSQL migration only against measured retrieval needs | No vector/RAG dependency selected |
| Temporal / n8n / Node-RED / NATS / RabbitMQ | Not selected; Core Lite owns durable task semantics | No default adoption; require a measured need and separate ADR | ADR-0012 |
| MCP / FastMCP / API gateways | No Stage 1 MCP runtime or gateway required; typed internal tool contract first | Possible adapters only after Core/tool policy is stable and security mapping is approved | ADR-0007; separate decision required |
| Keycloak / Authentik / OpenBao / OPA / Casbin | Not selected as Stage 1 identity authority; local owner/device model controls | Re-evaluate only if multi-owner/enterprise requirements justify it | ADR-0010, ADR-0013 |
| age / libsodium | Not selected as a blanket crypto layer; do not duplicate the approved crypto boundary | Consider only for a distinct format/protocol after security and license review | ADR-0013, ADR-0016 |
| Syncthing / libp2p / WebRTC / Headscale / Matrix | Not selected; Stage 1 uses the authenticated local Bridge boundary | No automatic P2P/mesh/messaging layer | ADR-0012, ADR-0013 |
| restic / Kopia / BorgBackup / MinIO | Not a Stage 1 dependency; backup/restore requirements remain mandatory | Exact tool selection remains open pending platform, encryption and recovery evaluation | ADR-0008; Backup/Restore Verification |
| Whisper / Vosk / Piper / sherpa-onnx | Voice is parked; no Stage 1 voice runtime | Later only after scope reopening and separate model/runtime license and privacy review | Product Scope Freeze |
| OpenTelemetry / Prometheus / Grafana / Loki / k6 / Testcontainers / Kermit | No mandatory external telemetry stack; use current privacy-safe diagnostics and deterministic CI | Optional self-hosted observability/load testing after measured need | ADR-0008 |
| Moby / Podman / Ansible / Caddy / Cosign / Renovate | No container/gateway requirement for Stage 1 Core Lite | Deployment/lifecycle candidates only; exact host OS, supervisor and isolation choices remain open pending evidence | ADR-0007, ADR-0015 |
| WS13–WS16 candidate products | Frozen; no collection, workforce network, token or B2B implementation | Frozen until v1.0 and explicit owner-approved scope reopening | Product Scope Freeze |

### Selection rules

- A catalogue entry is not an endorsement, dependency declaration, installation instruction or permission to deploy.
- Exact versions, direct/transitive licenses, provenance, security advisories, supported platforms and resource impact must be verified before adoption.
- A selected Stage 2 architecture target does not mean its implementation, host OS, supervisor, container boundary or migration/cutover procedure is already selected or deployed.
- Do not install or download every candidate automatically. A new runtime, external provider, gateway, database, crypto library or material dependency requires a focused compatibility/security/license review and a separate ADR where required.
- Keep frozen WS13–WS16 as research archive material, not Stage 2 activation backlog.
