# ADR-0001 — GLAFIRA v0.1 MVP stack and model baseline

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** @micronizationlab
- **Scope:** v0.1 stack baseline within the owner-approved Stage 1 server-hosted topology. The server Python/FastAPI Core, PostgreSQL authority, Redis transient coordination and Ollama inference run in server infrastructure. Android is a Kotlin client with an optional bounded llama.cpp local-inference adapter. Client-side SQLite, if used, is limited to permitted cache/drafts/outbox and is not a local Mother Core. Server deployment details are further specified by ADR-0007 and the P0.1 canonical baseline.

## Owner-approved Stage 1 model capacity and routing clarification — 2026-12-06

- **Primary model:** Qwen2.5-14B-Instruct Q4_K_M remains the default general-purpose model for server-hosted Mother.
- **Specialized profiles:** Qwen2.5-Coder-14B and Qwen2.5-Coder-7B remain approved coding profiles. Model-to-task specialization is configurable by the owner and may be reassigned without changing Core.
- **Concurrent execution:** the server Model Router must support multiple approved model runtimes and at least two concurrent model workloads when the owner's computer has sufficient measured RAM/VRAM and CPU/GPU capacity. The architecture does not impose a fixed maximum model count; admission and concurrency are resource-governed.
- **Runtime boundary:** Ollama is the accepted self-hosted server inference runtime; llama.cpp remains the optional Android-local inference adapter. Core depends only on the mandatory provider-neutral Model Router contract, never directly on Ollama or a model.
- **Model policy:** owner-approved open-source/open-weight models run on owner-controlled hardware by default. External model APIs are disabled by default and may be enabled only by an explicit owner decision with visible data-sharing and budget controls. No silent external fallback.
- **Deterministic Core:** the base Core must start and execute deterministic workflows without an LLM. Model availability improves capabilities but is not a prerequisite for Core startup, identity, task-state transitions, authorization, audit or recovery.
- **Android-local inference:** keep the device model optional and resource-governed. Compact models around 1B parameters are the target; the already selected Qwen2.5-1.5B artifact is a conditional exception that remains enabled only if it passes the minimum-device memory, thermal, battery and stability gates.

## Accepted stack

### Server
- Python 3.12 + FastAPI, one modular monolith for GLAFIRA Core.
- PostgreSQL is authoritative for users, devices, tasks, attempts, settings and audit records.
- Redis is ephemeral cache, rate limiting, short-lived locks and transient coordination only. Durable task state never lives only in Redis.
- Ollama is the initial local/self-hosted inference server.
- General model: Qwen2.5-14B-Instruct, Ollama tag qwen2.5:14b-instruct-q4_K_M, observed digest prefix 7cdf5a0187d5, Q4_K_M, about 9 GB.
- Coding profiles: qwen2.5-coder:14b Q4_K_M (digest prefix 9ec8897f747e) and qwen2.5-coder:7b-instruct Q4_K_M (digest prefix dae161e27b0e).
- Release deployment must store full Ollama manifest digest and upstream model snapshot SHA; mutable tags alone are not a release pin.

### Android
- Native Kotlin application.
- llama.cpp is the Android inference runtime.
- Model: Qwen/Qwen2.5-1.5B-Instruct-GGUF, snapshot 91cad51170dc346986eccefdc2dd33a9da36ead9.
- File: qwen2.5-1.5b-instruct-q4_k_m.gguf; GGUF Q4_K_M; approximately 1.12 GB.
- Initial context budget: 1,024 tokens. Increase to 2,048 only after RAM/thermal testing.
- UI must launch and render without waiting for model load. Defer local inference under low memory, thermal pressure or low battery. No silent cloud fallback.

### Upgrade path
- Server general model: Qwen2.5-32B-Instruct Q4_K_M, candidate Ollama tag qwen2.5:32b-instruct-q4_K_M, digest prefix 9f13ba1299af, approximately 20 GB.
- 32B is a gated upgrade only after measured quality gain and proof of sufficient RAM/VRAM, latency, concurrency, thermal envelope and operating cost.
- 14B remains the default if the 32B gate does not pass.

