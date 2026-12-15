# ADR-0020 — current architecture Android Chat Authority, Consent and Message Lifecycle

- **Status:** Accepted by project owner
- **Date:** 2026-12-14
- **Decision owner:** Repository owner
- **Related:** ADR-0008, ADR-0010–ADR-0016; LOCAL_FIRST_SYNC_SEMANTICS.md; ANDROID_BACKEND_BOUNDARY.md; Issue #486

## Purpose and normative precedence

This ADR defines the architecture and security boundaries for Android chat. It does not claim that chat, E2EE, synchronization or the related APIs are implemented, and it does not authorize code changes.

ADR-0006/0007 and PRODUCT_SCOPE_FREEZE.md define the current server-authoritative topology: Mother Core is the sole shared-data and identity authority; Android and Server Desktop are authenticated clients. This ADR supplements that topology with chat-specific authority, consent and lifecycle rules. The former Windows Core Lite + SQLite shared-authority description in ADR-0010–ADR-0016 is superseded; Core Lite is dev/test-only. Stage 1/alternate architecture label are architecture labels, not project phases or a delivery sequence.

## Accepted chat authority boundaries

The following chat-specific decisions were explicitly authorized by the repository owner on 2026-12-14 in response to Issue #522. They supplement, and do not weaken, the accepted security, synchronization and privacy boundaries.

### 1. Authority and device access

- Mother Core is authoritative for synchronized conversations, accepted messages, message state transitions, shared chat events and durable acknowledgements.
- Android owns only device-local drafts, local presentation state and bounded pending operations until Mother Core accepts them durably.
- An offline draft or queued message is not a sent, delivered or accepted shared message. Android must not promote local state to shared authority when Mother Core is unreachable.
- Pairing and device enrollment do not grant blanket chat access. Permissions are default-deny and must be scoped to an explicitly selected conversation and typed operation.
- A device session must never be treated as an owner session or allowed to call owner-only chat routes. Mother Core revalidates device, session, conversation scope, consent and revocation at operation acceptance/commit.
- Device revocation or session expiry blocks new server-authoritative chat operations. An offline device cannot learn a new revocation and therefore cannot continue server-authoritative work until it reconnects and reauthenticates.

The approved permission vocabulary is `chat.read`, `chat.send`, `chat.sync`, `chat.analyze` and `chat.delete`. Each grant is independently scoped to one enrolled device and one conversation, with explicit expiry/revocation. `chat.delete` additionally requires a current owner session; a device session cannot grant itself delete authority.

### 2. Conversation selection, synchronization and privacy

- Chat history is a separate domain from persistent owner memory. No automatic extraction, summarization into owner memory, indexing or RAG ingestion is authorized.
- Only conversations explicitly selected by the owner may synchronize between Android and Mother Core. Unselected conversations and drafts remain device-local.
- Sync selection is not permission to send the content to an external provider. Every external-provider action still requires separate explicit owner approval under the accepted Model Router and privacy boundaries.
- Chat content is end-to-end encrypted between explicitly enrolled owner-controlled devices. Mother analysis is denied by default and requires a separate, explicit, one-time consent for each message before plaintext is passed to the local Core Model Router.
- Per-message analysis consent is not a conversation-wide or session-wide grant. It never authorizes unrelated messages, conversations, general owner memory, attachments or external-provider egress. External-provider egress remains separately denied unless a distinct owner-approved policy authorizes it.
- Ordinary logs and diagnostics contain metadata only; never record message bodies, bearer tokens, private keys or recovery material.

Each conversation has an independent random content key. The content key is wrapped separately to each enrolled device's encryption public key; Ed25519 device identity keys remain signing-only and must never be repurposed for encryption. Device encryption keys are generated and protected by platform facilities and are not exported in plaintext. A newly paired device receives access only after a separate owner approval. Device revocation rotates the conversation key for future messages and removes the revoked device's future key envelopes; it cannot erase plaintext or keys already retained by that device. An owner-controlled encrypted recovery copy may be included in the existing protected backup flow; no plaintext key export or server-side plaintext key storage is allowed. If every authorized device and the protected recovery copy are lost, the affected history is intentionally unrecoverable. No custom cryptography is permitted; the exact audited implementation/library and supported Android API compatibility must be verified before dependency adoption.

### 3. Message lifecycle and offline behavior

The following are semantic states, not approved wire-level enum names:

1. **Local draft:** editable content held on the device; not visible as a shared message.
2. **Queued locally:** a stable operation ID and idempotency key are persisted in the bounded Android outbox; no durable Core acceptance is implied.
3. **Submitted:** Mother Core has received the operation but has not yet returned a verified durable acknowledgement.
4. **Accepted:** Mother Core has committed the message, idempotency outcome and required state change durably; only then may Android mark it accepted and retire the outbox item.
5. **Retryable failure / terminal rejection:** the UI distinguishes transient transport or service failures from authorization, validation, expiry and policy rejection. Unknown outcomes are reconciled with the same operation identity before retry.
6. **Cancelled:** cancellation is shown only when the owning service confirms the permitted transition. A local UI action alone does not claim that an accepted server operation was cancelled.

Use stable message/operation identities, at-least-once delivery, idempotent processing, durable ACKs and tombstones as required by ADR-0012. Reauthorize queued operations on reconnect. The approved 90-day idempotency/retry horizon and Android 1 MiB configurable outbox/queue-full behavior remain in force. Queue pressure may block only new operations that require synchronization; unrelated local application work remains usable.

