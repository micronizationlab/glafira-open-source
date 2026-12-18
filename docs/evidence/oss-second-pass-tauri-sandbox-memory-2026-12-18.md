# GLAFIRA OSS second-pass research — Tauri plugins, sandbox, memory and agent integrations

**Date:** 2026-12-18  
**Status:** Research only; no component selected, no dependency or runtime integration approved.  
**Related:** PR #1208 first-wave screening. This document deepens four cross-cutting areas that must not be omitted merely because they fall outside an earlier workstream boundary.

## 1. Tauri 2 plugin ecosystem and capability boundary

### Findings

- Tauri 2 has an official plugin catalog and a capability system. Plugin commands are not automatically available to the frontend: permissions must be granted in capability configuration. The capability model is per window/webview, and overlapping capabilities merge their permissions.
- The official Store plugin illustrates why a plugin must be reviewed at command granularity: its documented `store:default` bundle enables read/write, delete, clear, reset, and enumeration operations. It is not automatically an appropriate place for Owner authority, secrets, session tokens, or protected state.
- The Tauri plugin registry is an intake source, not an approval list. For each candidate, record exact crate/npm versions, upstream commit, license and NOTICE files, supported platforms, permissions/default scopes, filesystem/network reach, native commands, transitive dependencies, and maintenance/security history.
- Do not treat a Rust plugin as trusted merely because it is compiled into the application. The frontend capability and command authorization boundary remains decisive.

### GLAFIRA disposition

- Continue cataloguing all official Tauri 2 plugins and high-value community plugins, including plugins that are built into the application rather than installed at runtime.
- Prioritize source-only review for notification, deep-link, updater, filesystem, dialog, clipboard, shell, process, SQL, store, HTTP, OS, window-state, and stronghold/secret-storage families.
- Do not grant broad `default` permission sets without enumerating their individual `allow-*` commands and scopes.
- Keep Owner authority and shared identity operations on Mother Core; local plugins may provide narrow OS capabilities only after explicit capability and command review.
- No package versions or runtime dependencies are approved by this research.

Sources:
- Tauri plugin store and default permission example: https://v2.tauri.app/plugin/store/
- Tauri capabilities, window/webview scope and merged-capability warning: https://v2.tauri.app/security/capabilities/
- Tauri plugin permission guidance: https://tauri.app/learn/security/using-plugin-permissions/

## 2. Wasm plugin sandbox and untrusted execution

### Candidates

| Candidate | License / role | Preliminary fit | Constraints |
|---|---|---|---|
| Extism | BSD-3-Clause; Wasm plugin framework with host functions, controlled HTTP and runtime limiters | Strong comparison candidate for a portable plugin ABI and host-controlled capability bridge | Must compare with the existing Rust/Wasm host before selecting; host imports remain the real authority boundary |
| Wasmtime | Apache-2.0 WITH LLVM-exception; general-purpose Wasm runtime | Strong baseline/reference for sandbox runtime, fuel, memory and WASI configuration | Requires pinned patched versions, explicit resource limits and a carefully restricted WASI surface |
| OpenSandbox | Apache-2.0; container/Kubernetes-oriented sandbox platform | Future server-side execution isolation candidate | Operational platform and infrastructure footprint; not a reason to authorize arbitrary worker code execution |
| smolagents | Apache-2.0; Python agent framework including CodeAgent | Useful orchestration/reference candidate, not a sandbox | Its own documentation warns LocalPythonExecutor is not a security boundary; code execution requires an actual isolated sandbox |

### Security implications

- Wasm isolation does not itself enforce CPU quotas, compilation budgets, memory ceilings or safe concurrency. The host must impose limits and must not expose broad host APIs.
- Wasmtime's security guidance describes capability imports as the host/guest boundary. A recent 2026 advisory documents guest-controlled resource exhaustion in affected WASI implementations; version pinning and advisory monitoring are mandatory.
- OWASP's WebAssembly testing guidance specifically calls out resource exhaustion/concurrency and host-boundary/WASI misconfiguration.

### GLAFIRA disposition

- Keep the current Rust/Wasm plugin host as the baseline; run an Extism-vs-current-host comparison before considering migration.
- Require per-plugin memory ceilings, fuel/instruction budgets, wall-clock deadline, bounded concurrency, bounded input/output, deterministic cancellation, host-call allowlists, no implicit WASI filesystem/network, and explicit egress policy.
- Treat container sandboxes as a separate high-risk execution tier. No Docker/Kubernetes worker or arbitrary code execution authority is approved here.
- Do not merge a framework merely to gain an agent's code-execution feature.

Sources:
- Extism overview: https://github.com/extism/extism
- Wasmtime security model: https://github.com/bytecodealliance/wasmtime/blob/main/docs/security.md
- OWASP Wasm resource exhaustion: https://wstg.owasp.org/latest/17-WebAssembly_Testing/06-WebAssembly_Resource_Exhaustion_and_Concurrency/
- OWASP Wasm host boundary/WASI: https://wstg.owasp.org/latest/17-WebAssembly_Testing/05-WebAssembly_Host_Boundary_and_WASI_Misconfigurations/
- Wasmtime resource-exhaustion advisory: https://github.com/bytecodealliance/wasmtime/security/advisories/GHSA-852m-cvvp-9p4w
- smolagents execution/sandbox warning: https://github.com/huggingface/smolagents