## Scope reduction for v0.1

| Area | Decision |
|---|---|
| Core framework | FastAPI modular monolith; no LangGraph/Semantic Kernel orchestration |
| Persistence | PostgreSQL; no separate document or vector database |
| Cache/queue | Redis transient only; no NATS/RabbitMQ/Kafka/Temporal |
| Model serving | Ollama; no vLLM/SGLang/Kubernetes serving stack |
| Android inference | llama.cpp + one Qwen 1.5B GGUF; no ONNX Runtime/MLX or second model |
| Retrieval | PostgreSQL structured records/full text first; no Chroma/Qdrant/Milvus/graph DB |
| Clients | Android + Server Desktop in Stage 1; iOS and ordinary Desktop profile later |
| Voice/multimodal | Parked |
| WS13–WS15 | Outside scope v0.x; research retained |
| WS16 B2B | Outside scope v0.x; depends on WS13–WS15 |
| GitHub bots | One read-only PR policy-audit scenario only |

## GitHub bot scenario

The trusted policy audit is implemented by `.github/workflows/trusted-pr-policy-audit.yml`, using `.github/ai-policy.json` as its policy source. The candidate `PR Gate` runs unprivileged static validators and Python regression tests with read-only contents permission and no repository secrets. It checks out `github.sha`, pinning the tested tree to the exact commit associated with the triggering event: for `pull_request`, this is GitHub's synthetic merge commit; for `workflow_dispatch`, it is the selected triggering commit and is not represented as validation of a PR merge. The test runner discovers every required suite before execution, fails closed if a required directory or suite is missing/empty, and runs all discovered suites even if an earlier suite fails. The design-token compatibility suite is explicitly required and tested through the runner's main entry point. PR Gate does not authorize candidate policy changes; the trusted policy workflow executes authorization logic from the trusted base revision only. The trusted workflow checks out the default branch, fetches the PR head as Git data only, verifies the synthetic merge commit's exact base/head parents, and audits the diff represented by that merge tree.

- High-risk changes require an eligible human approval on the exact current head SHA.
- Only owner-authored PRs may use an immutable `/owner-approve <exact-head-sha>` or `/size-exception <exact-head-sha>` comment. Deleting the grant comment removes that authorization. There are no comment-based revoke commands: GitHub does not expose deleted-comment history, so a deleted revoke could resurrect an earlier grant. To invalidate an existing grant, delete its grant comment or push a new commit; every new head requires a fresh exact-head attestation.
- PR-number-only exceptions are forbidden.
- The audit fails closed on forbidden paths, missing/malformed policy, unmeasurable diffs, and exceeded size budgets. It verifies that the synthetic merge commit has exactly the resolved `main` and PR-head parents, then classifies the diff from the base parent to the merge tree.
- The trusted audit publishes `trusted-pr-policy-audit` to the verified synthetic PR merge SHA, not the shared PR-head SHA. The final API revalidation and status write are not atomic; branch protection and required human review remain independently authoritative. It does not edit code, create branches/PRs, deploy, or merge.

## Consequences and gates

- Keep the stack small; do not split services without measured scaling, isolation or release need.
- Redis loss must not lose durable tasks or user data.
- Model output never grants permissions or directly executes tools/shell commands.
- The Android model's approximately 1.12 GB file is significant on a 4 GB device. Keep default context at 1,024; model loading must not block UI startup.
- No production deployment until hardware, privacy, auth, backup/restore and recovery tests pass.
- Apache-2.0 model metadata was checked for selected Qwen artifacts. This is a technical ledger, not legal advice; preserve LICENSE/NOTICE and review distribution obligations before shipping weights.

## Revisit when

Hardware profile changes; a model revision/license changes; Android benchmarks fail; PostgreSQL/Redis limits are measured; or a v0.1 acceptance test demonstrates a deferred dependency is necessary.
