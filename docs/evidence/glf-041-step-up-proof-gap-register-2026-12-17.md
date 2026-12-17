# GLAFIRA 041 — step-up proof gap register

**Status:** Evidence reconciliation only. Candidate classifications remain unapproved.  
**OQ:** 041-009 generic step-up.  
**Source of policy:** Owner-selected risk matrix C in merged PR #923.

## 1. Purpose and method

This register reconciles the existing candidate action register with the current Core Lite route surface. It records what the source proves and what it does not prove. It does not approve R0–R3 assignments, choose proof factors, define freshness/TTL, or authorize a generic runtime.

Source review is limited to `identity_api.py`, `operation_api.py`, the current candidate action register, and the Owner decision packets. Only routes verified in those sources are listed.

## 2. Existing distinct protocols — preserve unchanged

| Action | Verified current proof boundary | Required treatment |
|---|---|---|
| `POST /devices/{device_id}/revoke-proof` + `POST /devices/{device_id}/revoke` | Existing Owner password verification; one-use proof bound to Owner session, action `device.revoke`, exact Device ID; 60-second TTL | Preserve as an action-specific protocol. Do not reuse its token format or TTL as a generic default. |
| `POST /auth/recovery/start`, `/challenge`, `/complete` | Separate recovery ceremony: recovery key, 24-hour delay and active-device Ed25519 PoP where an active trusted device exists | Exclude from generic step-up. No recovery bypass or substitution. |
| `POST /auth/sessions/recover` | Dedicated recovery ID/attempt ID and idempotent recovery receipt | Preserve separate contract; whether additional proof is needed remains explicitly unresolved. |

## 3. Candidate privileged actions — proof gaps

The following rows are candidates only. “Unknown” means the reviewed source does not establish a value; it must not be filled by implementation inference.

| Route/action | Existing authorization evidence | Missing per-action acceptance |
|---|---|---|
| `POST /devices/{device_id}/approve` | Owner session; pending Device identity | Tier; fresh proof factor; TTL; one-use consumption; policy-revision binding; audit/outbox failure behavior |
| `POST /devices/{device_id}/operations-write` | Owner session and current policy/grant checks | Whether critical; exact tier; proof factor/freshness/TTL; target binding; reapproval behavior |
| `POST /devices/{device_id}/projects-read` | Owner session and current policy/grant checks | Whether critical; exact tier; proof factor/freshness/TTL; whether grant revocation is a distinct lower-risk action |
| `POST /auth/recovery-key/rotate` | Password-authenticated route | Whether password is sufficient; whether extra proof is required; exact target binding, freshness, TTL, replay and recovery-pending interaction |
| `POST /bridge/tls/stage` | Owner session and TLS lifecycle validation | Tier; fresh proof; binding to certificate generation; TTL and one-use semantics |
| `POST /bridge/tls/activate`, `/retire` | Owner session and TLS lifecycle validation | Tier; proof factors; exact generation/transition binding; freshness, TTL and replay rules |
| `POST /bridge/tls/disable` | Owner session and TLS lifecycle validation | Tier; proof factors; anti-downgrade and no-silent-reenable behavior |

The R2/R3 labels in the source candidate register remain proposals, not accepted classifications. The final critical permission set must be explicit and versioned; scope names alone do not establish criticality.

## 4. Common proof-envelope fields still required

Before any generic step-up runtime, each accepted action needs an explicit value or an explicit “not applicable” disposition for:

1. Stable action ID and exact target type/ID.
2. Principal and live authorization/grant requirement.
3. Proof factor(s), freshness rule and verification method.
4. Binding to Owner session and policy revision.
5. One-time consumption, replay and concurrent-use behavior.
6. TTL and interaction with seven-day absolute session expiry.
7. Revocation/change behavior between proof issuance and commit.
8. Audit event class, allowed metadata and redaction.
9. Notification obligation and recipient snapshot, if required.
10. Failed/stale/consumed proof no-effect and no-success-receipt behavior.

## 5. Required next decisions to close OQ-041-009

- Accept or revise each candidate action's risk tier individually.
- Explicitly identify critical permission grants, including whether `device:operations:write` is critical and whether `device:projects:read` is critical.
- Assign proof factor(s), freshness and TTL for each accepted R2/R3 action.
- Define target/session/policy-revision binding and one-time consumption semantics.
- Decide action-specific audit and notification consequences.
- Keep existing `device.revoke` and Owner recovery ceremonies separate unless a new Owner decision changes them.

## 6. Non-claims and boundaries

- Owner-selected matrix C is acknowledged; this document does not invent action-level policy.
- No generic step-up runtime, API, schema, migration, dependency or configuration is implemented.
- No authority epoch, fencing, production persistence or database is selected.
- Core Lite remains a dev/test harness only.
- Device key rotation remains blocked by the separate authority/persistence/commit contract; this register does not unblock it.
- TLS pinning implementation remains a separate Android source task; no Android/Windows build or protected anomaly is touched.
- PR #899 remains Draft; 047 and 042 remain paused.
- No protected boundary, CI/workflow or branch protection change is made.
