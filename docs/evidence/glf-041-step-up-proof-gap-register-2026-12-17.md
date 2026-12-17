# GLAFIRA 041 — source-grounded privileged-action proof gap register

**Inspection date:** 2026-12-17  
**Source baseline:** main `c843e03f292f15d522c9bebfc1c360e9c897f608`  
**Owner policy:** risk-matrix model C accepted in PR #923; the exact action-to-tier mapping and proof requirements remain unaccepted.  
**Status:** Evidence register only. No generic step-up policy, runtime, API or schema is approved by this document.

## 1. Purpose and method

This register reconciles the candidate action list in `glf-041-step-up-action-register-2026-12-17.md` with the current Core Lite route handlers and the IdentityStore / OperationJournal paths they invoke. A route's existence and current authentication check are recorded separately from proposed risk tiers. Any fact not directly visible in the inspected path is marked **UNKNOWN** rather than inferred.

The accepted risk matrix selects the decision model, not universal proof factors. Existing `device.revoke` proof and Owner recovery remain separate protocols.

## 2. Source-grounded action matrix

| Route/action | Initiating principal and target | Current authorization / proof | Session and policy binding evidence | Freshness, TTL, replay | Audit / notification evidence | Open decision |
|---|---|---|---|---|---|---|
| `POST /devices/{device_id}/approve` | Owner; exact `device_id` | `_require_owner_async`; calls `IdentityStore.approve_device`; only pending/non-revoked device is trusted | Active Owner session required. No action-specific proof or policy-revision argument is visible in handler/store call | **UNKNOWN** action-proof freshness/TTL/replay | Store transaction writes identity event and AuditJournal event | Per-action tier, fresh proof factor, one-time envelope, policy revision binding |
| `POST /devices/{device_id}/operations-write` | Owner; exact Device and boolean grant state | Owner session; `set_device_operations_write`; Device must be trusted | Active Owner session; target Device bound in method. No action-specific proof or explicit policy revision parameter visible | **UNKNOWN** | Grant event and AuditJournal append; a grant-state change invalidates active Device sessions | Whether enabling is R2/R3; whether disable/revocation may be a lower-risk separate action; criticality of `device:operations:write` |
| `POST /devices/{device_id}/projects-read` | Owner; exact Device and boolean grant state | Owner session; `set_device_shared_read`; Device must be trusted | Active Owner session; target Device bound in method. No action-specific proof or explicit policy revision parameter visible | **UNKNOWN** | Grant event and AuditJournal append; a grant-state change invalidates active Device sessions | Whether enabling and revoking require different tiers; final critical-permission classification |
| `POST /devices/{device_id}/revoke-proof` + `POST /devices/{device_id}/revoke` | Owner; exact Device | Fresh Owner password; opaque one-use proof bound to action `device.revoke`, Owner session hash and Device ID | Session/action/resource binding is explicit in stored proof lookup | 60-second expiry; consumed once under write transaction; replay/wrong target denied | Device revocation writes identity/session/grant events, AuditJournal and notification revocation handling | Existing narrow protocol is retained. Do not generalize its factor or TTL |
| `POST /auth/recovery-key/rotate` | Owner; recovery-key root | Route invokes the dedicated recovery-key rotation flow with Owner password verification | Active Owner session and password are visible; action-bound generic proof is not evidenced here | Generic proof freshness/TTL/replay **UNKNOWN** | Exact audit/notification coupling must be verified at the underlying method before implementation | Separate R3 action contract; whether an additional proof is required |
| `POST /auth/sessions/recover` and `/auth/sessions/recover/status` | Owner recovery ceremony; recovery/attempt identifiers | Dedicated password + recovery receipt protocol | Session recovery has its own identity and receipt binding | Idempotency is provided by the recovery receipt protocol; generic step-up envelope is not evidenced | Audit/notification dependencies must remain those of the recovery contract | Keep separate; do not replace with generic step-up |
| `POST /auth/recovery/start`, `/challenge`, `/complete` | Owner recovery ceremony; recovery challenge | Recovery key, delay and trusted-Device proof according to the accepted recovery contract | Separate ceremony, not a generic Owner action token | Existing recovery delay/proof rules remain separate | Audit/notification obligations are part of the recovery contract | No generic-step-up substitution |
| `POST /bridge/tls/stage` | Owner; bind host and staged certificate generation | Active Owner session; validates bind address and certificate/private-key material before staging | Owner session; generation and host are explicit inputs. No action-bound step-up proof is visible in handler | **UNKNOWN** | Handler does not itself demonstrate AuditJournal append; lower storage audit behavior requires separate inspection | R2/R3 classification, generation binding, proof factor, TTL, audit event |
| `POST /bridge/tls/activate` | Owner; exact generation, host and port | Active Owner session; requires listener readiness and matching configured certificate fingerprint before activation | Target generation and listener state are checked; action-bound proof/policy revision **UNKNOWN** | **UNKNOWN** | No direct AuditJournal append is visible in handler | R3 candidate; exact proof, commit and audit boundary |
| `POST /bridge/tls/disable` | Owner; local Bridge disable transition | Active Owner session; requires listener stopped and TLS settings absent | Target state is constrained; action-bound proof/policy revision **UNKNOWN** | **UNKNOWN** | No direct AuditJournal append is visible in handler | R2 candidate; proof and audit obligation |
| `POST /bridge/tls/retire` | Owner; exact inactive generation | Active Owner session; storage refuses invalid retirement | Generation bound; action-bound proof/policy revision **UNKNOWN** | **UNKNOWN** | No direct AuditJournal append is visible in handler | R3 candidate; proof and audit obligation |
| `POST /bridge/v1/operations` | Device; operation ID, aggregate and operation payload | Device bearer session plus live `device:operations:write` scope; OperationJournal checks grant, policy version and operation identity | Device and session IDs are carried into the journal; policy-version mismatch is rejected | Operation idempotency/replay rules are separate from Owner step-up | Operation/Audit/notification behavior belongs to operation pipeline; do not infer Owner step-up | Not an Owner step-up route. Keep Device operation authorization separate |

