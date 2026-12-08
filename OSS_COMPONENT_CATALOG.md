# OSS Component Candidate Catalogue

**This catalogue contains research candidates and an owner-approved staged integration map.** Candidate entries are not approved dependencies; verify exact upstream version, license, maintenance, security and platform support before implementation or distribution.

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

Some candidates may use copyleft, source-available, dual or custom terms. Do not assume n8n, MinIO, Piper or Grafana-related projects have permissive or interchangeable licenses. Verify exact repository, version, edition and intended use with legal review. The project's own license remains TBD.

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

## Owner-approved staged integration map — 2026-12-08

This section applies the accepted architecture in ADR-0010–ADR-0016. It supersedes older topology descriptions in research notes and earlier ADRs where they conflict. The catalogue is not a second architecture authority: ADRs and executable contracts remain normative. Normative sources: [ADR index](docs/architecture/adr/README.md), [ADR-0010 — Stage 1 authority](docs/architecture/adr/0010-stage1-authority-model.md), [ADR-0011 — Core Lite profile](docs/architecture/adr/0011-core-lite-profile.md), [ADR-0012 — offline sync](docs/architecture/adr/0012-offline-sync-protocol.md), [ADR-0013 — device trust](docs/architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router](docs/architecture/adr/0014-model-router-boundary.md) and [ADR-0015 — Stage 2 migration](docs/architecture/adr/0015-temporary-component-policy.md).

### Delivery topology

- **Stage 1:** Windows Desktop = Tauri 2 + React/TypeScript presentation shell, separate Python 3.12/FastAPI Core Lite process, and SQLite owned only by Core Lite. Android is an authenticated client with device-local storage. A durable Android outbox with an aggregate 1 MiB budget is required by the Stage 1 target but is not implemented yet. Core Lite is the sole Stage 1 shared-data authority.
- **Stage 2:** move shared authority to the full Mother Core; migrate durable storage from SQLite to PostgreSQL; replace local owner/device identity and pairing with central Mother identity; replace the local Bridge/LAN transport with the authenticated Stage 2 Bridge/API; deliver ordinary GLAFIRA Desktop as a profile of the same modular desktop codebase with server-administration modules excluded.
- **Permanent across stages:** domain/application interfaces, operation envelopes and IDs, idempotency, durable receipts/ACK semantics, tombstones, domain-specific conflict rules, authorization boundaries, Model Router contract, audit provenance and export/import semantics.
- **Temporary Stage 1 adapters:** SQLite persistence, SQLite-backed LocalTaskQueue/operation journal, local owner/device registry and QR pairing, local Bridge/LAN transport. Keep these behind ports. Stage 2 migration must preserve IDs, idempotency outcomes, receipts, tombstones, cursors and audit provenance.
- **Stage 2 server baseline:** PostgreSQL is authoritative. Redis/Valkey is optional and ephemeral only (locks, rate limits, presence/cache); it never owns durable tasks or operation history. Ollama remains the accepted Stage 2 server runtime baseline under ADR-0014, with owner-approved Qwen profiles behind Model Router; later ADRs may supersede this runtime choice. Stage 1 does not require PostgreSQL, Redis, Docker, server models, GPU or paid services.
- **No automatic third-party installation:** Stage 2 activation means switching to the already specified adapter/profile after migration and acceptance gates pass. It does not mean downloading every catalogue project at runtime. A replacement library, new service, external provider or material dependency still requires exact-version, license, security, resource and migration review and (where required) a separate ADR.

### Component disposition register

