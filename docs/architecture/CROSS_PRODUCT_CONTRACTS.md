# Cross-Product Contracts

**Status:** proposed normative contract baseline; schemas are illustrative v1 definitions, not a runtime implementation or a technology selection.
**Owners:** WS00 governs compatibility; WS06 owns identity/authorization semantics; WS04 owns task lifecycle; WS07 owns transport; WS08 owns backup semantics.

## Contract rules

- Every network contract is versioned and schema-validated. Unknown major versions are rejected; additive optional fields may be accepted only under the compatibility policy.
- Stable identifiers are opaque UUID/ULID values; clients must not infer identity or ordering from their textual form.
- All timestamps are UTC RFC 3339; durations and resource quantities carry explicit units.
- Every side-effecting request carries an idempotency key and exact target/resource scope.
- Transport delivery is at-least-once; handlers must be idempotent. Do not promise exactly-once network delivery.
- Model output is untrusted input. It can propose a typed request but cannot issue authorization.
- Authorization is checked at execution time by the authoritative service and, for Agent work, again by Agent local policy.
- Secrets, raw credentials, private memory and unrestricted prompt transcripts are never included in general task envelopes or logs.
- Error states distinguish rejected, expired, cancelled, retryable failure, permanent failure and unknown outcome.
- Clients display freshness for cached authoritative data.

## Canonical contract families

| Contract | Owner | Consumers | Purpose |
|---|---|---|---|
| Identity/session | WS06 | all products | user, service and device identity; session lifecycle |
| Device enrollment | WS06 / Mother | Mobile, Desktop, Agent, Console | pairing, node registration, credential rotation and revocation |
| Authorization decision | WS06 | Mother, Agent | action/resource/scope decision at execution time |
| Task envelope and lifecycle | WS04 | Mobile, Desktop, Mother, Agent, Console | task creation, state transitions, assignment, cancellation, result |
| Tool invocation | WS05 with WS06 enforcement | Mother, Desktop, Agent | typed allow-listed tool call and exact-argument authorization |
| Model request/response | WS02 | Mobile, Desktop, Mother, Agent | provider-neutral inference; no authority grants |
| Sync change feed | WS07 | Mobile, Desktop, Mother | cursor-based replication and conflict metadata |
| Backup manifest/restore | WS08 | Mobile, Desktop, Mother, Console | encrypted backup inventory, integrity and restore |
| Audit event | WS11 / WS06 | all products | privacy-minimized security and operational evidence |
| Ledger event | WS15 | Mother domains, client read models | signed idempotent financial event; ledger remains sole balance authority |

## Task envelope v1 (illustrative JSON)

```json
{
  "schema_version": "1.0",
  "task_id": "opaque-id",
  "attempt_id": "opaque-id",
  "idempotency_key": "opaque-key",
  "created_at": "2026-12-03T00:00:00Z",
  "expires_at": "2026-12-03T00:05:00Z",
  "issuer": {"type": "mother", "id": "opaque-id"},
  "assignee": {"type": "agent", "id": "opaque-id"},
  "task_type": "capability_report",
  "scope": {"resources": ["node:self"], "operations": ["read_capabilities"]},
  "input_ref": "opaque-reference",
  "resource_budget": {
    "cpu_millis": 30000,
    "memory_bytes": 67108864,
    "disk_bytes": 1048576,
    "network_bytes": 0
  },
  "consent_required": true,
  "policy_version": "policy-v1",
  "signature": "detached-signature-reference"
}
```

This is a contract example, not an instruction to execute commands. Real schemas must define signature algorithm/key IDs, canonical serialization, input/output allow-lists and per-task constraints.

## Task lifecycle

Allowed transitions:

- `created -> queued -> assigned -> accepted -> running -> succeeded`
- `created|queued|assigned -> cancelled|expired`
- `assigned|accepted|running -> failed|cancel_requested`
- `cancel_requested -> cancelled|succeeded|failed` only after reconciling the actual execution outcome.

A timeout after a side effect is an **unknown outcome**, not proof of failure. Query by task/attempt/idempotency key before retrying. Retry creates a new attempt under the same task policy; it does not erase prior attempt evidence.

## Responsibility split: WS01 / WS04 / WS14

- WS01 AI Core: interprets goals and proposes a plan/task graph. It may rank options and request approval. It does not own durable task status, retries, leases, completion or worker reputation.
- WS04 Workflow & Tasks: authoritative lifecycle for durable tasks, attempts, dependencies, retries, cancellation, timeout reconciliation and recovery. It persists state and emits events.
- WS14 Internal Kadrovik: selects eligible opt-in nodes and creates assignments for WS04-owned tasks. It manages worker enrollment/capabilities, resource eligibility and verification/reputation. It does not create a second global task state machine or retry policy. Worker attempts are represented in WS04 as assignment/attempt records.

