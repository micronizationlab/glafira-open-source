# GLAFIRA 041 — per-action generic step-up Owner acceptance worksheet

**Date:** 2026-12-17
**Owner model:** Risk model C selected.
**Status:** Evidence and acceptance worksheet only. No generic step-up contract is accepted by this document.

## 1. Current route evidence

The rows below reflect current `identity_api.py` guards, not recommendations about whether those guards are sufficient.

| Canonical candidate action | Route | Current source guard | Existing proof status |
|---|---|---|---|
| `device.approve` | `POST /devices/{device_id}/approve` | Active Owner session | No separate fresh proof in handler |
| `device.permission.operations_write.change` | `POST /devices/{device_id}/operations-write` | Active Owner session | No generic proof in handler |
| `device.permission.projects_read.change` | `POST /devices/{device_id}/projects-read` | Active Owner session | No generic proof in handler |
| `device.revoke.proof.issue` | `POST /devices/{device_id}/revoke-proof` | Owner session + password verification | Existing scoped proof issuance |
| `device.revoke` | `POST /devices/{device_id}/revoke` | Owner session + scoped proof | Existing single-purpose 60-second proof |
| `owner.recovery_key.rotate` | `POST /auth/recovery-key/rotate` | Owner session + password reauthentication | Existing recovery-key ceremony; separate from generic step-up |
| `bridge.tls.stage` | `POST /bridge/tls/stage` | Owner session + input validation | No separate action-bound proof in handler |
| `bridge.tls.activate` | `POST /bridge/tls/activate` | Owner session + listener/staged-generation checks | Operational checks are not proof factors |
| `bridge.tls.disable` | `POST /bridge/tls/disable` | Owner session + listener-stopped check | No separate action-bound proof in handler |
| `bridge.tls.retire` | `POST /bridge/tls/retire` | Owner session + inactive-generation check | No separate action-bound proof in handler |

## 2. Required Owner acceptance fields

For every action above, the eventual accepted register must explicitly specify:

1. **Risk tier under model C:** exact tier and rationale.
2. **Proof factor(s):** exact factor type(s); do not equate an active Owner session with fresh proof.
3. **Freshness:** how recent the proof must be, measured from a defined event.
4. **Proof TTL:** exact validity interval.
5. **Binding:** action ID, target object, Owner session, and any permission/version context bound into the proof.
6. **Replay:** single-use semantics, nonce/consumption point and duplicate request behavior.
7. **Critical permission:** whether the action changes a permission classified as critical; the classification itself must be explicitly accepted.
8. **Failure behavior:** invalid, stale, replayed, missing or mismatched proof must cause no state change and no success receipt.
9. **Recovery interaction:** whether an action uses the existing Owner recovery ceremony or is prohibited during recovery.

No default values are inferred for these fields.

## 3. Existing proof contracts that remain separate

- `device.revoke`: current scoped proof is issued after password verification, is bound to the Device revocation operation and expires after 60 seconds. It must not be generalized or silently replaced.
- `owner.recovery_key.rotate`: current handler uses Owner password reauthentication and the recovery-key ceremony. It is not evidence of a generic step-up framework.
- Owner session authentication: establishes an authenticated Owner session; it is not automatically fresh proof.
- Listener readiness, certificate validation and generation-state checks: operational preconditions, not authentication factors.

## 4. Decision ledger

| Action | Tier | Factor(s) | Freshness | TTL | Binding/replay | Critical permission? | Status |
|---|---|---|---|---|---|---|---|
| `device.approve` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `device.permission.operations_write.change` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `device.permission.projects_read.change` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `device.revoke` | Existing scoped contract; not a generic tier assignment | Existing password proof | Existing issue-time check | 60 seconds | Existing scoped/single-purpose behavior | UNDECIDED | Preserve existing contract |
| `owner.recovery_key.rotate` | UNDECIDED | Existing password reauthentication; additional generic proof UNDECIDED | UNDECIDED | UNDECIDED | Existing recovery ceremony | UNDECIDED | Preserve ceremony pending decision |
| `bridge.tls.stage` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `bridge.tls.activate` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `bridge.tls.disable` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |
| `bridge.tls.retire` | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | UNDECIDED | Owner acceptance required |

