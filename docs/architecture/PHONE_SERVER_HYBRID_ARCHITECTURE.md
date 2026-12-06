# GLAFIRA Phone + Server Architecture

**Status:** architecture specification aligned with the owner-approved Stage 1 topology (2026-12-05) and autonomy/model/recovery clarifications (2026-12-06). This document supersedes its earlier local-first/two-Core and optional-server deployment descriptions wherever they conflict with the canonical topology.

**Normative references:** P0_1_CANONICAL_ADR_AND_TOPOLOGY.md; PRODUCT_TOPOLOGY.md; ADR-0001 through ADR-0009, subject to the precedence and supersession rules in the canonical baseline.

> **STAGE 1 — OWNER-APPROVED.** Exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**. Both are authenticated clients of the server-hosted **GLAFIRA Mother main Core**. The server hosts the Core, the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces. The server is infrastructure, not a third user-facing application. There is no authoritative local Mother Core on Android or Windows, no local Mother sidecar in Server Desktop and no automatic authority failover to a client.

## Owner-approved connectivity and execution clarification — 2026-12-06

The owner-operated personal computer is the initial server host for Mother Core, PostgreSQL and Ollama. Server Desktop is a separate client process, even when running on the same PC. Bridge is a logical API/synchronization boundary within the FastAPI modular monolith; it is not a required separate microservice.

Android tracks internet availability and Mother-server reachability independently. If the internet is available but the owner's computer/server is unreachable—or if both are unavailable—the phone still provides the owner-only local credential vault, local settings, notes/drafts, permitted files, Android OS-authorized phone operations and optional local llama.cpp inference. These capabilities do not transfer server authority. External model APIs are disabled by default; Qwen2.5-14B-Instruct is the primary self-hosted server model, with configurable Qwen coder specializations and concurrent model execution when host resources permit.

## 1. Purpose and terminology

This document describes the relationship between mobile clients, desktop clients and the server execution environment. “Phone/server hybrid” describes client/server workload placement; it does not authorize two independent authoritative cores or a local-first authority model.

Product boundaries:

- **GLAFIRA Android:** Stage 1 mobile user client.
- **GLAFIRA Server Desktop:** Stage 1 Windows client, combining ordinary desktop user capabilities with approved server-administration modules.
- **GLAFIRA Mother:** server-hosted Core and execution environment; not a separate Stage 1 user-facing application.
- **GLAFIRA Desktop (ordinary profile):** later build/profile of the same modular desktop codebase, excluding server-administration modules.
- **GLAFIRA Agent:** subordinate execution worker/runtime, not a Stage 1 user-facing application and never a second Mother.
- **Bridge:** authenticated transport and synchronization boundary; not an independent source of authority.

The broader product family and later profiles are governed by PRODUCT_TOPOLOGY.md and PRODUCT_SCOPE_FREEZE.md. RRS and WS13–WS16 remain frozen until the stated v1.0 reopening gate.

## 2. Stage 1 topology and authority

The server-hosted Mother Core is the authority for server-owned state and operations, including identity, account/device registry, policy, permissions, task orchestration, model/provider routing, shared memory/data, audit records and domain-specific authoritative transitions.

Android and Server Desktop are authenticated clients. They may hold:
- transient UI/navigation state;
- device-bound credentials protected by the platform;
- explicitly permitted, freshness-bounded read-only cache;
- local drafts;
- bounded pending/outbox operations only where the owning API contract permits safe queuing and replay.

These client-side records do not constitute an independent Core or authoritative server state. A server outage never promotes a client to authority.

The Core may initially be a Python/FastAPI modular monolith with PostgreSQL authoritative persistence and Redis for transient cache/coordination, as specified by ADR-0001. The accepted local inference/runtime boundaries remain platform-specific as specified by ADR-0001 and ADR-0002. Logical planes do not require microservices.

## 3. Workload placement

Workload placement is a server policy decision, not an independent authority split.

- The Android client handles input capture, presentation, device integrations, user confirmation and permitted local UI/draft operations.
- Server Mother performs authoritative policy evaluation, task planning/orchestration, approved model inference, agent coordination, shared memory/data access and server-side side effects.
- Server Desktop provides the Windows user experience and approved administrative controls through authenticated server contracts.
- Agent workers execute only scoped, expiring, policy-approved work in isolated workspaces. They do not own identity, policy, task truth or ledger state.

Model identities are owner-approved: Qwen2.5-14B-Instruct is the primary general model; Qwen2.5-Coder-14B and Qwen2.5-Coder-7B are specialized profiles. Model-to-task specialization is owner-configurable. Model Router supports at least two concurrent approved models when the owner's computer has measured capacity; exact revisions, licenses, quantization, resource admission and lifecycle tests remain evidence gates. No model output authorizes a side effect.

