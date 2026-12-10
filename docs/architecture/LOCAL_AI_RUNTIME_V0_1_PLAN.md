# Local AI Runtime v0.1 — Scope, Architecture and Delivery Estimate

**Status:** Android local-inference slice within the owner-approved Stage 1 server-hosted topology. The accepted technology baseline remains FastAPI/PostgreSQL/Redis/Ollama for server Mother and Kotlin/Jetpack Compose with llama.cpp for the optional bounded Android-local inference capability, under ADR-0001/0002. Production release, server manifest pinning, distribution rights, minimum-device suitability and deployment remain evidence-gated.

> **Scope and authority note:** This document specifies only the Android-local inference/runtime slice. Stage 1 has two user-facing clients—GLAFIRA Android and GLAFIRA Server Desktop—and a server-hosted Mother main Core. Android-local inference may support explicitly approved lightweight/device-local functions; it is not a local Mother Core, server fallback authority, task scheduler or substitute for server-side policy, shared memory or orchestration. Server Mother remains authoritative whether or not Android local inference is available.

## Owner-approved model boundary clarification — 2026-12-06

Server inference is self-hosted on the owner's computer through the Ollama runtime selected in ADR-0001. Qwen2.5-14B-Instruct is the primary general model; the Qwen2.5-Coder profiles are specialized models. The server Model Router may dispatch to multiple approved models concurrently when host resources permit. This Android plan covers only the optional device-local llama.cpp adapter; it does not create a local Mother Core or server-authority fallback.

Android local models target compact sizes around 1B parameters. The already selected Qwen2.5-1.5B GGUF remains a conditional exception and must pass real-device RAM, thermal, battery and stability tests. No local model is required for app startup or deterministic local operations.

## 1. Goal and scope

Prove one useful local-first AI vertical slice on a real Android device before expanding the platform or ecosystem. v0.1 is a single-device Android proof of capability, not a complete five-product ecosystem.

Included:
- minimal Android interaction shell and deterministic local command path;
- provider-neutral model-runtime contract and one replaceable Android backend adapter;
- optional local inference; the app remains usable when no model is installed or loaded;
- structured local memory and full-text search;
- local permission/key boundaries and privacy-minimized diagnostics;
- resource governance for memory, CPU, thermal state, battery, storage and foreground/background lifecycle;
- reproducible tests on an explicitly selected minimum Android device.

The thin UI shell is permitted as a testable surface. Advanced UI, cross-platform shared UI, voice, multi-device sync, remote Mother, Agent, OSINT, workforce and token-economy implementation are not v0.1 dependencies.

## 2. Ownership

| Concern | Owner | Boundary |
|---|---|---|
| Intent interpretation and plan proposal | WS01 | Produces typed plans; does not own runtime lifecycle, resource reservations or authorization |
| Model Runtime Abstraction | WS02 | Provider-neutral load/run/stream/cancel/unload/capability contract; backend code stays in adapters |
| Local Resource Governor | WS02, platform adapters in WS09 | Resource budgets and deterministic admission/degradation; OS APIs are adapters |
| Personal memory | WS03 | Structured records, provenance, retention/deletion and search; vector index is optional derived data |
| Durable tasks | WS04 | Owns task state, attempts, retry/cancel/reconciliation |
| KeyVault and authorization | WS06 | Owns secret/key operations and permissions; business modules never receive raw key bytes |
| Android lifecycle/UI | WS09 | Thin shell, permissions and platform lifecycle adapters |
| Measurements and acceptance | WS11 | Startup, RAM, thermal, battery, crash, offline and recovery evidence |
| Packaging and model distribution | WS12 | Verifiable artifacts, hashes, provenance, license notices and rollback |

Do not create a separate deployed service or workstream solely for runtime abstraction or resource governance. Keep both as independently testable WS02 contracts until an ADR proves a split is necessary.

## 3. Model Runtime Abstraction

