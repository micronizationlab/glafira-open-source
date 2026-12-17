# GLAFIRA 041 — audit policy decision packet

**Governing issue:** #904  
**Controlling contract:** docs/architecture/contracts/identity-transition-contract-suite-v0.1.md, pinned at bf36c1ff1a5a481897d59924e1a5f935d65fec9e  
**Implementation evidence:** docs/evidence/glf-041-residual-oq-od-assessment.md  
**Status:** Policy shape and fail-closed invariant are documented; retention, reader roles and export policy remain owner decisions. No audit store or persistence mechanism is selected.

## 1. Decision summary

The pinned contract already defines 11 audit event classes (IDN-AUDIT-01…11), symbolic retention classes (AUTHORITY, SECURITY, OPERATION, DELIVERY), mandatory correlation, a forbidden-data list, and fail-closed handling for protected transitions. The current Mother Core identity runtime does not implement a complete durable identity-audit writer/store. Existing warning logs and narrow grant records are not a substitute.

This packet does not change the pinned v0.1 contract. It makes the remaining policy decisions explicit so a later successor contract and implementation can be bounded.

## 2. Canonical event catalogue

| Event | Trigger | Required metadata (bounded) | Never record |
|---|---|---|---|
| IDN-AUDIT-01 | Owner setup | event/request ID, opaque Owner ref, transition, result, timestamp, policy revision if applicable | password, setup token, recovery key |
| IDN-AUDIT-02 | Owner lock, unlock, compromise, restore | Owner ref, from/to state, reason class, evidence type, policy revision | secret proof, credential payload |
| IDN-AUDIT-03 | Recovery start, deadline, completion, abort, mass revoke | recovery ref, Owner ref, transition, deadline result, evidence type, bounded affected-object summary | recovery key, device secret, chat or memory |
| IDN-AUDIT-04 | Enrollment lifecycle | enrollment ref, opaque Owner/Device refs, challenge result, signature evidence type, from/to | raw challenge, private key, QR secret |
| IDN-AUDIT-05 | Device lifecycle | Owner/Device refs, from/to, reason class, child-invalidation summary | private key, credentials |
| IDN-AUDIT-06 | Session lifecycle | Owner/Device/Session refs, transition, expiry class, policy revision, result | open token, verifier or refresh secret |
| IDN-AUDIT-07 | Permission lifecycle | grant ref, Owner/Device/resource refs, scope identifier, policy revision, transition, evidence type | prompt, chat payload, memory |
| IDN-AUDIT-08 | Operation lifecycle | operation/request ID, Owner/Device/Session/Permission refs, transition, result, policy revision | operation payload, prompts, model output |
| IDN-AUDIT-09 | Challenge/step-up replay or consume failure | evidence type, opaque ref, result class, correlation ID | challenge or proof secret |
| IDN-AUDIT-10 | Notification obligation/delivery | obligation ID, source event ID, recipient class/ref, delivery status, bounded attempt count | notification secret or body content |
| IDN-AUDIT-11 | Audit/authority/clock failure | subsystem class, transition ref, result, safe timestamp/source status | any secret or user content |

The event catalogue is metadata-only. Correlation IDs and object references must be opaque, non-secret and non-reversible by clients. Use enumerated result/reason/evidence classes; do not persist free-form error strings, request headers, request bodies, stack traces or arbitrary caller-supplied values.

## 3. Redaction allowlist

An implementation may emit only fields explicitly admitted by the event-specific schema. The following is the proposed common allowlist; each event may use a strict subset:

- event_id: random opaque event identifier.
- correlation_id: random opaque correlation identifier, never derived from a token, secret or user content.
- event_type: one of IDN-AUDIT-01…11.
- transition_id: stable contract transition identifier.
- result_code and reason_class: closed enumerations.
- occurred_at: Mother Core event timestamp, with clock/source status where relevant.
- owner_ref, device_ref, session_ref, permission_ref, operation_ref, recovery_ref: opaque references only.
- policy_revision: only when an approved revision identifier exists; do not invent one in this packet.
- evidence_type: closed enumeration such as recovery-key, Ed25519-PoP, owner-password, or none; never the evidence value.
- affected_object_count: bounded integer, only where the event contract requires it.

**Forbidden in every event:** passwords, recovery keys, private keys, open session tokens, refresh tokens, verifier values, raw challenges/nonces, signatures/proofs, backup keys, authorization headers, cookies, credentials, personal data not explicitly approved, owner memory, chat payloads, prompts, model output, file contents, notification body content and raw exception text.