| Capability / catalogue candidates | Stage 1 disposition | Stage 2 disposition | Binding architecture decision |
|---|---|---|---|
| Python, FastAPI | **Selected / active** for Core Lite | Retain for Mother Core | ADR-0010, ADR-0011 |
| Tauri, React, TypeScript | **Selected / active** desktop shell; UI only, no business authority | Retain as Desktop client; ordinary Desktop profile excludes admin modules | ADR-0011, ADR-0006 |
| SQLite | **Selected / active**; Core Lite is sole owner | Replace with PostgreSQL through storage adapter and verified migration | ADR-0010, ADR-0011, ADR-0015 |
| Kotlin / Jetpack Compose | **Selected** Android production client direction | Retain Android client | ADR-0001–0003 |
| Operation log, LocalTaskQueue | Core Lite SQLite operation journal is active; bounded durable Android outbox is a required target and remains pending implementation | PostgreSQL durable operation/task store; Redis optional transient coordination | ADR-0012, ADR-0015 |
| QR pairing, Ed25519, TLS/pinning, Argon2id | Local owner/device identity and protected device keys; use the exact approved crypto dependencies in ADR-0016 | Migrate public device identity and trust semantics to Mother; rotate sessions, never migrate bearer tokens or private keys | ADR-0013, ADR-0016 |
| Model Router | Mandatory provider-neutral interface; Core works with zero models; optional local llama.cpp adapter only when enabled and resource/license gates pass | Retain interface; add approved Ollama server adapters and Qwen general/coding profiles | ADR-0001, ADR-0014 |
| llama.cpp / Qwen Android artifact | Optional, disabled by default unless device benchmark and artifact gates pass | May remain an optional device-local profile; not shared Mother authority | ADR-0001, ADR-0014, ADR-0015 |
| Ollama / Qwen server profiles | Not required or activated in Stage 1 | Accepted Stage 2 server baseline; immutable model digest, provenance, license and measured capacity required | ADR-0001, ADR-0007, ADR-0014 |
| PostgreSQL | Not required | **Selected** authoritative Mother persistence | ADR-0001, ADR-0015 |
| Redis / Valkey | Not required | Optional ephemeral coordination only; never durable authority | ADR-0001, ADR-0012, ADR-0015 |
| LangGraph, Semantic Kernel, Agno, Haystack, Koog | Not selected; deterministic Core and explicit workflow interfaces first | Remain alternatives only; introduce only if measured orchestration need justifies added runtime and an ADR | ADR-0001; no orchestration framework selected |
| vLLM, LocalAI, LiteLLM | Not selected; no Stage 1 model server/proxy | Alternatives to accepted Ollama baseline, not automatic additions; require measured need and ADR | ADR-0001, ADR-0014 |
| sqlite-vec, LanceDB, Mem0, Qdrant, Milvus, pgvector, LlamaIndex, RAGFlow | Not selected; structured SQLite records first, no vector database | Re-evaluate only against measured retrieval need after PostgreSQL migration; indexes remain rebuildable derived data | ADR-0001, ADR-0007 |
| Temporal, n8n, Node-RED, NATS, RabbitMQ | Not selected; durable task semantics implemented in Core Lite | No default adoption; Redis remains transient only. Add a workflow/broker product only for a measured requirement and separate ADR | ADR-0001, ADR-0012 |
| MCP / FastMCP | Typed internal tool contract first; no Stage 1 MCP runtime required | Possible adapter after Core/tool policy is stable; explicit security and permission mapping required | ADR-0007; Owner Decision Queue |
| Dify, APISIX, Envoy | Not selected; no gateway/low-code service in local Stage 1 | Alternatives only if deployment topology, scale or integration needs justify them | ADR-0001, ADR-0015 |
| Keycloak, Authentik, OpenBao, OPA, Casbin | Not selected as Stage 1 identity authority; local owner/device model is defined in ADR-0013 | Re-evaluate only if multi-owner/enterprise identity or policy scale requires it; do not replace the owner/device permission model implicitly | ADR-0010, ADR-0013 |
| age, libsodium | Not selected as blanket crypto layer; use approved cryptography boundary and platform protected storage | May be used only for a distinct, justified format/protocol after security and license review | ADR-0013, ADR-0016 |
| Syncthing, libp2p, WebRTC, Headscale, Matrix Synapse | Not selected; Stage 1 uses authenticated local Bridge/LAN transport | No automatic P2P/mesh/messaging layer; reconsider only if the approved product scope requires it | ADR-0012, ADR-0013 |
| PostgreSQL backup tools: restic, Kopia, BorgBackup, MinIO | Not a Stage 1 dependency | Backup/restore implementation must satisfy the accepted backup policy; select exact tools only after platform, encryption, recovery and license evaluation | ADR-0008; BACKUP_RESTORE_VERIFICATION |
| Kotlin UI libraries, Flutter, Compose Multiplatform, Vico, fl_chart | Kotlin/Compose is the Android direction; alternatives are not parallel UI stacks | Retain selected platform UI; do not add Flutter or duplicate chart frameworks without an ADR | ADR-0001–0003 |
| Tauri/Radix/shadcn/Tailwind, chart/table libraries, icon families, fonts | Use only components already pinned/accepted by the design-system and dependency ledgers | Continue shared design system across desktop profiles; every asset/font/icon retains provenance and license evidence | Design-system ADR/specs and asset ledger |
| Whisper, whisper.cpp, Vosk, Piper, sherpa-onnx | Voice is parked; no Stage 1 voice runtime | Later capability only after voice scope is reopened and model/runtime licenses, privacy and device lifecycle are approved | ADR-0006, ADR-0007; Product Scope Freeze |
| OpenTelemetry Collector, Prometheus, Grafana, Loki, k6, Testcontainers, Kermit | Use existing privacy-safe logs and deterministic CI; no mandatory external telemetry stack | Select local/self-hosted observability and load-test components when deployment evidence justifies them; telemetry remains privacy-graded and optional | ADR-0008; PRIVACY_TELEMETRY_SPEC |
| Moby, Podman, Ansible, Caddy, Cosign, Renovate | No Docker/container requirement for Stage 1 Core Lite | Deployment, worker isolation, signing and update automation candidates for Stage 2; select per host OS/security model, do not install all as a bundle | ADR-0007, ADR-0008, ADR-0015 |
| Maigret, Holehe, FSSP, Fedresurs, GAS Pravosudie (WS13) | Frozen; no collection or integration | Frozen until v1.0 and explicit scope reopening; legal/privacy/abuse review required | ADR-0006; Product Scope Freeze |
| WS14 workforce / distributed execution candidates | Frozen; no node recruitment or distributed execution | Frozen until v1.0 and explicit scope reopening; consent, isolation, verification and anti-abuse policy required | ADR-0006; Product Scope Freeze |
| WS15 ledger/token candidates | Frozen; no token/payment/transfer implementation | Frozen until v1.0 and explicit legal/accounting/security approval | ADR-0006; Product Scope Freeze |
| WS16 B2B campaigns | Frozen | Frozen until v1.0; depends on WS13–WS15 reopening | ADR-0006; Product Scope Freeze |
| Stage 1 sync candidates: SyncForge, Syncular, offline-sync-sdk | Not selected; remain research candidates. Syncular's self-hosted sync server is not compatible with the no-new-server Stage 1 profile unless an embedded/no-server proof establishes otherwise | Re-evaluate only against the authenticated Bridge and permanent operation semantics; no automatic adoption | ADR-0012, ADR-0015 |
| Stage 1 model router candidate: local-engine-router | Not selected; the project-owned Model Router with zero adapters is the accepted Stage 1 baseline | Re-evaluate only if a measured requirement justifies an additional router/runtime | ADR-0014 |
| Stage 1 serialization candidate: kotlinx.serialization | Candidate only; no new serializer is approved by catalogue listing | Use only after Contracts v1 compatibility and dependency/license review | ADR-0012 |
| Stage 1 crypto candidate: Tink Java/Android | Not selected as a blanket crypto dependency; use Android Keystore and the exact approved cryptographic boundary | Consider only for a distinct protocol need after security review | ADR-0013, ADR-0016 |
| Pydantic, structlog, Tenacity, platformdirs, pytest | Pydantic is already transitive through FastAPI; direct dependency use is not separately approved. The others remain candidates, not selected additions | Re-evaluate per measured need; pytest is test-only and must not be shipped at runtime | ADR-0011, ADR-0015 |

