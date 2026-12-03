# OSS Component Candidate Catalogue

**Every entry below is a research candidate, not an approved dependency.** Verify upstream repository, exact version, license, maintenance, security and platform support at selection time.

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


## WS13–WS15 research candidates and open areas

| Workstream | Candidate / area | Current status and required review |
|---|---|---|
| WS13 External OSINT | [Maigret](https://github.com/soxoj/maigret) | User-supplied research candidate. Verify exact version, license, source coverage/terms, privacy and abuse risks, false positives, rate limits and permitted use. |
| WS13 External OSINT | [Holehe](https://github.com/megadose/holehe) | User-supplied research candidate. Account-existence discovery is high-abuse; require strict lawful-purpose gates, anti-enumeration controls and legal/security review. Do not enable by default. |
| WS13 External OSINT | FSSP, Fedresurs, GAS "Pravosudie" | Source categories named for investigation. Prefer official interfaces and documented access terms; verify data restrictions, personal-data handling, freshness and redistribution rights individually. |
| WS14 Internal workforce | Capability registry, task scheduler, result verification, reputation/fraud controls | No implementation candidate selected. Compare mature queue/scheduler, attestation, policy, telemetry and anti-abuse components only after task protocol and threat model are defined. |
| WS15 Token economy | Append-only ledger / double-entry accounting | No ledger engine selected. Compare database-backed ledger designs and mature accounting components after transferability, custody and legal classification are decided. |

All entries are research leads only. A project name or source category in this table is not permission to collect data or deploy a component.
