# Portfolio-wide OSS second-pass screening — 2026-12-18

**Status:** first-wave discovery record; no candidate is selected or approved.
**Scope:** workstreams 00–16 in `docs/governance/CROSS_STAGE_REUSABLE_BLOCK_INTEGRATION_MAP.md`.
**Boundary:** research only. No runtime dependency, implementation, architecture decision, GLF-CAN ID, GAP_CODE, license approval or product-scope reopening is created here.

## 1. New candidate leads

| Workstream | Upstream | Repository license signal | Potential use | Disposition / constraints |
|---|---|---|---|---|
| 00 Governance | [OpenSSF Scorecard](https://github.com/ossf/scorecard) | Apache-2.0 | Independent security-health signals for upstream OSS and GLAFIRA repositories; complements SBOM, OSV and license review. | POC candidate. Public-repo GitHub Action supported; private repos require GitHub Advanced Security. Publishing results requires OIDC permissions. Do not add workflow or merge gate in this task. |
| 00 Secrets workflow | [Mozilla SOPS](https://github.com/getsops/sops) | MPL-2.0 | Encrypt structured secrets/config files using age or cloud KMS. | Low-priority candidate; MPL-2.0 review required. It does not create/update GitHub Actions Secrets and is not a substitute for the #1173 proxy secret. |
| 01 AI Core | [PydanticAI](https://github.com/pydantic/pydantic-ai) | MIT | Typed agent/tool inputs and outputs, model adapters and structured validation. | POC candidate behind Core contracts and Model Router. Disable/constrain provider fallback; no implicit cloud fallback. Core retains identity, approvals, task truth and permissions. |
| 01 AI Core | [Hugging Face smolagents](https://github.com/huggingface/smolagents) | Apache-2.0 | Compact agent framework, including code-agent patterns. | Research only. Code execution needs a separately hardened sandbox; no arbitrary code execution is authorized. |
| 02 Model runtime | [ExecuTorch](https://github.com/pytorch/executorch) | BSD-style license | On-device inference runtime with Kotlin/Java APIs and mobile/edge targets. | POC candidate only; not a drop-in GGUF/llama.cpp replacement. Model export/operator coverage, quantization, APK size, RAM/thermal/battery and model-weight licenses require measurement. Android-local inference remains optional and disabled by default. |
| 03 Memory | [Graphiti](https://github.com/Memory-Agents/graphiti) | Apache-2.0 per upstream organization metadata; exact release/transitive notices pending | Temporal knowledge graph for incremental agent context and historical queries. | Comparative POC only. README lists Neo4j/FalkorDB/Kuzu and defaults to OpenAI for inference/embeddings. Verify local-provider support, telemetry opt-out, storage cost and ACL-filtered retrieval. Never becomes authoritative memory. |
| 03 Memory | [Cognee](https://github.com/topoteretes/cognee) | Apache-2.0 | Agent-memory SDK and graph/RAG pipeline. | Comparative POC only. Inspect backend matrix, model-provider defaults, transitive graph/vector dependencies, retention/purge, provenance and data egress. No automatic extraction or default vector DB. |
| 04 Workflow | [Hatchet](https://github.com/hatchet-dev/hatchet) | MIT | Background task queues, durable workflows, retries and task observability. | Research only; compare with the existing Core task/effect journal. Adds infrastructure/storage and must not become a second durable source of truth or imply a database selection. |
| 05 Plugin runtime | [Extism](https://github.com/extism/extism) | BSD-3-Clause | WebAssembly plugin framework with host-controlled HTTP, runtime limits and multi-language SDKs. | High-value compatibility POC against the existing Rust/Wasm host: ABI, fuel/memory/time limits, host-call allowlist, WASI, signatures, provenance and Windows targets. No parallel runtime without a measured gap. |
| 05 / 14 Sandbox | [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | Apache-2.0 | Isolated execution environments with Docker/Kubernetes backends, SDKs, egress controls and credential injection. | Future/gated research only. Adds a FastAPI control plane and runtime infrastructure; local mode requires Docker, scale mode Kubernetes. Does not authorize agent code execution, third-party workers or Kubernetes adoption. |
| 06 Authorization policy | [Cedar](https://github.com/cedar-policy/cedar) | Apache-2.0 | Rust policy language/evaluator for fine-grained RBAC/ABAC, separable from application code. | Policy POC candidate against the Owner-approved R0–R3 matrix. Core retains identity and authorization authority; Cedar cannot replace action-bound proof verification. |
| 06 Relationship authorization | [OpenFGA](https://github.com/openfga/openfga) | Apache-2.0 | Relationship-based permissions with HTTP/gRPC APIs and SDKs. | Low-priority comparison only. Adds a separate service and storage/model; SQLite support is beta. Not needed for the current Owner/Device/session/permission chain and must not become a second authority. |
| 07 Sync | [Electric](https://github.com/electric-sql/electric) | Apache-2.0 | PostgreSQL read-path replication/partial sync for future read models. | Not a current replacement: read path only, PostgreSQL-specific; does not replace operation submit, idempotency, receipts, ACKs, tombstones or revocation checks. No database choice follows. |
| 07 Sync | [PowerSync Service](https://github.com/powersync-ja/powersync-service) | FSL-1.1-ALv2 currently; future Apache-2.0 grant | Kotlin and other client SDKs plus a self-hosted sync service. | Do not promote: service license differs from client SDK licenses and currently has a competing-use restriction until the future grant takes effect. Review service and SDK separately. |
| 08 Files / extraction | [Apache Tika](https://github.com/apache/tika) | Apache-2.0 | Broad document detection/extraction; Tika 4.x emits Markdown and supports forked parser workers for isolation. | Strong server-side POC candidate. Current 4.1.0 release; Java 17 runtime requirement. Measure RAM/latency and parser isolation; disable external VLM/provider calls. This is not OCR approval and does not reintroduce excluded Tesseract. |
| 10 Voice | [Moonshine Voice](https://github.com/moonshine-ai/moonshine) | MIT code; most STT models MIT, with enumerated legacy non-English model exceptions; TTS assets have separate terms | On-device streaming STT across Android/Windows and other platforms; small models for low-resource profiles. | Frozen/future research only. Voice remains frozen. Verify exact language/model asset; no microphone/background listening or model distribution is authorized. |
| 15 Token ledger | [TigerBeetle](https://github.com/tigerbeetle/tigerbeetle) | Apache-2.0 | Dedicated financial-transactions database with safety/performance focus. | Gated research only; separate database/runtime (Zig), not a drop-in accounting ledger library. No issuance, balances, transfers, custody or production DB choice is authorized. |

## 2. Existing exclusions and license traps preserved

- **Docling (GLF-CAN-101) and Tesseract (GLF-CAN-103) remain intentionally omitted** under the existing Owner-specified exclusion in `BLOCK_REGISTRY.md`. They are not reintroduced.
- OpenObserve Open Source Edition is AGPL-3.0; not recommended for the Apache-2.0 project direction without a separate legal decision.
- PowerSync Service uses FSL-1.1-ALv2 today; do not infer its service license from client SDK licenses.
- Moonshine's MIT default does not cover every legacy non-English model or TTS asset.
- Model runtime license and model-weight license remain separate records.
- No external framework may become a second identity, policy, memory, operation, ledger or audit authority.

## 3. Workstream coverage and remaining scan

This is a **first wave**, not an exhaustive candidate census. Workstreams 00–16 were screened against the current catalogue/registry; the next targeted passes remain:

- **09 Android/Desktop/design:** exact Tauri 2 plugins, accessible native UI components and window-state alternatives not already catalogued.
- **12 Deployment/update:** signature/provenance, host hardening and reproducible-release tools without adding Kubernetes or changing the accepted Podman profile.
- **13 External Kadrovik/OSINT:** official-source access terms, source registry and evidence provenance only; no automated enumeration/collection.
- **14 Internal workforce:** sandbox lifecycle, attestation, task lease and independent result verification only; no third-party execution.
- **16 B2B:** tenant isolation, audit and entitlement design only; no live customer data, billing or paid workflow.
- All candidates above still need exact version/commit, direct/transitive license and notice inventory, security advisories, platform support, resource tests, data-egress review and exit strategy.

## 4. Recommended comparative proofs (not implementation approvals)

1. Extism vs the existing Rust/Wasm host: ABI, fuel/memory/time limits, host-call allowlist, filesystem/network denial, signing/provenance and Windows compatibility.
2. Cedar vs current Core authorization: encode a small R0–R3 policy set; compare determinism, auditability, policy versioning and fail-closed behavior.
3. Apache Tika 4.1.0: parse representative PDF/DOCX/XLSX/HTML fixtures in isolated workers; measure RAM/CPU/output stability and disable network-backed parsers.
4. PydanticAI vs smolagents: typed tool contracts, cancellation, persistence, local Model Router integration and no-cloud-fallback behavior.
5. ExecuTorch: one supported small model on the minimum Android reference device; measure APK size, peak RSS, latency, battery and thermal behavior against the existing llama.cpp target.
6. Graphiti vs Cognee vs existing memory: synthetic non-sensitive fixtures; compare temporal update/rollback, ACL enforcement, provenance, local-only inference and storage overhead.
7. TigerBeetle: only after WS15 legal/economic gates; compare debit/credit invariants, idempotency, reconciliation, backup/restore and operating burden against a project-owned ledger design.

## 5. Source links

- [OpenSSF Scorecard](https://github.com/ossf/scorecard) · [SOPS](https://github.com/getsops/sops)
- [PydanticAI](https://github.com/pydantic/pydantic-ai) · [smolagents](https://github.com/huggingface/smolagents)
- [ExecuTorch](https://github.com/pytorch/executorch) · [Graphiti](https://github.com/Memory-Agents/graphiti) · [Cognee](https://github.com/topoteretes/cognee)
- [Hatchet](https://github.com/hatchet-dev/hatchet) · [Extism](https://github.com/extism/extism) · [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox)
- [Cedar](https://github.com/cedar-policy/cedar) · [OpenFGA](https://github.com/openfga/openfga)
- [Electric](https://github.com/electric-sql/electric) · [PowerSync Service license](https://github.com/powersync-ja/powersync-service/blob/main/service/LICENSE)
- [Apache Tika](https://github.com/apache/tika) · [Moonshine Voice](https://github.com/moonshine-ai/moonshine) · [TigerBeetle](https://github.com/tigerbeetle/tigerbeetle)


## Trusted-main acquisition scheduling correction

PR #1235 merged the four exact pinned source selections. Its first post-merge workflow run (#50294048366) failed with zero jobs; therefore no source archive was acquired. A separate workflow-only correction now uses an explicit GitHub expression for main pushes and manual dispatch on main. PRs remain test-only and receive no proxy secret. Archive acquisition is still unverified until a successful trusted-main run and inventory artifact are inspected.
