# Outbox durable ACK UX v0.1

**Status:** UX contract only; no transport or persistence mechanism selected.

## Authority and receipt
- Outbox is pending request state, not authority.
- Android outbox remains pending until Mother Core returns a durable acknowledgement (ACK).
- A client must never display a durable receipt based only on local enqueue, network send, HTTP acceptance or cached state.
- Bridge is authenticated transport only. Mother Core is the sole authority.
- Network failure does not prove rollback or success; reconcile the same operation identity before presenting a final result.

## User-visible states
| State | Short copy |
|---|---|
| pending | Waiting to sync |
| sent | Sent; awaiting confirmation |
| acked | Confirmed |
| failed | Could not complete |
| revoked | Access revoked |
| expired | Request expired |
| needs owner | Owner action required |

## Retry and conflicts
- Retry reconciles the same operation ID; it must not create a second effect.
- Same operation ID and same fingerprint returns the same result.
- Conflicting fingerprint is denied.
- No silent retry effect and no false receipt.

## Privacy
No secrets, chat payloads, prompts, model outputs or credentials in outbox diagnostics. Client cache is not authority. No cloud fallback.

**Rollback:** remove this documentation file.