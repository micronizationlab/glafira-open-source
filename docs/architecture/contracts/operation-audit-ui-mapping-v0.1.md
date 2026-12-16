# Operation / audit / UI mapping v0.1

**Status:** documentation-only contract mapping. No runtime or storage mechanism is selected.

## Authority and evidence

Mother Core is the sole authority for shared state, authorization, accepted operations and durable receipts. Android/Desktop clients, local caches and outboxes are non-authoritative. Bridge/API is transport only. Core Lite is dev/test harness only.

The UI must distinguish transport progress from durable acceptance. A client-side state, optimistic update, local database write or HTTP success is not a Mother Core commit.

## Operation state projection

| Core operation state | UI projection | Required evidence / restriction |
|---|---|---|
| received | Accepted for processing / pending | Request received only; not completed. |
| validated | Validating | Input passed validation; no permission or commit claim. |
| authorized | Authorized (transient) | Authorization for this operation only; not a durable permission grant. |
| committing | Applying | Commit in progress; do not show completed. |
| committed | Completed | Show durable receipt/ACK supplied by Mother Core. |
| failed | Failed | No false receipt. Do not claim “no partial effect” unless contract evidence guarantees it. |
| rejected | Rejected | Show safe reason; no success state. |
| tombstoned | Closed | No retry under the tombstoned operation identity. |

The authorized stage is an operation-stage result, not a reusable permission. A durable permission must be independently checked against Owner, Device, operation type, resource/scope and policy version.

## Idempotency and conflict projection

- Same operation ID + same canonical fingerprint: return the same authoritative result/receipt; UI may show the existing operation rather than create a duplicate.
- Same operation ID + conflicting fingerprint: deny the conflicting request; show “This request conflicts with an earlier request.” Do not silently replace payload or reuse the prior receipt.
- Client outbox remains pending until Mother Core durable ACK is received.
- Retry is permitted only according to the operation contract and after reconciling current state.
- A duplicate transport response must not create a second visible completion or a second side effect.

## Audit mapping

| Event condition | Audit / UI rule |
|---|---|
| Operation received/validated | Record only bounded safe metadata; UI remains pending/validating. |
| Authorization decision | Record allow/deny decision metadata; UI authorization is transient and scoped. |
| Commit begins | Preserve correlation with operation ID; UI shows applying. |
| Commit succeeds | Durable receipt and audit outcome must be correlated; UI shows completed only after durable ACK. |
| Commit fails/rejects | Record safe failure class; UI shows failed/rejected, never a false receipt. |
| Duplicate same fingerprint | Reuse the same result; do not create a second semantic operation. |
| Conflicting fingerprint | Deny and audit conflict; do not disclose payload. |
| Audit unavailable | Protected transition is denied; no UI success. |
| Notification obligation | Track the obligation separately from delivery attempt/result. A committed state is not rolled back merely because delivery later fails unless a separate contract says otherwise. |
| Outbox pending | UI clearly states “Waiting for Mother Core confirmation.” |
| Durable ACK received | UI may show “Saved by Mother Core” with the authoritative receipt/reference. |

## Notification obligation versus delivery

A notification obligation is a separately tracked consequence of a committed or security-sensitive transition. Creating the obligation and delivering a notification are distinct facts. The UI must not infer delivery from obligation creation, nor infer that the underlying operation failed solely because delivery is delayed. Delivery mechanism remains UNKNOWN.

## Non-authoritative client boundaries

- Client cache is a display aid only; stale or offline cache must be visibly marked.
- Outbox pending is not accepted shared state.
- Renderer/WebView has no direct SQLite authority and cannot independently commit shared data.
- Bridge/API is transport only and cannot grant identity, permission or operation authority.
- Core Lite is a development/test harness only and cannot become a production or fallback authority.
- No silent cloud fallback, dual-write or client-side authority failover.

## Forbidden audit fields

Never place any of the following in audit events, diagnostic logs, traces, export bundles or UI detail panes:
- passwords;
- recovery keys;
- private keys;
- open session tokens;
- raw challenge secrets;
- owner memory content;
- chat payloads;
- prompts;
- model outputs;
- credentials.

Use safe event identifiers, bounded status codes, correlation identifiers and redacted metadata only. Exact schema, retention and storage remain unselected.

## Failure presentation

Project failure classes from the GLAFIRA 041 taxonomy without inventing new retry semantics. In particular: AUDIT_UNAVAILABLE denies protected transitions; IDEMPOTENCY_CONFLICT denies the conflicting fingerprint; REPLAY_DETECTED does not permit same-evidence retry; CONCURRENCY_CONFLICT requires refresh/reconciliation; and STORAGE_UNAVAILABLE requires same-ID reconciliation where specified. The complete taxonomy remains the source of retry/terminality rules.

## Change boundary

No code, database, persistence, audit-storage, token, challenge, lock, crypto, notification-delivery, clock-safety, fencing or authority-epoch mechanism is selected. No ADR or BLOCK_REGISTRY status changes; no dependencies, lockfiles, CI or workflows are changed.