Define a backend-neutral contract for capability discovery, artifact verification, resource-aware preparation, asynchronous load, typed generation/streaming, cancellation, unload and health reporting. Required states: unavailable, checking, downloading, verifying, ready-to-load, loading, ready, running, degraded, unloading and failed.

Backend-specific types must not leak into WS01, WS03 or UI. Capability negotiation is explicit; identical outputs or feature parity across backends are not promised.

llama.cpp was initially evaluated as a candidate and is now selected for the v0.1 Android runtime by ADR-0001. The exact build revision, ABI/device compatibility, native crash behavior, package size, license obligations and real-device performance remain release gates. ONNX Runtime remains an alternative only if measured evidence justifies reopening the ADR. JNI/NDK integration is a measured implementation detail, not an architectural assumption. MLX/Core ML are later Apple-platform candidates, not Android dependencies.

## 4. Local Resource Governor

Inputs include available memory, CPU load, thermal status, battery/charging/saver state, foreground/background state, model/context/KV-cache estimate, user limits and free storage.

Deterministic decisions: allow, allow-degraded, defer, reject or unload-required. The governor may shorten context/output budgets, lower concurrency, unload idle models, pause downloads or defer inference. It may not silently enable cloud fallback, upload prompts or override local-only settings.

Android WorkManager, thermal and battery APIs are platform adapters, not a universal scheduler contract. Background inference is best-effort; continuous execution is not promised.

## 5. Memory v0.1

Start with structured local storage and deterministic full-text search. SQLite + FTS5 is a candidate baseline subject to encryption, migration and benchmark review. Do not select Chroma, Qdrant, Milvus, DuckDB or a vector extension by analogy alone.

Records need stable IDs, owner/scope, classification, provenance, timestamps, retention/deletion state and schema version. Embeddings and vector indexes, if later justified, are rebuildable derived indexes and never the only copy of memory. Key material stays outside the database.

## 6. Security and privacy

- All tool side effects pass WS06 authorization at execution time; model output is untrusted.
- KeyVault owns API credentials, database-encryption keys and device-authentication key operations.
- Android Keystore and Apple Keychain/Secure Enclave are platform candidates; exact APIs, non-exportability and recovery behavior require platform ADRs.
- Raw key bytes never reach business modules, model context, logs or analytics.
- Local-only mode must be enforceable and testable in airplane mode.
- Telemetry is metadata-only by default; prompt/response capture is off unless separately and explicitly enabled.

## 7. Android acceptance gate

Test on a named physical minimum device. Record OS/build, RAM/storage, battery/thermal state, app build, model hash/quantization and settings.

1. Cold launch with model absent reaches an interactive deterministic shell.
2. Airplane mode supports core local commands, structured memory and any installed local inference without network calls.
3. Missing/corrupt/wrong-hash model is rejected safely without app-wide crash.
4. Model load/inference is exercised under low memory, low battery, thermal and storage pressure.
5. Background/foreground, process death and restart reconcile state without duplicate execution.
6. Cancellation during load/generation releases native resources.
7. Locked/denied/invalidated key access has no plaintext fallback.
8. Database migration, backup, clean restore and corrupt-backup rejection pass.
9. Network capture confirms no prompt/response egress in local-only mode.
10. Repeated runs produce crash/ANR and benchmark artifacts.

The proposed cold app-to-interactive target under 5 seconds and zero observed offline crashes are provisional hypotheses, not approved SLOs. Measure first, define device/test conditions, then request owner approval. Zero observed crashes applies only to the documented test corpus and repetitions.

## 8. Rough engineering estimate

Assumptions: one experienced Android/native engineer, part-time test/review support, existing repository CI, no production UI polish, no remote server and no model training. These are person-days, not calendar dates.

| Work package | Estimate |
|---|---:|
| Contracts, ADR and device/test profile | 3–5 |
| Runtime interface, state machine and fake-backend tests | 4–6 |
| Android native backend spike and one load/generate path | 8–14 |
| Resource governor and Android lifecycle adapters | 5–8 |
| Structured memory, FTS and migrations | 4–7 |
| KeyVault boundary and local-only network controls | 4–7 |
| Benchmark harness, device runs, recovery and fixes | 8–12 |
| **Total vertical slice** | **36–59 person-days** |