### Suggested Stage 2 migration sequence (non-normative)

The following is a planning outline, not an additional owner-approved deployment decision. Exact host OS, supervisor, container boundary, migration window and cutover procedure remain subject to implementation evidence and any required later ADR/owner approval.

1. **Compatibility freeze:** Stage 1 domain interfaces, operation envelope, idempotency and durable receipt semantics pass contract and migration tests.
2. **Export rehearsal:** export SQLite records with IDs, schema versions, receipts, tombstones, cursors and audit provenance; verify counts and hashes.
3. **Mother Core deployment:** deploy the Python/FastAPI modular Mother Core on owner-controlled infrastructure with PostgreSQL. The exact host OS, supervisor and container boundary are selected from measured deployment requirements.
4. **Authority migration rehearsal:** import shared state into PostgreSQL in an isolated rehearsal; compare record counts, hashes, IDs, receipts, tombstones, cursors and audit provenance. Do not switch the live authority during rehearsal.
5. **Identity and Bridge migration:** move owner/device enrollment and revocation to Mother; retain public-key identity where valid, rotate sessions, replace local Bridge transport with authenticated Stage 2 API. Private keys never migrate.
6. **Model activation:** enable Ollama and approved Qwen profiles behind Model Router only after host capacity, immutable model digests, provenance and model-weight licenses pass. External APIs remain disabled unless explicitly enabled by the owner.
7. **Optional infrastructure:** add Redis/Valkey only for measured transient coordination; add observability, backup, container or gateway components only after their own operational and security evidence passes.
8. **Ordinary Desktop profile:** build the same modular desktop codebase without server-administration modules; preserve the Stage 1 Server Desktop admin profile as a separate permissioned build configuration.
9. **Pre-cutover acceptance:** pass migration rollback/recovery, duplicate/reordered operation, revocation, outage/reconnect, backup restore, load/resource and security tests; reconcile the rehearsal export/import evidence and confirm there is no data loss or duplicate effect.
10. **Final cutover window:** temporarily stop accepting new shared writes at Core Lite while allowing device-local drafts and pending outbox records to continue. Drain in-flight commits, take a final consistent snapshot, and import/reconcile every accepted operation and durable receipt through a recorded watermark. Do not ACK an operation that is absent from the final import; keep unacknowledged Android operations pending with their original IDs and idempotency keys.
11. **Authority cutover:** only after every acceptance gate passes, the final watermark and receipts reconcile, and the owner authorizes the transition, atomically switch the single authoritative adapter to PostgreSQL and then resume shared writes. Enforce one authority throughout: no split-brain period, silent dual writes or automatic production cutover.

### Implementation rule

Keep research candidates and selected-but-not-yet-integrated components in the candidate register. Add a dependency-ledger entry only after the exact dependency is resolved and integrated into the relevant packaging lockfile; strict license CI expects the ledger to describe actual resolved dependencies, not proposals. Before bundling, record exact pins and direct/transitive license and provenance evidence. A Stage 2 item may be marked **planned** because its architecture and migration target are accepted; it must not be described as implemented or silently downloaded/enabled. Frozen WS13–WS16 entries remain research archive material and are not Stage 2 activation backlog.