ADR-0001 selects the Android v0.1 local-inference capability: Kotlin + llama.cpp with the specified Qwen2.5-1.5B-Instruct GGUF artifact. Compact models around 1B parameters are the target; the 1.5B artifact is a conditional exception requiring minimum-device benchmarks. Local inference may serve explicitly local tasks when Mother is unreachable; it does not create a local Mother Core, grant server permissions or execute server-owned tasks. No silent cloud fallback.

## 4. Request and execution flow

The following is the logical flow; exact endpoint paths, message schemas and transport selection belong to the API/Bridge contracts.

1. A client captures the user's request and identifies the intended operation.
2. The client sends a typed, versioned request through the authenticated service boundary.
3. The server authenticates the account/device and checks tenant isolation, permissions, policy, data classification, quotas and request validity. Quota checks and reservations are atomic across concurrent requests at the account/device scope, so two clients cannot both consume the same remaining budget. Each reservation has a stable ID; unused reservations are released idempotently on rejection, expiry or cancellation.
4. The server determines whether clarification, user confirmation or additional authorization is required.
5. If model inference is appropriate, the server routes task-scoped context to an approved model/agent adapter.
6. Before dispatching any external side effect, the server durably records the task, attempt, effect intent, authorization context and stable idempotency key. Tool execution is isolated and separately policy-checked. Model output alone never authorizes a side effect.
7. The server records the effect outcome and authoritative task/audit state durably. If a crash or lost response leaves the outcome unknown, recovery queries/reconciles the external effect using its stable idempotency/effect identity before retrying or marking the task terminal; it must never blindly repeat an uncertain side effect. Follow the durable effect-journal states and fencing rules in [Task Queue Contract](TASK_QUEUE_CONTRACT.md).
8. The client receives the result/status and renders it with provenance and any required confirmation.
9. If delivery is interrupted, the client reconciles using stable operation identifiers, idempotency and durable acknowledgements.

Do not transmit the entire personal memory or every chat message by default. Apply data minimization and the approved consent/data-classification rules before any remote processing.

## 5. Typed operations and safety

Requests must use stable, allow-listed operation identifiers and versioned schemas. Parameters require deterministic validation of types, ranges, units, target and expiry. Free-form model text is not an executable command.

- Missing or ambiguous parameters trigger clarification, not execution.
- Confidence scores are estimates only; they are not authorization or proof of correctness.
- Unknown operation/schema versions are rejected safely.
- Side-effecting operations require idempotency and server-side authorization.
- High-impact, financial, legal, publishing, credential and irreversible operations require the approval flow specified by the relevant policy/ADR.
- Read-only responses must identify stale/cache status where relevant.
- Logs retain minimal metadata and must not expose secrets, full private prompts or sensitive personal memory by default.

## 6. Offline, outage and reconnect semantics

When the server is unavailable:
- clients may render the app and retain permitted UI state;
- clients may read only explicitly permitted, freshness-bounded cache;
- users may create/edit local drafts;
- operations may be queued only if their owning contract defines bounded durable storage, replay safety, expiry and authorization revalidation.

Server-owned tasks, model orchestration, policy decisions, account/device administration, payments, entitlement changes and other authoritative operations remain pending or unavailable. The client must not claim they completed.

On reconnect:
- authenticate and revalidate the session/device;
- reconcile pending operations using stable IDs and idempotency keys;
- keep each operation in the active outbox until its own per-operation ACK confirms durable receiver commit or a durable terminal rejection; a transport receipt is never sufficient. For terminal rejection, move the operation into a durable local user-visible quarantine before releasing active outbox capacity;
- follow [Client ↔ Server Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md) for per-event ACK, idempotency, quarantine, cursor and tombstone rules;
- query uncertain outcomes before retrying side effects;
- apply server responses under domain-specific version/conflict rules;
- label cached content and stale data accurately.

There is no generic last-write-wins or client-wins policy. Conflict resolution belongs to each authoritative data/API contract. A timeout is not proof of success. A client must not silently switch to local authority.

## 7. Identity, security and privacy

- Device pairing and authentication are enforced by the server; device identifiers do not replace credentials.
- Use platform-protected device credential storage (Android Keystore and Windows-protected credential storage).
- Enforce account/tenant isolation server-side, not through UI filtering.
- Server Desktop administrative controls require a distinct privileged administrator session; an ordinary authenticated user session is insufficient. Critical administrative operations require fresh server-enforced step-up authentication and are audited.
- Use authenticated encrypted transport, scoped permissions, replay protection, bounded quotas, credential rotation and revocation. Quota reservations/consumption must be atomic under concurrent requests and safely releasable when unused.
- Server agents use least privilege, isolated workspaces and constrained network/file access.
- Secrets, API keys, private memory and authentication tokens are excluded from model context and ordinary logs.
- Remote processing is task-scoped, minimized and visible to the user under the approved consent policy.
- Financial and other high-impact actions require deterministic validation and exact-action approval.
- Analytics and anti-fraud signals are evidence for policy/review, not silent irreversible decisions.
- MCP or any transport protocol is interoperability only, never an authorization boundary.