Add 20–30% planning reserve for native ABI/device compatibility, model packaging or OS lifecycle rework. Model weights, device procurement, legal review and external infrastructure are excluded. Do not turn this estimate into a date until device profile, model candidate and staffing are approved.

## 9. Deferred and go/no-go

Deferred from this Android runtime slice: iOS implementation, server Mother runtime implementation details (specified by separate Core/deployment work), voice, vector retrieval, Agent product implementation, WS13–WS16 implementation and production SLOs. The server-hosted Mother Core remains part of Stage 1 topology; this Android plan does not implement it. Server Desktop UI technology is separately selected as React + TypeScript + Vite in ADR-0007. The Stage 1 synchronization protocol is separately selected as a versioned Operation Log + tombstones with durable-commit ACK; this Android runtime plan does not implement that Bridge protocol.

The runtime/model baseline has owner approval in ADR-0001. Before release, confirm the minimum Android device, data classification, local storage/key strategy and acceptance corpus. If the selected runtime fails measured device gates, return the adapter/model choice to the owner with evidence before replacing it. Do not add an engine, vector DB, cloud fallback or cross-platform UI framework merely because it appears in a proposal.



## Owner-selected model profile candidates and routing

The current Android benchmark matrix is:

| Profile | Candidate | Format | Quantization | Context budget |
|---|---|---|---|---|
| Primary | Qwen2.5-1.5B-Instruct | GGUF | Q4_K_M | 1024–2048 |
| Low-end | Qwen2.5-0.5B-Instruct | GGUF | Q4_K_M | 1024–2048 |
| High-end | Qwen2.5-3B-Instruct | GGUF | Q4_K_M | 1024–2048 |

llama.cpp is the selected v0.1 Android runtime under ADR-0001. Output is structured JSON validated against Contracts v1 plus short user-facing text. The selected model artifact is not yet cleared for production distribution or proven on the minimum device. Record exact model revision/hash, tokenizer/chat template, license, native ABI, memory/KV-cache, thermal/battery and quality evidence before release.

Inference placement is tiered by explicit policy: bounded small/device-local tasks may use Android local inference; server-owned tasks, shared context, orchestration and authoritative decisions run through server Mother on an approved server model; heavy tasks may use a server full model or evaluated fine-tuned LoRA. Optional external Premium/special-task APIs require explicit consent and policy. Android-local inference never becomes a fallback authority for server-owned work. Server specialization candidates include Qwen2.5-Coder 32B or DeepSeek-Coder-V2 33B for coding, Qwen2.5/DeepSeek for general analysis, and DeepSeek-R1 or another evaluated reasoning model for complex decisions. These are not Android deployment targets. External APIs are optional adapters, not mandatory dependencies.

The model router selects by task class, data classification, local resource governor, network, server capacity, cost, user consent and measured quality. It must not silently transmit prompts or personal memory. On route failure, preserve task state and use bounded retry/reconciliation; do not silently change the data-egress tier.


## Owner decision — v0.1 runtime/model selection (2026-12-04)

This supersedes the earlier statement that no runtime or model is approved. Android: llama.cpp + Qwen2.5-1.5B-Instruct GGUF Q4_K_M, snapshot 91cad51170dc346986eccefdc2dd33a9da36ead9, file [qwen2.5-1.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) (1.12 GB at the pinned upstream revision; SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`). The earlier 986 MB estimate is incorrect for this exact artifact. Initial context 1,024 tokens; 2,048 only after RAM/thermal evidence. UI must render without waiting for model load; defer inference under low battery, thermal pressure or low memory. No silent cloud fallback. Server: Ollama + Qwen2.5-14B-Instruct Q4_K_M; coding profiles Qwen2.5-Coder-14B/7B Q4_K_M. Qwen2.5-32B is gated by measured quality, throughput, memory and hardware. See MODEL_LICENSE_LEDGER.md and ADR-0001.