## 5. Safe implementation order after acceptance

1. Freeze the action IDs and exact per-action proof requirements.
2. Define one proof record shape and one-time consumption semantics only after the factors and binding fields are accepted.
3. Implement the generic verifier as a separate Core Lite task, with no route migration yet.
4. Migrate one action family per independent PR, preserving existing Device revoke and Owner recovery behavior.
5. Add per-route no-effect tests for missing, wrong-action, wrong-target, expired, replayed and cross-session proofs.
6. Migrate remaining routes only after each independent task has green required checks.

## 6. Explicit non-decisions

- No R0–R3 assignment is made.
- No proof factor, freshness window, TTL, replay policy or critical permission classification is selected.
- No generic runtime, middleware, schema or route changes are made.
- The Device revoke 60-second proof and Owner recovery ceremony remain separate.
- No authority, fencing, PostgreSQL or production persistence choice is made.
- Android/Windows builds and protected paths remain untouched. PR #899 remains Draft; 047 and 042 remain paused.


## 7. Source-grounded proof-gap reconciliation — after PR #1014

**Source baseline:** main `3ae440f89e7c1415d528d82f65301dc1ac1ff981`. PR #1014's route-grounded gap register is merged. This section makes the remaining acceptance work explicit; it does not change the decision ledger.

| Action | Current source facts | Owner decision still required |
|---|---|---|
| `device.approve` | Active Owner session; exact Device ID; IdentityStore promotes pending Device and appends identity/Audit evidence | Tier, fresh factor, freshness, TTL, one-time/replay, policy revision binding |
| `device.permission.operations_write.change` | Active Owner session; exact Device ID and enabled flag; grant event/Audit append; changed grant invalidates active Device sessions | Enable vs revoke tier; whether permission is critical; proof factor/freshness/TTL |
| `device.permission.projects_read.change` | Active Owner session; exact Device ID and enabled flag; grant event/Audit append; changed grant invalidates active Device sessions | Grant vs revoke tier; whether permission is critical; proof factor/freshness/TTL |
| `device.revoke` | Existing Owner password verification and one-use proof bound to Owner session, action and Device ID; 60-second expiry | Preserve existing protocol; do not generalize its 60-second TTL |
| `owner.recovery_key.rotate` | Active Owner session and password reauthentication in its dedicated recovery-key flow | Whether additional action-bound proof is required; do not replace the recovery ceremony |
| `bridge.tls.stage` | Active Owner session; bind-host and certificate/private-key validation; exact staged generation returned | Tier, proof factor/freshness/TTL, audit event and generation binding |
| `bridge.tls.activate` | Active Owner session; exact generation, host/port, listener readiness and certificate fingerprint checks | Tier, proof factor/freshness/TTL, policy revision and commit binding |
| `bridge.tls.disable` | Active Owner session; listener must already be stopped and TLS paths unset | Tier, proof factor/freshness/TTL and audit obligation |
| `bridge.tls.retire` | Active Owner session; exact generation passed to inactive-generation retirement | Tier, proof factor/freshness/TTL and audit obligation |

### 7.1 Principal separation and policy binding

- `POST /bridge/v1/operations` is a Device-principal operation route. It checks a Device bearer session and live write scope, passes Device/session identity into OperationJournal and rejects policy-version mismatch. It is not an Owner step-up route.
- The current Owner action handlers inspected by #1014 do not expose a common action-proof envelope or explicit policy-revision argument. This is a source observation, not approval to leave the routes unchanged.
- Existing `device.revoke` proof is bound to session/action/resource and consumed under a write transaction. Owner recovery remains a separate ceremony.
- Listener readiness, certificate validity and inactive-generation checks are operational preconditions, not proof factors.

### 7.2 Decision discipline

Every undecided field in section 4 remains UNDECIDED. In particular, do not infer that `device:operations:write` is critical or that `device:projects:read` is noncritical from their names. No R0–R3 tier, proof factor, freshness window, TTL, replay rule or critical-permission classification is accepted by this appendix.

**Implementation gate:** no generic step-up runtime or route migration until the Owner explicitly accepts the complete action-to-tier and action-to-proof mapping. No authority, fencing, database, production persistence, Android/Windows source/build or protected path is changed.
