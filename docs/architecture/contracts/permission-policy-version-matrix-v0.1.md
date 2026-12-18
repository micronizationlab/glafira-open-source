# Permission / policy version matrix v0.1

**Status:** documentation-only policy contract matrix. No permission engine or enforcement mechanism is selected.

## Authority and binding

A permission decision is scoped to all of:
- Owner;
- Device;
- operation type;
- resource or scope;
- policy version.

A grant for one combination does not imply a grant for another. There is no implicit inheritance across owners, devices, operation types, resources, sessions or policy versions.

Mother Core is the sole authority for permission state and evaluation. Client caches are display-only. Core Lite is dev/test harness only; Bridge/API is transport only.

## Non-implication rules

- Device registration does not grant write permission.
- Pairing or QR scan does not grant permission.
- An active session does not grant permission.
- An authorized operation stage is not a durable permission.
- A cached client permission is not authoritative.
- A permission for one resource/scope cannot be widened by UI convenience or parent grouping.
- A model, agent, renderer or Bridge cannot grant or extend permission.

## Permission state matrix

| State | Meaning | Protected operation behavior | UI projection |
|---|---|---|---|
| not_granted | No applicable grant exists | Deny; request path may be offered | “Permission not granted.” |
| pending | Owner decision is pending | Deny until authoritative activation | “Waiting for approval.” |
| active | Exact scope is currently authorized | Allow only after current policy check and any required step-up | “Permission available.” |
| suspended | Grant is temporarily inactive | Deny affected operations | “Permission temporarily paused.” |
| revoked | Grant was withdrawn | Deny immediately; no silent restoration | “Permission removed.” |
| expired | Grant validity ended | Deny; require a new grant | “Permission expired.” |

## Policy version evaluation

- Every permission check is evaluated against the current policy version for the relevant scope.
- A policy version mismatch results in deny or explicit re-evaluation by Mother Core; a client must not assume compatibility.
- A refreshed policy does not automatically restore a previously revoked, suspended or expired grant.
- A permission revocation blocks corresponding operations and invalidates incompatible sessions where required by the accepted identity/session contract.
- Session invalidation and permission revocation are distinct states; do not collapse them into one “signed out” fact.
- Exact version comparison, persistence and concurrency mechanisms remain unselected.

## Step-up boundary

Where step-up is required, the proof is:
- single-use;
- bound to Owner, Session, action and resource;
- evaluated by Mother Core;
- not reusable as a general permission grant;
- not transferable to another session, action, resource or device.

A required or invalid step-up denies the protected operation. This document does not choose proof format, challenge storage, TTL, locking or cryptographic implementation.

## Failure classes

| Class | Expected disposition |
|---|---|
| PERMISSION_NOT_GRANTED | Deny; allow a new grant request where policy permits. |
| PERMISSION_PENDING | Deny while awaiting owner decision. |
| PERMISSION_SUSPENDED | Deny until owner-authorized restoration. |
| PERMISSION_REVOKED | Deny; require a new grant decision. |
| PERMISSION_EXPIRED | Deny; request a new grant. |
| POLICY_VERSION_MISMATCH | Deny or re-evaluate against current policy; never trust stale cache. |
| STEP_UP_REQUIRED | Deny until valid scoped proof is supplied. |
| STEP_UP_INVALID | Deny; require a new proof flow under the controlling contract. |

Other identity/session failures retain their GLAFIRA 041 taxonomy and are not redefined here.

## Client and audit presentation

Show permission scope and status in plain language. Do not expose credentials, open session tokens, raw challenges, private keys or private owner content. A stale cache must be visibly stale. A successful transport response does not imply permission activation or operation commit.

Audit should record bounded safe metadata: decision class, policy version reference, operation/scope reference and outcome. Exact audit schema, storage and retention remain UNKNOWN.

## Change boundary

No implementation mechanism, persistence, database, token, challenge, lock, crypto, audit storage, clock-safety, fencing or authority-epoch choice is made. No ADR or BLOCK_REGISTRY status changes. No code, dependencies, lockfiles, CI or workflows are changed.

## Rollback

Remove this single documentation file.