# GLAFIRA Phone + Windows Core Lite Architecture

**Status:** current Stage 1 architecture specification, aligned with owner-accepted ADR-0010–ADR-0016 (2026-12-06). Earlier server-hosted Mother/PostgreSQL Stage 1 wording in this document is superseded.

**Normative references:** [ADR index](adr/README.md), [ADR-0010](adr/0010-stage1-authority-model.md), [ADR-0011](adr/0011-core-lite-profile.md), [ADR-0012](adr/0012-offline-sync-protocol.md), [ADR-0013](adr/0013-device-pairing-and-session-model.md), [ADR-0014](adr/0014-model-router-boundary.md), [ADR-0015](adr/0015-temporary-component-policy.md), [ADR-0016](adr/0016-stage1-owner-authentication-cryptography.md).

> **STAGE 1 — OWNER-APPROVED.** Windows Server Desktop hosts the only shared business Core: Tauri 2 + React/TypeScript is the UI shell; a separate Python 3.12/FastAPI Core Lite process owns domain logic and SQLite; Android is an authenticated client. No separate server or cloud service is required. Core Lite is temporary; Stage 2 migrates shared authority/storage to full Mother Core/PostgreSQL.

## 1. Product and runtime boundaries

- **GLAFIRA Android:** native Kotlin client. It owns its protected local credential vault, local settings, private notes/drafts and permitted device-local state. It does not own shared task, project, memory or permission authority.
- **GLAFIRA Server Desktop:** Windows Tauri 2 + React/TypeScript application. It provides presentation, navigation, narrow OS integration and supervises the Core Lite process. The UI shell does not contain authoritative business rules.
- **Windows Core Lite:** separate Python 3.12/FastAPI process with SQLite. It owns Stage 1 shared business logic, policy enforcement, shared data, task/operation state and durable receipts. Only Core Lite accesses its SQLite database.
- **Bridge:** authenticated Android-to-Core Lite API/transport boundary. It is not a separate microservice or authority.
- **GLAFIRA Mother:** full Mother Core is a Stage 2 successor, not a Stage 1 runtime dependency.
- **GLAFIRA Agent:** subordinate scoped execution runtime; no independent identity, policy or task authority.

The initial Stage 1 pair is Android + Windows Server Desktop on the owner's own equipment. Core Lite must run without PostgreSQL, Redis/Valkey, Docker, an LLM, external APIs or paid infrastructure.

## 2. Stage 1 authority and data ownership

Core Lite is the sole shared-data authority for:
- shared projects and shared memory;
- shared task lifecycle and accepted operations;
- owner/device enrollment, sessions and permissions;
- durable operation journal, receipts, quarantine and tombstones.

Android is authoritative only for explicitly device-local domains:
- owner-only local credential vault;
- local settings and private notes/drafts;
- Android OS-authorized phone state and operations;
- local UI/presentation state.

Server Desktop owns only permitted presentation preferences/cache and its local UI state. It is not a second business Core. The renderer and Android never access Core Lite's SQLite file directly.

A shared mutation becomes authoritative only after Core Lite validates policy and commits the outcome durably. Local drafts and queued operations are not completed shared work.

## 3. Request, model and execution flow

1. Android or Desktop creates a typed, versioned request.
2. Desktop calls Core Lite over loopback; Android uses the separately authenticated Bridge listener only after pairing, TLS/pinning and scoped authorization are implemented.
3. Core Lite validates owner/device/session, permissions, schema, idempotency and domain invariants.
4. Core Lite records durable task/operation state and applies allowed domain transitions.
5. The response is returned with a durable receipt/status. A transport response alone is not proof of commit.
6. On ambiguous outcomes, clients query using the same operation/idempotency identity before retrying; they never invent a new side effect for an uncertain request.

Model Router is mandatory, but Stage 1 Core Lite must work with zero LLM adapters. It may expose at most one optional local adapter only after explicit approval and resource checks. Android-local llama.cpp inference is optional, disabled by default and bounded by device memory/thermal/battery constraints. No silent cloud fallback or automatic model download. Qwen server models and Ollama belong to Stage 2.

## 4. Typed operations and safety

Operation envelopes are versioned, bounded and idempotent. They carry stable operation/idempotency IDs, owner/device/session references (never credentials), domain/aggregate, operation type, schema version, bounded typed payload or content reference, payload hash, causal/base-version metadata where required, expiry and correlation/causation IDs.

