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

## Product-specific boundaries

- Desktop and Mother Console use separate app IDs, signing identities, credential stores, scopes and update channels.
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