Redaction must happen before persistence. Tests must inject sentinel values for every forbidden class and prove that none appear in serialized audit records, logs, receipts or error responses. Unknown fields must be rejected, not silently copied.

## 4. Fail-closed and transaction semantics

The pinned contract requires the critical audit event to be committed with the protected identity transition. Therefore:

1. A protected transition that requires audit must not become visible unless its corresponding audit event is durably committed in the same authoritative transaction boundary.
2. If audit commitment is unavailable, deny the protected transition with AUDIT_UNAVAILABLE; do not mutate protected state and do not issue a success receipt.
3. An audit failure after a request has been accepted but before commit is not a successful transition. The client must reconcile by the same idempotency/correlation identity.
4. A failure response must not expose the underlying secret, SQL statement, file path, raw exception or audit payload.
5. The audit-failure incident path may record only bounded safe operational metadata if an independently safe channel exists. It must not bypass the fail-closed rule.
6. No default telemetry export, external provider forwarding or client-side audit authority is enabled.

These are contract semantics, not a selection of SQLite, PostgreSQL, a separate audit database, append-only files, a log service, an authority epoch, or a production transaction/fencing mechanism.

## 5. Notification separation

IDN-AUDIT-03 and IDN-AUDIT-10 describe the security event and the notification obligation. They are distinct records with distinct state machines:

- The obligation is created as part of the protected transition's authoritative commit.
- Delivery happens after commit and may be retried independently.
- Delivery failure does not roll back an already committed transition.
- A delivery acknowledgement is not proof of identity, authorization or recovery.
- Audit records may refer to an obligation ID and delivery outcome; they must never contain the notification body or secrets.

The active-device notification policy is already owner-selected. Recipient snapshot, unavailable/revoked-device behavior, retry bounds, acknowledgement evidence and delivery channel are addressed in the separate notification-contract task; this packet does not select them.

## 6. Owner decisions required

| Decision | Options to choose | Current state |
|---|---|---|
| SECURITY retention | Explicit duration; legal-hold behavior; purge semantics | Not selected |
| AUTHORITY retention | Explicit duration; legal-hold behavior; purge semantics | Not selected |
| OPERATION retention | Explicit duration; whether payload-free receipts share this class | Not selected |
| DELIVERY retention | Explicit duration for obligation and delivery-attempt metadata | Not selected |
| Read roles | Owner only; Owner plus named security auditor; another explicitly scoped role | Not selected |
| Client/device access | No access; or narrowly scoped read-only view of safe status only | No client audit-store access selected |
| Support/provider access | Deny; or a separately approved, time-limited, redacted workflow | No access selected |
| Export | Disabled; Owner-triggered redacted export; or separately controlled export | Not selected |
| Legal hold/deletion | Who can place/release a hold; handling of expiry and deletion requests | Not selected |

**Recommended security baseline for owner review (not approved policy):** Mother Core is the only writer; audit records are append-only to application principals; Owner-only read; no Device/client/support/external-provider read; export disabled by default; any future export is Owner-initiated, redacted and separately audited. This is a recommendation, not an implemented access model or an owner decision.

No numeric retention period is proposed here. A duration cannot safely be inferred from the symbolic retention classes: it depends on the applicable legal regime, operational risk, privacy minimization and any legal-hold obligations.

## 7. Implementation boundary and blockers

- The current implementation has no complete durable identity-audit table/writer and no complete redaction allowlist enforcement.
- The fail-closed principle is fixed by the contract, but its storage/transaction implementation is not selected.
- Retention duration, read roles, export, legal hold and deletion semantics require owner decisions.
- Durable audit-store failure injection belongs after an audit boundary exists; injecting failure into a nonexistent writer would be artificial evidence.
- The separate authority/persistence decision remains required before selecting production atomicity or multi-instance behavior.
- Core Lite SQLite remains a dev/test harness only. This packet does not change that status.

## 8. Next independent proof gates

1. Owner resolves the decisions in §6.
2. A successor audit contract records the approved values without editing the pinned v0.1 contract.
3. A separate implementation task introduces an audit boundary only after the authority/persistence decision, with explicit fail-closed behavior and no secret-bearing fields.
4. Deterministic tests inject audit-store unavailable before commit and verify no protected state effect and no success receipt; tests also prove redaction with sentinel secrets.
5. A later integration test proves notification obligation and audit event commit atomically while delivery failure remains separate.

**Disposition:** OQ-041-005 remains PRINCIPLE_FIXED / IMPLEMENTATION_AND_OWNER_POLICY_OPEN. This packet closes ambiguity about the event catalogue and the decision list; it does not falsely mark audit implementation or owner policy complete.