- Missing or ambiguous parameters trigger clarification, not execution.
- Model output is untrusted and never grants permission.
- Core Lite rechecks authorization and domain policy at application/commit time.
- High-impact, financial, legal, credential and irreversible actions require the relevant explicit owner approval gate.
- Secrets, bearer tokens, private keys and recovery material are never stored in operation payloads or ordinary logs.
- Unknown schema versions fail closed.

## 5. Offline, outage and reconnect

When Windows Core Lite is unavailable:
- Android keeps its owner-only vault, local settings, private notes/drafts and OS-authorized phone capabilities available.
- Optional local inference is available only if already installed, explicitly enabled and within resource limits.
- Shared mutations remain pending in a durable Android outbox; the Android client never promotes itself to shared authority.
- Cached shared data is read-only and must carry freshness information.
- Server Desktop may display Core Lite stopped/degraded state but must not claim shared actions succeeded.

The Android outbox has an owner-approved configurable aggregate limit of **1 MiB**. Queue-full behavior is explicit; rejected operations are retained in durable, visible quarantine rather than silently deleted. Large binary payloads are outside the base operation log.

On reconnect:
- reauthenticate and revalidate device/session/permission state;
- resend using the same operation ID and idempotency key;
- retain each operation until its durable ACK is verified;
- query uncertain outcomes before retrying;
- apply tombstones and cursor-floor/full-resync rules;
- preserve competing user-authored content unless a tested merge rule exists;
- never use generic last-write-wins for tasks, identity, permissions or device trust.

The initial idempotency/retry horizon is 90 days. Expired uncertain operations are reconciled, never automatically replayed as new effects.

## 6. Pairing and trust boundary

Use **Owner → Device → Session → Permission → Operation**.

- Owner setup and authorization are local to Core Lite in Stage 1.
- Android creates a random installation ID and Ed25519 key pair; private key remains in Android Keystore.
- Owner initiates pairing in Server Desktop with a short-lived QR challenge containing endpoint, nonce, expiry and certificate/public-key fingerprint; no reusable session token or private key is included.
- Both sides prove key possession and verify channel identity.
- LAN presence is never trust. Use authenticated TLS with pairing-time certificate/key pinning.
- Sessions are short-lived, revocable and bound to owner/device/scopes. Default deny applies.
- Revocation is authoritative at Core Lite; queued operations are reauthorized on reconnect.

Until the full ADR-0013 boundary is implemented and verified, Core Lite's HTTP listener remains loopback-only. Do not enable LAN access as a shortcut.

## 7. Data, persistence and migration

Stage 1:
- SQLite is the durable store owned exclusively by Core Lite.
- Core Lite uses transactional migrations and a storage-backed task/operation journal.
- Android outbox persistence is device-local and bounded; its repository interface must keep operation semantics independent of the storage adapter.
- No PostgreSQL, Redis/Valkey, Docker or external database is required.

Stage 2:
- replace SQLite persistence with PostgreSQL under full Mother Core;
- move local identity/pairing to central Mother identity;
- retain operation IDs, idempotency outcomes, receipts, tombstones, cursors and audit provenance;
- Redis/Valkey remains optional ephemeral coordination only, never durable source of truth.

Backup and recovery are separate from synchronization. Initial recovery targets are RPO ≤24 hours and RTO ≤8 hours; these are targets, not proven guarantees until restore drills pass.

## 8. Delivery and verification gates

1. Keep Core Lite and Android contracts aligned with ADR-0010–ADR-0016.
2. Implement Android durable outbox and authenticated Bridge as separate tasks.
3. Verify pairing, wrong fingerprint, expired/replayed nonce, session expiry, scope denial and revocation.
4. Verify duplicate/reordered/interrupted delivery, lost ACK, same-key retry, crash after commit, tombstone anti-resurrection, cursor-floor rejection, full resync, 90-day expiry and queue-full behavior.
5. Verify Android local functions during Windows host outage without claiming shared completion.
6. Verify Core Lite packaging, process lifecycle, migrations, backup and restore.
7. Keep Model Router deterministic with no adapter; test optional local inference only after separate resource/license approval.

## 9. Stage 2 boundary

Full Mother Core, PostgreSQL, server-hosted Qwen models, Ollama, multi-node Agent workspaces and optional Redis/Valkey are Stage 2 capabilities. They must not leak into Stage 1 runtime dependencies or change the single-authority rule. The migration replaces adapters; it does not introduce a second simultaneous Stage 1 authority.

See [Product Topology](PRODUCT_TOPOLOGY.md), [Implementation Register](../IMPLEMENTATION_REGISTER.md), [Client ↔ Server Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md), [Task Queue Contract](TASK_QUEUE_CONTRACT.md) and [Backup and Restore Verification](BACKUP_RESTORE_VERIFICATION.md).
