# ADR-0020 — Stage 1 Android Chat Authority, Consent and Message Lifecycle

- **Status:** Proposed — owner decisions outstanding
- **Date:** 2026-12-13
- **Decision owner:** Repository owner
- **Related:** ADR-0008, ADR-0010–ADR-0016; LOCAL_FIRST_SYNC_SEMANTICS.md; ANDROID_BACKEND_BOUNDARY.md; Issue #486

## Purpose and normative precedence

This ADR defines the Stage 1 boundaries required before implementing Android chat. It does not claim that chat, E2EE, synchronization or the related APIs are implemented.

For Stage 1, ADR-0010 through ADR-0016 are the normative authority, Core Lite, offline-sync, pairing/session, Model Router, component and owner-authentication decisions. They supersede conflicting historical server-hosted topology statements in ADR-0006–ADR-0009 and older summaries. In particular, Windows Core Lite + SQLite is the shared authority; Android is an authenticated client, not a second Core. This ADR does not change that topology or invent API paths.

## Proposed Stage 1 boundaries

The following requirements are consistent with the accepted ADRs and the owner's previously supplied chat preferences. They are recorded here as the proposed chat-specific baseline; unresolved details below remain blocked pending explicit owner decisions.

### 1. Authority and device access

- Core Lite is authoritative for synchronized conversations, accepted messages, message state transitions, shared chat events and durable acknowledgements.
- Android owns only device-local drafts, local presentation state and bounded pending operations until Core Lite accepts them durably.
- An offline draft or queued message is not a sent, delivered or accepted shared message. Android must not promote local state to shared authority when Core Lite is unreachable.
- Pairing and device enrollment do not grant blanket chat access. Permissions are default-deny and must be scoped to an explicitly selected conversation and typed operation.
- A device session must never be treated as an owner session or allowed to call owner-only chat routes. Core Lite revalidates device, session, conversation scope, consent and revocation at operation acceptance/commit.
- Device revocation or session expiry blocks new server-authoritative chat operations. An offline device cannot learn a new revocation and therefore cannot continue server-authoritative work until it reconnects and reauthenticates.

Exact Bridge scope names, claims and endpoint contracts are not selected by this ADR.

### 2. Conversation selection, synchronization and privacy

- Chat history is a separate domain from persistent owner memory. No automatic extraction, summarization into owner memory, indexing or RAG ingestion is authorized.
- Only conversations explicitly selected by the owner may synchronize between Android and Core Lite. Unselected conversations and drafts remain device-local.
- Sync selection is not permission to send the content to an external provider. Every external-provider action still requires separate explicit owner approval under the accepted Model Router and privacy boundaries.
- Chat content is end-to-end encrypted. Mother/Core analysis is denied by default and requires explicit owner consent with a narrowly scoped authorization; the exact consent unit and lifetime remain unresolved.
- Consent for one approved content scope does not authorize access to unrelated conversations, general owner memory, unrelated files or external-provider egress.
- Ordinary logs and diagnostics contain metadata only; never record message bodies, bearer tokens, private keys or recovery material.

The E2EE requirement is recorded as a product/privacy boundary only. No cipher suite, key hierarchy, device-key sharing scheme, recovery protocol or cryptographic dependency is selected here.

### 3. Message lifecycle and offline behavior

The following are semantic states, not approved wire-level enum names:

1. **Local draft:** editable content held on the device; not visible as a shared message.
2. **Queued locally:** a stable operation ID and idempotency key are persisted in the bounded Android outbox; no durable Core acceptance is implied.
3. **Submitted:** Core Lite has received the operation but has not yet returned a verified durable acknowledgement.
4. **Accepted:** Core Lite has committed the message, idempotency outcome and required state change durably; only then may Android mark it accepted and retire the outbox item.
5. **Retryable failure / terminal rejection:** the UI distinguishes transient transport or service failures from authorization, validation, expiry and policy rejection. Unknown outcomes are reconciled with the same operation identity before retry.
6. **Cancelled:** cancellation is shown only when the owning service confirms the permitted transition. A local UI action alone does not claim that an accepted server operation was cancelled.

Use stable message/operation identities, at-least-once delivery, idempotent processing, durable ACKs and tombstones as required by ADR-0012. Reauthorize queued operations on reconnect. The approved 90-day idempotency/retry horizon and Android 1 MiB configurable outbox/queue-full behavior remain in force. Queue pressure may block only new operations that require synchronization; unrelated local application work remains usable.

### 4. Ordering, conflicts and deletion

