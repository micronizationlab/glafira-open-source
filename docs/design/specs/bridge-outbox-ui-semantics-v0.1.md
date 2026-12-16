# Bridge / Outbox UI Semantics v0.1

**Status:** Documentation specification; no implementation or mechanism selected.

## Authority and transport boundary

- Mother Core is the sole authority for shared identity, permissions, operation outcomes and durable receipts.
- Bridge is authenticated transport only. A successful transport send is not authorization, acceptance or durable completion.
- Outbox is pending request state, not authority.
- Android outbox entries remain pending until Mother Core returns a durable acknowledgement (ACK).
- Client cache, local queue state and renderer state never establish authority.
- No silent cloud fallback, alternate authority, dual-write or implicit trust.

## Pairing and device trust

- Scanning a pairing QR creates only a pairing request.
- Explicit owner confirmation is required before a device is trusted or enrolled.
- QR scan, successful transport handshake or local cache state alone never grants trust or permission.
- A revoked device cannot restore its own session. Re-enrollment follows the owner-controlled identity procedure.

## User-visible states

| State | Short UI copy | Meaning |
|---|---|---|
| pending | Waiting for Mother Core | Request is queued; no durable ACK yet. |
| sent | Sent · awaiting confirmation | Transport accepted the request for delivery; outcome is not final. |
| acked | Confirmed by Mother Core | Durable ACK received and verified. |
| failed | Could not sync | No successful durable outcome is asserted. |
| revoked | Device access revoked | Further operations must be denied. |
| expired | Request expired | A fresh owner-authorized action may be required. |
| needs owner | Owner confirmation required | No automatic trust or permission is granted. |

A UI must not display “completed”, “saved to server” or equivalent before the durable ACK is verified. Delivery retries must not create a second effect; no silent retry effect is permitted. Retry policy and delivery mechanism remain unspecified here.

## Failure-class presentation

| Failure class / condition | User-safe message |
|---|---|
| SERVER_UNREACHABLE / server unavailable | Mother Core is unavailable. Your request remains pending. |
| UNAUTHENTICATED | Sign in to continue. |
| DEVICE_REVOKED | This device no longer has access. |
| SESSION_EXPIRED | Your session expired. Sign in again. |
| PERMISSION_NOT_GRANTED | This action is not permitted. |
| POLICY_VERSION_MISMATCH | Permissions changed. Refresh access and try again. |
| AUDIT_UNAVAILABLE | This protected action is temporarily unavailable. |
| ACK not received | Waiting for durable confirmation. |

Map only confirmed failure classes. Do not infer revocation, expiry or success from a timeout.

## Privacy and diagnostics

- No secrets, passwords, recovery keys, private keys, session tokens or raw challenge material in UI or logs.
- No chat payloads, prompts, model outputs or owner memory content in UI or logs.
- Diagnostics show safe status and non-secret correlation metadata only.
- Export is redacted before leaving the local environment and requires explicit owner consent.

## Accessibility and interaction

- State must be conveyed by text and icon/shape, never color alone.
- Pairing confirmation and rejection are explicit, separately labelled actions.
- Pending, failed, revoked and expired states remain understandable to screen readers.
- Focus order follows the visual reading order; controls have visible focus.
- Motion is non-essential and respects reduced-motion preferences.

## Non-goals and open questions

This document does not select retry scheduling, transport protocol, persistence, database, token, challenge, locking, cryptographic or notification-delivery mechanisms. Exact timeout and retention values remain UNKNOWN pending owner decisions.