## 8. Technology boundaries

The accepted technology baseline is defined by ADR-0001 and ADR-0002, not by the historical candidate matrix below:

- Server Core: Python 3.12 / FastAPI modular monolith.
- Server authoritative persistence: PostgreSQL.
- Redis: transient cache/coordination only, not authoritative persistence.
- Server inference: Ollama, with exact model identities and routing controlled by the approved model selection.
- Android client: Kotlin; local inference boundary uses llama.cpp where specified by ADR-0002.
- Server Desktop: Tauri 2 + Rust with React, TypeScript and Vite, as specified by ADR-0006/ADR-0009 where compatible.

Do not add a vector database, message broker, workflow engine, cloud provider, paid hosting dependency or additional runtime without a separate evidence-based decision and ADR update. Do not package Python in Android.

## 9. Product profiles and module separation

Stage 1 Server Desktop contains ordinary desktop capabilities plus approved server-administration modules. The later ordinary Desktop profile is built from the same modular codebase while excluding server-administration modules. These profiles must have separate capability/build boundaries and least-privilege authorization.

The Mother server runtime is not a Windows GUI. Server Desktop is a client of Mother, not its host. The ordinary Desktop profile is not a Stage 1 application. Agent is subordinate execution infrastructure, not a peer user-facing product.

## 10. Delivery and verification gates

1. Freeze the canonical topology and ADR precedence in P0.1.
2. Align Android, Server Desktop, Bridge, sync, privacy and operational documents to that topology.
3. Define versioned API/Bridge contracts, authentication, authorization, error semantics and idempotency.
4. Define authoritative data ownership and domain-specific conflict/reconciliation rules.
5. Define deployment, model selection/routing, worker isolation, encryption/key lifecycle and backup/restore in their owning specifications.
6. Implement and test one vertical slice at a time; documentation alone is not completion evidence.

Minimum acceptance evidence:
- Android and Server Desktop authenticate to the same server-hosted Mother authority.
- No client-local authoritative Mother Core or silent authority failover exists.
- Server outage leaves authoritative operations pending/unavailable, not falsely completed.
- Reconnect is idempotent and preserves pending state until durable acknowledgement.
- Tenant/device authorization is enforced server-side.
- Model output cannot bypass policy or authorize side effects.
- Server tasks and worker operations have durable status, audit evidence and revocation behavior.
- Backup/restore preserves authoritative data integrity and has tested recovery behavior.
- CI verifies the documented client/server boundaries.

## 11. Superseded legacy material

The following statements in earlier revisions of this file are superseded for Stage 1 and must not be used as implementation requirements:

- Android and Mother Desktop each having an independent local authoritative Core/SQLite database.
- Mother Desktop hosting the main Mother Core as a local sidecar.
- The phone being the autonomous local-first source of authority when the server is offline.
- A separately deployed server being merely an optional future tier for Stage 1.
- The legacy four-product topology that treated Mother Console as a separate Stage 1 application.
- The historical product matrix and candidate technology selections where they conflict with ADR-0001/0002, PRODUCT_TOPOLOGY.md or the canonical P0.1 baseline.
- Historical sample token-purchase and balance flows as authorization to implement financial functionality.

Retain no legacy requirement solely because it appeared in an earlier draft. If a requirement is still needed, map it to the current server/client boundary and its owning ADR.

## 12. Open implementation details

This document intentionally does not decide:
- exact server OS, hardware capacity, GPU/CPU allocation or process supervisor; the initial host is the owner's own computer and no rented server is required;
- immutable model revisions/digests, license evidence, measured concurrency limits and resource-admission thresholds; model identities and specializations are approved;
- API/Bridge endpoint paths, wire schemas and event protocol;
- task scheduler and worker deployment details;
- data-classification matrix, cache TTLs and Server Desktop outbox capacity. Android's configurable 1 MiB initial limit and queue-full behavior are settled in [Client ↔ Server Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md);
- encryption/key custody/rotation details;
- backup destination, retention and restore-drill implementation; initial recovery targets RPO ≤24 hours and RTO ≤8 hours are owner-approved and require measured evidence;
- CI architecture checks and Server Desktop privilege matrix.

These details must be resolved in their owning specifications before implementation depends on them.