## 3. Agent memory and knowledge graph

| Candidate | License / deployment | Potential role | Main caveats |
|---|---|---|---|
| Cognee | Apache-2.0; self-hosted graph + vector memory; multiple backends and local model endpoints | Research candidate for document/entity memory and provenance-aware graph retrieval | Backend footprint and model/embedding supply chain; some extraction paths are separately packaged or enterprise-grade; verify telemetry and retention in exact release |
| Graphiti | Apache-2.0 project metadata; temporal knowledge graph, commonly with Neo4j | Candidate for time-aware entity/fact history | Database dependency, provider defaults, temporal conflict handling, deletion/retention and provenance must be verified |
| Mem0 OSS | Apache-2.0 library; self-hostable with pluggable stores | Candidate for compact user/agent memory primitives | OSS feature set differs from hosted platform; verify exactly which functions are local and license-compatible |
| Letta | Open-source self-hosted agent server | Candidate for persistent agent state and tool orchestration | Server architecture and database/runtime overhead; distinguish self-hosted core from hosted cloud features |
| LangMem | Library/toolkit | Memory extraction/update primitives | Not a complete service; operator must assemble ingestion, storage, recall and retention |

### GLAFIRA disposition

- No memory framework becomes the Mother Core source of truth.
- Any memory layer must sit behind existing Owner/Device/Session/Permission authorization, carry provenance and source references, enforce deletion/retention, and separate factual memory from model-generated inference.
- Require local-only mode with explicit endpoint configuration; fail closed rather than silently falling back to hosted APIs.
- Compare candidate memory stores against current GLAFIRA memory/RAG design before adding a graph or vector database.
- Cognee is the strongest next POC candidate only if a minimal embedded/local profile can be demonstrated without a mandatory database service or remote provider. Graphiti is a second candidate for temporal knowledge, not a default adoption.
- No sensitive Owner memory should be copied into third-party managed services by default.

Sources:
- Cognee self-hosted architecture: https://www.cognee.ai/self-hosted-ai-memory-layer
- Cognee local extraction caveats: https://www.cognee.ai/ai-memory-tools-for-small-models
- Graphiti upstream: https://github.com/getzep/graphiti
- Mem0 OSS: https://github.com/mem0ai/mem0
- Letta: https://github.com/letta-ai/letta
- LangMem: https://github.com/langchain-ai/langmem

## 4. Agent orchestration and typed tool integration

- PydanticAI (MIT) is a typed Python agent framework with validated tool arguments, structured outputs, provider adapters and human approval hooks. It is a library, not an execution sandbox or durable authority system.
- smolagents (Apache-2.0) is deliberately small and model/tool agnostic; CodeAgent can generate executable code. Its own documentation says LocalPythonExecutor is not a security boundary.
- These frameworks can be compared as optional orchestration adapters, but neither should replace GLAFIRA's Model Router, permission checks, operation/idempotency layer, or plugin host.

### GLAFIRA disposition

- Prefer typed tool schemas and explicit human approval over generated code execution.
- Keep provider selection centralized in Model Router; prohibit implicit provider fallback and require local-only policy to be testable.
- Tool invocation must pass through the existing Owner → Device → Session → Permission → Operation path; an agent framework must not receive ambient credentials.
- A POC must test invalid arguments, prompt injection in tool output, replay, timeout/cancellation, tool denial, provider outage, no-network mode and trace redaction.

Sources:
- PydanticAI: https://github.com/pydantic/pydantic-ai
- PydanticAI overview and human approval: https://pydantic.dev/articles/best-python-ai-agent-frameworks
- smolagents: https://github.com/huggingface/smolagents

## 5. Priority order for next source-level proofs

1. **Tauri plugin inventory:** enumerate official and high-value community plugins, exact versions, licenses, default permissions and transitive native dependencies. Keep each plugin family independently reviewable.
2. **Extism vs existing Wasm host:** compare ABI, host-call allowlists, fuel/memory/time limits, WASI exposure, plugin lifecycle and Rust/Tauri compatibility.
3. **Cognee minimal local POC:** no hosted provider, no hidden telemetry, embedded graph/vector option, provenance, deletion and retention tests. No integration before proof.
4. **PydanticAI typed-tool POC:** use the existing Model Router boundary and a fake local provider; prove tool permission checks and no implicit network fallback.
5. **smolagents comparison only:** do not enable CodeAgent execution unless a separately approved, hardened sandbox exists.
6. **OpenSandbox architecture review:** future only; no worker or container execution authority.

## 6. Explicit exclusions and non-claims

- This report assigns no GLF-CAN ID, GAP_CODE, dependency approval, runtime adoption or production architecture decision.
- No PostgreSQL, authority/fencing, Android TLS, Android Ed25519 anomaly, P0/P1/P2, CANDIDATE, branch protection, required-ci, RRS, Voice, Android/Windows build, or PR #899 boundary is changed.
- No component is declared secure merely because it uses Wasm, containers, typed schemas or a self-hosted deployment.
- All candidates require exact-release source, direct/transitive dependency, license/NOTICE, security-advisory and platform review before adoption.