## 3. Confirmed implementation details

### 3.1 Device approval and grants

- `identity_api.py` routes for approval and grant changes call `_require_owner_async` before dispatch.
- `IdentityStore.approve_device` uses a write transaction, changes only a pending Device to trusted, writes an identity event and appends an AuditJournal event.
- The two grant methods use write transactions and bind the change to the exact Device ID. A changed grant writes its grant event and AuditJournal record. The current implementation invalidates active Device sessions on a grant-state change.
- The inspected method signatures do not accept an action-specific proof token or explicit policy revision. Do not interpret this observation as a decision that a fresh proof is unnecessary.

### 3.2 Existing Device revocation proof

- `issue_owner_action_proof` verifies the Owner password while retaining the active Owner session.
- The proof row is bound to the Owner session token hash, action `device.revoke` and exact Device ID.
- Expiry is 60 seconds. Issuing a replacement invalidates prior unconsumed proofs for the same session/action/resource.
- `revoke_device` consumes the proof under `BEGIN IMMEDIATE`, checks expiry and one-time consumption, then revokes the Device, its active sessions and active grants. It writes identity/Audit evidence and reconciles notification obligations.
- This is one existing action-specific protocol, not a generic R2/R3 template.

### 3.3 Device operation route is a different principal

The Bridge operation submission route authenticates a Device session and checks the live write grant before applying an operation. It passes Device ID and session ID to OperationJournal and enforces policy-version checks. This is Device authorization and must not be conflated with Owner step-up.

## 4. Required per-action Owner acceptance before generic implementation

For every privileged Owner action, the final register must explicitly set:

1. Stable action identifier, HTTP route and underlying operation.
2. Initiating principal, target object type and exact target binding.
3. Accepted risk tier and rationale.
4. Required live permission and whether grant/revocation are separate actions.
5. Proof factor(s), freshness definition and whether password reauthentication is required.
6. Binding to Owner session, action, target and current policy revision.
7. TTL, one-time consumption, concurrent use and replay behavior.
8. Interaction with session revocation and the seven-day absolute session-family ceiling.
9. Audit event class, redaction, transactional boundary and notification recipient snapshot.
10. Denial behavior and evidence of no state effect/no success receipt.

**UNKNOWN is not a default.** No generic step-up code may be introduced until the Owner accepts the complete action-to-tier and action-to-proof mapping.

## 5. Explicit non-decisions and boundaries

- No candidate tier assignment in the existing action register is upgraded to accepted policy by this memo.
- The critical permission set is unresolved. Scope names alone do not establish criticality.
- No proof factor, freshness interval or TTL is invented for Device approval, grant changes, recovery-key rotation or Bridge TLS actions.
- Existing `device.revoke` proof and Owner recovery ceremony remain separate.
- No authority epoch, fencing, production persistence, database or cross-resource commit mechanism is selected.
- Core Lite/SQLite evidence is not production durability or compliance assurance.
- No runtime, API, schema, migration, dependency, Android/Windows source/build, CI/workflow or protected-path change is made.
- PR #899 remains Draft. 047 and 042 remain paused.

## 6. Source index

- `apps/mother-core/src/glafira_core/identity_api.py`: approval/grant/revoke routes (approximately lines 1904–2058); Device session routes (2087–2204); Bridge TLS routes (2390–2565).
- `apps/mother-core/src/glafira_core/identity.py`: approval and grant transaction methods (3236 onward); Owner action proof (3389 onward); Device revocation (3538 onward).
- `apps/mother-core/src/glafira_core/operation_api.py`: Device Bridge operation submission and receipt routes (109 onward).
- `docs/evidence/glf-041-step-up-action-register-2026-12-17.md`: candidate actions and explicit unaccepted status.
- `docs/evidence/glf-041-step-up-risk-matrix-owner-decision-2026-12-17.md`: accepted matrix model and required action-register gate.
