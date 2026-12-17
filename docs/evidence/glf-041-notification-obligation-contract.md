# GLAFIRA 041 — active-device recovery notification obligation contract

**Governing issue:** #905  
**Controlling contract:** identity-transition-contract-suite-v0.1.md pinned at bf36c1ff1a5a481897d59924e1a5f935d65fec9e  
**Owner policy:** active trusted devices must be notified.  
**Status:** Obligation semantics are specified here; delivery infrastructure and remaining operational policy values are not selected.

## 1. Purpose and non-goals

A notification obligation is a durable Mother Core record that a security-relevant event must be communicated to an eligible device. It is not the delivery itself, not proof of identity, not authorization evidence and not a second authority.

The obligation must be distinguished from:
- the identity transition and its audit event;
- an attempted transport delivery;
- a device acknowledgement of receipt;
- a user's confirmation or approval.

This contract does not choose a database, persistence layer, queue, outbox library, push provider, email provider, websocket transport, retry scheduler, authority epoch or production transaction mechanism. Core Lite SQLite remains a dev/test harness only.

## 2. Required obligation semantics

Each obligation represents one source event for one recipient device. The canonical logical identity is the tuple (source_event_id, recipient_device_ref, notification_kind). It must be unique and idempotent.

Required metadata:
- obligation_id: opaque unique identifier;
- source_event_id: opaque reference to the authoritative audit event;
- notification_kind: closed enumeration;
- owner_ref and recipient_device_ref: opaque references;
- created_at: Mother Core event time;
- state: closed enumeration;
- attempt_count: bounded non-negative integer;
- next_attempt_at: present only if a retry policy is later approved;
- acknowledged_at: present only after an authenticated recipient acknowledgement;
- terminal_reason: closed enumeration when no further delivery is possible.

Never store a recovery key, password, private key, open session token, raw challenge, signature, device secret, chat payload, owner memory, notification body in the audit record, or arbitrary free-form caller content.

## 3. Source events and recipient set

The pinned v0.1 contract associates recovery start/completion with IDN-AUDIT-03 and notification obligation with IDN-AUDIT-10. The recovery plan requires active devices to be notified.

For each required source event, the obligation must be created in the same authoritative commit boundary as:
1. the identity transition;
2. its mandatory audit event;
3. the idempotency/receipt state needed to reconcile a lost response.

If the obligation cannot be committed, the protected transition fails closed with NOTIFICATION_OBLIGATION_FAILED or AUDIT_UNAVAILABLE according to the failure source. No success receipt may claim a protected transition committed without its required obligation.

The exact recipient snapshot rule remains an owner decision. Candidate rules:
- Snapshot all trusted, non-revoked devices at source-event commit (recommended because it makes the obligation set deterministic).
- Snapshot devices trusted at recovery start and preserve those recipients through completion.
- Re-evaluate the trusted-device set independently for each event.

A recipient reference must remain opaque and bound to the exact device identity. A client cannot add or substitute recipients.

## 4. Delivery state machine

The following logical states are proposed; they do not imply a particular queue or worker implementation:

| State | Meaning | Permitted next state |
|---|---|---|
| PENDING | Obligation committed; no delivery attempt confirmed | IN_FLIGHT, CANCELLED_NOT_DELIVERABLE |
| IN_FLIGHT | One bounded delivery attempt is active | ACKNOWLEDGED, RETRYABLE_FAILURE, TERMINAL_FAILURE |
| RETRYABLE_FAILURE | Attempt failed; obligation remains outstanding | PENDING, IN_FLIGHT, CANCELLED_NOT_DELIVERABLE |
| ACKNOWLEDGED | Recipient authenticated and acknowledged receipt | Terminal |
| TERMINAL_FAILURE | Owner-approved terminal delivery policy says no further attempt | Terminal |
| CANCELLED_NOT_DELIVERABLE | Recipient is no longer eligible or cannot receive under approved policy | Terminal |

A retryable or terminal delivery failure never rewrites the identity transition as failed and never rolls back a committed recovery. It also never counts as delivery success.

An acknowledgement must be bound to the obligation ID and exact recipient Device identity, received over an authenticated Mother Core session. It proves receipt only. It does not satisfy Ed25519 recovery proof-of-possession, owner approval, step-up or any other authorization requirement.

The retry interval, maximum attempts, jitter, expiry and terminal-failure conditions are not selected. No worker may silently discard an unacknowledged obligation before an owner-approved expiry rule exists.

## 5. Safe message content

Notification bodies must be generated from closed templates and bounded event metadata, never copied from request payloads or free-form strings.