## Responsibility split: WS03 / WS07 / WS08

- WS03 Memory & Knowledge: owns memory meaning, data classification, provenance, retention/deletion, retrieval/indexing and knowledge semantics. It may request replication/export but does not own transport or conflict-resolution protocol.
- WS07 Device Bridge & Network: owns pairing transport, authenticated delivery, sync cursors, change propagation, conflict metadata and reconnect reconciliation. It does not define backup retention or recovery point objectives.
- WS08 Data & Backup: owns authoritative persistence/migrations, backup manifests, encryption-at-rest/export, retention, integrity, restore and restore verification. It does not perform continuous synchronization or decide memory semantics.

## Stage 1 module ownership matrix

| Module / boundary | Canonical owner | Owns authoritative data and decisions | Explicitly does not own |
|---|---|---|---|
| Identity & Device | WS06 / Mother Core | Owner, device enrollment/revocation, sessions, permissions, credential metadata and authorization decisions | Client-local vault contents, transport cursors, model output |
| Task & Event Engine | WS04 / Mother Core | Durable task state machine, attempts, dependencies, retries, deadlines, idempotent operation outcomes and task events | Device pairing transport, model-provider internals |
| Memory & Knowledge | WS03 / Mother Core | Source memory records, provenance, classification, retention/deletion semantics and retrieval policy | Sync transport, backup retention, vector index as source of truth |
| Model Router | WS01 / Mother Core | Approved model registry, task-to-model routing, specialization mapping, context/budget policy and provider-neutral execution contract | Identity/permission grants, raw secret storage, durable task lifecycle |
| Server Bridge / Sync | WS07 / Mother Core boundary | Device transport, authenticated delivery, operation cursors, durable ACK exchange, tombstones and reconnect reconciliation | Domain authority, task state, memory semantics, backup policy |
| Data & Backup | WS08 / Mother Core | PostgreSQL persistence/migrations, backup manifests, encryption/export, retention, integrity and restore verification | Continuous synchronization protocol, memory meaning |
| Android local credential vault | Android device-local security boundary | Owner-only passwords, API keys and key references protected by Android Keystore; local access and explicit encrypted export | Automatic server sync, shared/team access, model-context disclosure |
| Server Desktop | Desktop client boundary | Owner-facing presentation and scoped administrative requests | Hosting/supervising Mother Core, direct database writes or self-granted privileges |

The table is a Stage 1 ownership contract. Each module accesses another module's data only through its published interface; cross-module table writes are prohibited. Server-owned domains remain in PostgreSQL. Android local vault data remains device-local by default. The Model Router receives only policy-approved context and secret handles, never raw credentials.

## Product-specific boundaries

- For Stage 1, Mother Console administration is integrated into GLAFIRA Server Desktop; it is not a separately shipped application and has no separate app ID, signing identity, credential store or update channel. The privileged administration API remains a distinct server-side authorization boundary with narrowly scoped permissions and fresh step-up authentication for critical operations. If a standalone Mother Console is explicitly approved in a later scope, it must use separate app IDs, signing identities, credential stores, scopes and update channels.
- Mother Console calls a privileged admin API; no Desktop endpoint may be implicitly elevated.
- Agent credentials are node-specific and revocable. Agent cannot create users, issue credentials, change policy, write ledger balances or schedule itself.
- Mobile/Desktop local queues are pending requests; Mother is authoritative only after accepted server-side creation.
- WS15 ledger writes accept only authenticated domain events; client/Agent balance writes are prohibited.

## Contract compatibility and tests

For every contract family, maintain:
1. schema and schema version;
2. producer/consumer matrix;
3. compatibility fixtures for previous supported versions;
4. invalid/oversized/unknown-field test vectors;
5. idempotency and duplicate-delivery tests;
6. auth-scope and privilege-escalation tests;
7. timeout/reconnect/replay tests;
8. generated client parity tests where code generation is selected.

Breaking changes require a new major version, migration plan, compatibility window and owner approval. No framework, serialization format or API transport is selected by this document.


## Sync conflict policy boundary