- Dialogue is append-oriented. Duplicate/reordered deliveries are deduplicated by stable operation identity; accepted messages/events are not silently overwritten.
- No generic last-write-wins or client-wins rule applies. Competing user-authored content is preserved for resolution unless a tested domain-specific merge exists.
- System/security operations and revocation take precedence over ordinary user mutations.
- Deleting a local copy is not a remote-delete instruction. Remote deletion is a separate Core-authorized operation and must use the accepted tombstone/stale-client protections.
- Conversation archive follows ADR-0008 §42: encrypted export, manifest/checksums, integrity verification, owner-controlled restore/read, and explicit owner confirmation before removing active source records. Archived conversations are not automatically injected into model context.

The previously discussed 30-day trash behavior and the exact point at which a trashed local or remote conversation may be permanently removed are not yet reconciled with ADR-0008 §42. No automatic TTL deletion or remote purge may be implemented until the owner resolves this conflict.

### 5. Model and execution boundary

- Stage 1 Core Lite may run with no model or one approved local adapter. Chat must start and remain usable as a UI without an installed LLM; model-backed responses report unavailable when no approved adapter exists.
- No silent cloud fallback, automatic model download or arbitrary provider selection.
- Model output is untrusted and cannot authorize device operations, change permissions, create agents or mutate shared state without a separately authorized typed operation.
- Android-local inference remains optional/experimental and disabled by default under ADR-0015; it is not a prerequisite for chat, pairing or synchronization.

## Alternatives considered

| Alternative | Reason not selected |
|---|---|
| Android becomes an independent chat authority while offline | Conflicts with ADR-0010; device drafts/outbox are not shared authority. |
| Synchronize every conversation by default | Violates the owner's selected-chat privacy boundary and least-privilege pairing model. |
| Treat pairing as blanket chat permission | Conflicts with ADR-0013 default-deny scoped sessions. |
| Store chat content in general owner memory automatically | Violates domain separation and explicit owner control. |
| Give Mother unconditional plaintext analysis access | Conflicts with the E2EE and explicit-consent boundary. |
| Generic last-write-wins for messages | Can silently erase competing user-authored content; conflicts with ADR-0012. |
| Custom cryptography or an unreviewed E2EE dependency | Rejected; no cryptographic implementation may be invented in this ADR. |
| Defer offline drafts entirely | Unnecessarily removes permitted device-local work; queued operations still cannot claim server acceptance. |

## Owner decisions still required — implementation blockers

The following items must be resolved explicitly before #501 can implement the corresponding behavior. They are not silently selected by this ADR.

1. **Analysis-consent granularity and lifetime:** per message, per conversation, or per session; how revocation affects future analysis and already processed/model-derived content.
2. **Bridge permission vocabulary:** exact read/send/sync/analyze/delete scopes, whether each is separately granted, and whether a grant can be limited to one conversation and device.
3. **E2EE key lifecycle:** conversation key generation, multi-device distribution, rotation, backup/recovery, device revocation and the narrowly scoped mechanism (if any) by which Core may analyze consented content. No library or cipher suite is selected.
4. **Trash and permanent deletion:** confirm the 30-day trash period, whether expiry triggers automatic permanent deletion or an owner prompt, and how local-only deletion differs from an explicit remote deletion. Reconcile with ADR-0008 §42.
5. **Message and event contract:** exact wire-level states, message envelope, ordering/cursor, cancellation rules, attachment/file transfer boundary and endpoint paths. These belong in versioned API/Bridge contracts.
6. **Selected-chat synchronization UX:** how the owner selects/deselects conversations, what happens to already queued messages when consent or sync selection is revoked, and whether the owner must confirm each device's access separately.

Until these decisions are recorded in an accepted ADR and the corresponding API/Bridge contract is approved, Android chat implementation must remain blocked. No dependency addition, provider egress, new permission or data-retention behavior is authorized by this Proposed ADR.

## Validation required after owner decisions

- Device-only sessions cannot access owner-only chat routes; wrong conversation scope, revoked device, expired session and replayed operation are denied.
- Offline drafts/outbox survive process death without claiming durable acceptance; duplicate, reordered and lost-ACK retries do not duplicate messages.
- Selected-chat sync never includes unselected conversations, general memory, secrets or attachments outside their separate contract.
- E2EE key loss, rotation, device revoke, backup/restore and consent revocation fail closed.
- Local delete, remote delete, tombstone retention, trash expiry and archive restore are tested independently.
- Logs, analytics, model context and external-provider egress contain no unauthorized message content.
- Realme 8i performance, battery, thermal and storage behavior is measured; optional local inference is not required.

## Migration and exit strategy

Stage 2 may replace the SQLite/Core Lite persistence adapter with Mother Core/PostgreSQL, but must preserve message IDs, operation IDs, idempotency outcomes, durable acknowledgements, tombstones, consent provenance and device authorization semantics. Transport, storage and identity adapters may change without changing the authority and privacy guarantees.

## Approval

- **Current status:** Proposed; owner decisions 1–6 above remain open.
- **No implementation approval:** merging this ADR records the design and blockers only. It does not authorize chat code, E2EE dependencies, endpoint changes or provider access.
