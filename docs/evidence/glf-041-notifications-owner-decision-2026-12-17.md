# GLAFIRA 041 — Notifications owner decision packet

**Decision date:** 2026-12-17  
**Owner decision:** ACCEPTED — recipient snapshot A; channel A; retry B; expiry B (7 days); acknowledgement C.  
**Scope:** Notification policy and implementation plan only. No outbox, worker, transport or persistence implementation is authorized here.

## 1. Accepted owner decisions

### 1.1 Recipient snapshot — option A

For each source event, create the recipient set from trusted active Devices at that event's commit boundary. The snapshot is immutable for that obligation. A later enrollment, revocation or replacement does not silently rewrite the original recipient set.

Each obligation is keyed by source-event identity and exact Device identity. A new source event receives its own snapshot.

### 1.2 Channel — option A

Use authenticated polling of Mother Core only.

- No push provider, email, SMS or third-party delivery channel.
- A Device must authenticate as the exact snapshotted Device to retrieve its obligations.
- Poll responses contain only generic safe notification content and opaque references.
- Polling is not identity proof, recovery proof or Owner approval.

### 1.3 Retry — option B

Use exponential backoff with full jitter, with these proposed operational parameters:

- Initial backoff ceiling: 1 minute.
- Exponential multiplier: 2.
- Maximum backoff ceiling: 6 hours.
- Full jitter: choose a delay uniformly from zero to the current ceiling.
- Retry only while the obligation remains unexpired and not delivered.
- The seven-day expiry is the hard upper bound; no retry may extend it.

The schedule is a bounded default, not a delivery guarantee. Retry state must be deterministic under replay and must not create duplicate obligations.

### 1.4 Expiry — option B

An unacknowledged obligation expires seven days after its source event/obligation creation timestamp. Expiry is terminal and must be visible as a distinct outcome; it must not be represented as successful delivery or acknowledgement.

### 1.5 Acknowledgement — option C

Maintain two independent statuses:

1. **Delivery:** the obligation was returned to the exact authenticated Device in a successful Mother Core poll response.
2. **Acknowledgement:** the application explicitly submitted an authenticated receipt for that obligation.

A delivery status does not imply application acknowledgement. Acknowledgement does not mean the user approved the underlying event. Store separate timestamps and outcomes. A delivered-but-unacknowledged obligation remains pending until acknowledgement or seven-day expiry.

## 2. Revoked, offline and replaced recipients

- Offline recipients remain in the immutable snapshot and may poll until expiry.
- Revoked recipients cannot authenticate to retrieve or acknowledge obligations after revocation.
- Do not redirect an old Device's obligation to a newly enrolled Device, even if the user regards it as a replacement.
- Record terminal outcomes for revoked/expired recipients without leaking notification contents.
- The exact terminal status vocabulary and whether a revoked recipient's obligation is marked immediately or only on the next reconciliation pass must be finalized in the implementation contract; no recipient reassignment is permitted.

## 3. Message and security constraints

- Messages are generic and contain no recovery key, private key, proof, bearer token, password, challenge, chat content, prompt, model output or sensitive Owner data.
- Polling requires normal authenticated session and live Device authorization.
- A notification cannot grant permissions or change identity state.
- Obligation creation is logically separate from delivery. A delivery failure cannot be reported as delivery success and cannot silently roll back an already committed source transition.
- Once a durable obligation boundary exists, source transition and obligation creation must have one defined commit outcome.

## 4. Implementation plan — not authorization to implement

1. Specify the durable obligation/outbox record and immutable recipient snapshot.
2. Specify authenticated polling request/response and per-Device isolation.
3. Implement retry scheduling with persisted next-attempt and expiry timestamps.
4. Implement separate delivery and application-acknowledgement transitions.
5. Add idempotency tests for source-event replay, duplicate polling and duplicate acknowledgement.
6. Add fault injection for obligation-write failure, delivery failure, restart, expiry and revocation.
7. Prove no obligation is redirected to a different Device identity.

**Gate:** durable outbox and transaction coupling require the separate authority/persistence decision. Do not introduce push/email providers or in-memory substitutes presented as durable evidence.

## 5. Supersession and non-claims

This packet supersedes earlier statements that recipient snapshot, channel, retry model, expiry period and acknowledgement model were awaiting Owner selection. It does not close OQ-041-006 implementation or failure-injection requirements.