WS07 owns replication protocol and reconciliation transport; WS03 owns memory semantics; WS08 owns persistence and backup. Conflict behavior is entity-specific. Immutable events are deduplicated and preserved; user-authored content may require explicit resolution; last-write-wins is permitted only for explicitly designated scalar preferences; identity, permissions, task lifecycle and ledger state require authoritative domain rules and must not use generic LWW. CRDT is an option only where domain invariants prove it safe. See [Local-First Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md).


## Generated SDK and compatibility pipeline

Contracts are intended to be executable interface assets. Once transport and generator choices are approved by ADR, CI should validate canonical schemas, generate supported Kotlin/Swift/C# clients reproducibly, compile generated clients, detect schema-to-code drift and run backward/forward compatibility fixtures. Do not add empty generated directories or manually maintained duplicate DTOs before a consumer and generator are selected. Breaking changes require a major contract version and migration window.

## Authority and domain separation

Mother-owned services are authoritative for shared user/account identity, device enrollment/revocation, sessions, global tasks, trust policy, token ledger (if approved) and VPN entitlements. Bridge is transport and sync delivery, not an authority. Clients may own personal local memory/preferences and bounded offline operations, but cannot mutate server balances, trust scores, global task state or VPN entitlements.

Keep user, device, session, wallet/ledger, VPN entitlement/profile and agent role/capability as separate contract resources. Ledger balance is a projection of immutable postings; VPN entitlement is a separate scoped object and is never inferred from wallet balance. See ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md.



## Contracts v1 executable baseline

The canonical initial contract assets now live in [contracts/v1](../../contracts/v1/README.md): provisional OpenAPI surface, JSON Schemas for intent envelopes, trace events, ledger operations, agent capability manifests and model route decisions, plus compatibility fixtures. The OpenAPI server URL is a placeholder, not a deployment endpoint; authentication and transport deployment require ADR approval.

### Intent and model routing

Intent classification returns typed JSON and optional short text. The `buy_tokens` intent is a proposal only. `confidence` is never authorization. Core validates schema, amount/unit, account, policy, quote, idempotency and exact user approval before a side effect. Routing tiers are Android local for small tasks, server quantized for medium tasks, server full or evaluated LoRA for heavy tasks, and optional external API for Premium/special tasks. External egress requires explicit policy and user-visible consent; local-only mode cannot fall back silently.

### Trace event fields

The v1 trace event carries `trace_id`, opaque/pseudonymous `user_id` and `device_id`, `agent_role`, `tool_called`, `input_hash`, `output_hash`, `policy_decision`, `tokens_spent`, `latency` (milliseconds), `model_version`, `reviewer_decision` and `timestamp`. Hashes replace raw content in general logs. `tokens_spent` is model/inference token usage; commercial ledger operations are separate immutable postings referenced independently. Policy and reviewer decisions are separate fields.

### Ledger and agent contracts

Ledger operation types are purchase, task_reward, vpn_spend, ai_spend, osint_spend, referral_bonus, penalty, expiration and burn. Idempotency and concurrency invariants apply to every posting. Agent capability manifests are expiring and revocable. VPN, OSINT, Procurement and Code agents have separate least-privilege scopes and explicit denied operations; Core and the execution boundary enforce them on every call.

Generated Kotlin/Swift/C# SDKs remain deterministic outputs only after a generator ADR. Do not hand-edit generated DTOs or commit empty generated directories.


## Stage 1 client/server topology and authority (2026-12-05)

This cross-product contract applies to the owner-approved Stage 1 topology in the P0.1 canonical baseline and ADR-0005/0007:

- The two user-facing applications are **GLAFIRA Android** and **GLAFIRA Server Desktop**.
- The **Mother main Core** and its three owner-selected autonomous models, persistent memory/data storage, bot containers and isolated workspaces run on the server.
- Server Desktop is an authenticated desktop client with approved server-administration interfaces; it does not host or supervise a local Mother Core.
- Android and Server Desktop are authenticated clients. Neither is an independent authority for shared/server-owned state.
- The server is runtime infrastructure, not a third user-facing application. Bridge is authenticated transport/synchronization, not an authority.
- Client-local UI state, permitted read-only cache, drafts and contract-bounded pending operations do not become authoritative server state until accepted and durably committed by the server.

The former Android + Mother Desktop two-local-Core test profile in ADR-0005 is historical and superseded for Stage 1. References in this document to server-side Mother-owned services, global tasks and server authority describe the current topology, not an optional future tier.

The authority rule is domain-specific: identity credentials, permission grants, financial ledger postings, VPN entitlements, device trust and task lifecycle transitions require their own authenticated, authorized server-side state transitions. No generic merge or client-side reconciliation can override those domains.