Allowed content candidates:
- generic event category (for example, “Owner recovery was initiated” or “Owner recovery completed”);
- coarse event time;
- a generic instruction to contact the Owner through the configured trusted process if the event was unexpected;
- a non-secret reference to the event, if the Owner approves it.

Forbidden content:
- recovery key, password, token, private key, challenge, signature or proof;
- raw device identifiers or public-key material unless separately approved;
- operation payloads, chat, prompts, model output, memory, files or personal data;
- security details that let a recipient impersonate another device or complete recovery;
- free-form content supplied by a client or external provider.

The channel may impose its own size and privacy limits. No channel is selected by this contract.

## 6. Unavailable, revoked and replaced devices

The following outcomes must be distinguished:

- Device offline/unreachable: obligation remains outstanding and follows the owner-approved retry/expiry policy.
- Temporary transport failure: record a bounded failure class and retry only under the approved schedule.
- Device revoked before delivery: do not deliver new security content to the revoked device; retain the obligation and mark it not deliverable according to the approved recipient-snapshot rule.
- Device key rotated/re-enrolled: never redirect an old obligation to a new device identity. A new enrollment is a new identity and requires a separately defined recipient decision.
- Device acknowledges after its authorization was revoked: receipt acknowledgement may be retained as delivery evidence only if the acknowledgement is authenticated to the exact original Device identity; it does not restore trust.
- Duplicate delivery attempt: same obligation ID and recipient binding; no duplicate identity transition or second obligation.

Whether revoked devices retain a notification obligation for an already committed event, and how long unreachable obligations remain outstanding, require owner confirmation.

## 7. Failure and reconciliation rules

| Failure point | Required result |
|---|---|
| Before identity + audit + obligation commit | No state effect, no obligation, no success receipt |
| Obligation write fails during protected transition | Fail closed; no protected state effect or success receipt |
| Commit succeeds but HTTP response is lost | Client reconciles by the same source event/idempotency identity |
| Delivery fails after commit | Identity transition remains committed; obligation remains pending/retryable |
| Delivery acknowledgement is lost | Retry same obligation ID; duplicate receipt is idempotent |
| Device becomes revoked during delivery | Re-check recipient eligibility; no authority or trust restoration |
| Notification worker/process restarts | Reconcile from durable obligation state; do not infer success from in-memory work |
| Audit storage unavailable | Protected transition fails closed; no false obligation or success receipt |

The obligation is authoritative only when Mother Core confirms its durable commit. Client-side queues, local notifications, logs or transport success are not proof of obligation creation.

## 8. Owner decisions required

| Decision | Options | Status |
|---|---|---|
| Recipient snapshot | Current trusted devices at each event; recovery-start snapshot carried through; another explicit rule | Not selected |
| Required source events | Recovery start and completion; also abort, key rotation, device revoke or other transitions | Start/completion are contract-linked; broader set not selected |
| Delivery channels | Local authenticated session/polling; push provider; email; multiple channels | Not selected |
| Retry schedule | Fixed interval; bounded exponential backoff; another schedule | Not selected |
| Maximum attempts / expiry | No expiry until ack; fixed retention; bounded attempts then terminal | Not selected |
| Acknowledgement | Authenticated device receipt; application-level confirmation; another exact definition | Not selected |
| Revoked device | Retain obligation as not deliverable; cancel; another rule | Not selected |
| Re-enrolled device | Never redirect; require new obligation; another explicit rule | No redirection is the safe baseline; owner confirmation required |
| Message content | Generic event category and coarse time; additional fields | Generic-only is recommended; not approved |
| Delivery metadata retention | Explicit duration for obligation and attempt records | Not selected |

**Recommended baseline for owner review (not approved policy):** one obligation per source event and device; snapshot currently trusted devices at the source-event commit; generic event-only content; authenticated receipt acknowledgement; bounded retries; never redirect an obligation to a new device identity; no email or external provider until explicitly approved.

## 9. Implementation boundary

- No durable notification outbox/delivery worker/evidence path was found in the current identity runtime.
- The owner requirement to notify active devices is fixed; this document specifies the logical separation of obligation and delivery.
- No code, database schema, dependency, transport, external provider, transaction, persistence or authority mechanism is introduced.
- Durable obligation storage and atomicity must be implemented only after the separate authority/persistence decision.
- Failure-injection tests for obligation-write failure and delivery failure become meaningful only after those boundaries exist.

**Disposition:** OQ-041-006 remains OWNER POLICY RESOLVED / CONTRACT SEMANTICS SPECIFIED / IMPLEMENTATION AND DELIVERY POLICY OPEN. This packet does not claim delivery is implemented or choose its mechanism.