### 4. Ordering, conflicts and deletion

- Dialogue is append-oriented. Duplicate/reordered deliveries are deduplicated by stable operation identity; accepted messages/events are not silently overwritten.
- No generic last-write-wins or client-wins rule applies. Competing user-authored content is preserved for resolution unless a tested domain-specific merge exists.
- System/security operations and revocation take precedence over ordinary user mutations.
- Deleting a local copy is not a remote-delete instruction. Remote deletion is a separate Core-authorized operation and must use the accepted tombstone/stale-client protections.
- Conversation archive follows ADR-0008 §42: encrypted export, manifest/checksums, integrity verification, owner-controlled restore/read, and explicit owner confirmation before removing active source records. Archived conversations are not automatically injected into model context.

Owner decision (2026-12-14): use a 30-day trash period, followed by automatic permanent purge at expiry. This is an explicit, narrow exception to ADR-0008 §42's earlier deferral of automatic TTL deletion and supersedes that deferral only for chat items placed in Trash. Local-only deletion removes only the local copy and never implies remote deletion. Remote deletion is a separate owner-authorized Core operation; it enters Trash and is permanently purged after 30 days. The UI must disclose the expiry date and support owner-initiated permanent deletion before expiry. Backups and already-exported archives remain governed by their own retention/restore controls; a chat purge does not silently rewrite an existing verified backup.

### 5. Model and execution boundary

- Mother Core may run with no model adapter or with an explicitly approved local/server adapter. Chat must start and remain usable as a UI without an installed LLM; model-backed responses report unavailable when no approved adapter exists.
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

## Owner decisions — accepted 2026-12-14

Issue #522 was resolved by the repository owner with the following explicit choices:

1. **Mother analysis consent:** one-time consent per message. No default consent, blanket conversation consent or session-wide consent. Revocation prevents any not-yet-started analysis and cancels/quarantines queued analysis work. Content already processed cannot be recalled from the local model's completed computation or from an answer already shown; it is not reused for future analysis, memory extraction, training or external-provider egress.
2. **Permission scopes:** separately grant `chat.read`, `chat.send`, `chat.sync`, `chat.analyze` and `chat.delete`, each scoped to a specific enrolled device and conversation. Grants expire and can be revoked independently. Delete additionally requires a current owner session.
3. **E2EE key lifecycle:** per-conversation random content keys, wrapped to each enrolled device's distinct encryption public key. Ed25519 keys are signing-only. Device keys remain platform-protected and are never exported in plaintext. New-device access requires explicit owner approval. Revocation rotates keys for future messages; already copied plaintext/keys cannot be recalled. An owner-controlled encrypted recovery copy may be retained inside the protected backup boundary. Loss of every authorized device and recovery copy means data is unrecoverable. No custom cryptography; select and pin an audited compatible implementation only after license, API-level and security review.
4. **Trash and permanent deletion:** 30-day Trash, then automatic permanent purge. This is an explicit chat-only exception to ADR-0008 §42's former TTL deferral. Local deletion never deletes the remote copy. Remote deletion is a separate owner-authorized Core operation, also subject to the 30-day Trash period. The UI shows the purge date and offers explicit early permanent deletion.
5. **Selected-chat sync revocation:** unsent queued sync operations are cancelled locally; in-flight/unknown-outcome operations are quarantined and reconciled by the same operation ID before any retry; already accepted messages remain in Core until a separate remote-delete action. Revoked analysis consent cancels queued analysis and blocks new analysis. No implicit remote delete is performed.
6. **Message contract boundary:** attachments remain separate, explicit user-initiated transfer operations with their own permission and bounded transfer lifecycle. The six decisions above do not authorize automatic attachment sync, memory extraction, RAG ingestion, provider egress or arbitrary tool execution.

These choices resolve the owner-decision gate. The exact wire schemas, endpoint names, error codes, cursors and compatibility behavior still require a versioned API/Bridge contract and tests before application implementation.

## Validation required after owner decisions

- Device-only sessions cannot access owner-only chat routes; wrong conversation scope, revoked device, expired session and replayed operation are denied.
- Offline drafts/outbox survive process death without claiming durable acceptance; duplicate, reordered and lost-ACK retries do not duplicate messages.
- Selected-chat sync never includes unselected conversations, general memory, secrets or attachments outside their separate contract.
- E2EE key loss, rotation, device revoke, backup/restore and consent revocation fail closed.
- Local delete, remote delete, tombstone retention, trash expiry and archive restore are tested independently.
- Logs, analytics, model context and external-provider egress contain no unauthorized message content.
- Realme 8i performance, battery, thermal and storage behavior is measured; optional local inference is not required.

## Migration and exit strategy

The Stage 1 / Stage 2 labels do not describe a migration sequence. Mother Core/PostgreSQL remains the shared authority; any permitted client SQLite storage is local cache/draft/outbox only. Message IDs, operation IDs, idempotency outcomes, durable acknowledgements, tombstones, consent provenance and device authorization semantics must remain stable across supported deployment profiles.

## Approval

- **Current status:** Accepted by project owner on 2026-12-14; Issue #522 owner decisions 1–6 are resolved.
- **Implementation authorization:** this ADR records owner-approved requirements and boundaries only. It does not authorize code or dependency changes; the current explicit owner instruction requires separate authorization before implementation. Cryptographic dependency adoption remains subject to audited implementation, compatibility, license and provenance checks.
- **No external egress:** per-message consent authorizes local Core analysis only; it does not authorize third-party providers.
