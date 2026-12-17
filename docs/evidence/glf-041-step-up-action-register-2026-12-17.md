# GLAFIRA 041 — Generic step-up action register

**Decision date:** 2026-12-17
**Governing Owner decision:** risk-tiered matrix (option C), recorded in PR #923.
**Status:** CANDIDATE ACTION REGISTER — exact tier assignments and proof requirements are proposed for review, not additional Owner-approved policy.
**Scope:** Documentation-only inventory of existing Mother Core identity and Bridge security actions. No generic step-up runtime is implemented.

## 1. Risk tier definitions

| Tier | Meaning | Candidate baseline |
|---|---|---|
| R0 — Read | Read-only inspection with no identity, permission or security mutation | Existing authenticated session and live read permission. No extra step-up by default. |
| R1 — Bounded | Reversible, low-impact lifecycle action | Existing authenticated session/device proof and narrow scope. No generic Owner step-up by default. |
| R2 — Sensitive | Trusted-device, permission, access or security-state mutation with bounded recovery | Fresh Owner step-up bound to session, action and exact target; one-time consumption. Per-action proof method and TTL still need acceptance. |
| R3 — Critical | Recovery root, identity root, trust root or high-impact irreversible mutation | Strongest action-specific Owner reauthentication/proof ceremony, explicit target binding and one-time consumption. Exact factor combination is not selected by this register. |

The tier is a risk classification, not a universal proof token. A route's existing independent proof protocol takes precedence where stated below.

## 2. Candidate action register

| Existing route / action | Proposed tier | Current proof / authorization evidence | Candidate step-up treatment and open proof |
|---|---|---|---|
| `GET /auth/setup/status`, `GET /auth/session` | R0 | Setup state or authenticated Owner session | Read-only; no additional proof. |
| `GET /devices`, `GET /devices/{device_id}/events` | R0 | Owner session and existing object authorization | Read-only; audit access rules apply to audit records, not ordinary device inventory. |
| `GET /devices/session`, `GET /bridge/v1/session`, `GET /bridge/tls/status` | R0 | Authenticated Device session or Owner session as enforced by route | Read-only; preserve live session/grant checks. |
| `POST /auth/login`, `POST /auth/login/commit`, `POST /auth/login/cancel` | R1 / separate authentication protocol | Password authentication and desktop handoff generation/commit | Not generic step-up. Must obey seven-day absolute session-family ceiling; login creates a new family. |
| `POST /auth/logout`, `POST /devices/session/logout` | R1 | Current session token | Self-revocation; no additional step-up. |
| `POST /devices/pairing`, `POST /devices/pairing/cancel` | R1 | Owner session; bounded pairing challenge | No extra proof for creating/cancelling a pending pairing. Trust is not granted until explicit approval. |
| `POST /bridge/v1/pairing/claim`, `POST /devices/claim` | R1 / separate device proof | Device public-key signature over the pairing challenge | Not Owner step-up. Claim creates a pending identity only; no trusted access before Owner approval. |
| `POST /devices/{device_id}/approve` | R2 candidate | Owner session; pending Device identity | Proposed fresh Owner step-up bound to exact Device ID. Proof method/TTL not yet assigned. Approval is a trust-boundary mutation. |
| `POST /devices/{device_id}/operations-write` | R2 candidate; R3 if classified critical | Owner session and current policy/grant checks | Proposed fresh Owner step-up bound to Device ID and exact grant transition. Criticality of this permission must be decided in the permission catalogue. |
| `POST /devices/{device_id}/projects-read` | R2 candidate | Owner session and current policy/grant checks | Proposed fresh Owner step-up for grant creation; revocation may remain R1 if it only narrows access. Confirm action split before implementation. |
| `POST /devices/{device_id}/revoke-proof` + `POST /devices/{device_id}/revoke` | R2 — existing scoped proof | Fresh Owner password verification; one-use proof bound to Owner session, `device.revoke` and exact Device ID; 60-second TTL | Existing accepted proof is retained for this action. Do not generalize its proof format or TTL to other actions. |
| `POST /auth/recovery-key/rotate` | R3 candidate | Current route requires password authentication | Proposed fresh Owner reauthentication and one-time action-bound proof. Exact handling of pending recovery and audit/notification consequences must be tested. |
| `POST /auth/sessions/recover` | R3 candidate / separate session-recovery operation | Fresh Owner password, recovery ID and attempt ID; idempotent recovery receipt | Keep its dedicated recovery contract; do not replace with generic step-up. Confirm whether an additional proof is necessary before changing behavior. |
| `POST /auth/recovery/start`, `/auth/recovery/challenge`, `/auth/recovery/complete` | R3 / separate recovery ceremony | Recovery key, 24-hour monotonic delay, and Ed25519 PoP from an active trusted Device when one exists | Explicitly excluded from generic step-up. Preserve the Owner-approved recovery protocol and its no-active-device branch. |
| `POST /bridge/tls/stage` | R2 candidate | Owner session and Bridge TLS lifecycle validation | Proposed fresh Owner step-up bound to certificate generation and target; exact proof TBD. |
| `POST /bridge/tls/activate`, `POST /bridge/tls/retire` | R3 candidate | Owner session and Bridge TLS lifecycle validation | Proposed strongest Owner proof bound to exact generation and transition; exact factor/TTL TBD. |
| `POST /bridge/tls/disable` | R2 candidate | Owner session and Bridge TLS lifecycle validation | Proposed fresh Owner step-up; prove no accidental weakening or silent re-enablement. |

Routes not shown as step-up candidates are not implicitly approved for privileged mutation. Any newly added privileged action must be entered in this register before it is exposed.

## 3. Permission criticality — unresolved classification

The current Device permission catalogue includes:

- `device:session:self`
- `device:operations:write`
- `device:projects:read`

The register does not silently declare either grant “critical.” Proposed starting point for owner review:

- `device:session:self`: baseline self-session scope; no grant escalation.
- `device:projects:read`: sensitive access grant; R2 candidate.
- `device:operations:write`: higher-impact mutation grant; R2 or R3 candidate depending on the actual operation catalogue and blast radius.

The final critical-permission set must be explicit and versioned. Device key rotation preserves noncritical grants and requires Owner reapproval for critical grants; that implementation cannot infer criticality from scope names alone.

## 4. Proof envelope requirements for any future generic step-up

For each accepted R2/R3 action, its action-specific contract must specify:

1. Stable action identifier and exact target object type/ID.
2. Initiating principal and required live grant.
3. Freshness requirement and proof factors.
4. Binding to the current Owner session and policy revision.
5. One-time consumption and replay/concurrency behavior.
6. TTL, expiry and behavior at the seven-day session-family ceiling.
7. Revocation behavior if the Owner session, Device or permission changes before commit.
8. Audit event class and redaction rules.
9. Notification obligation and exact recipient snapshot where required.
10. No-effect/no-receipt behavior on failed, stale or consumed proof.

A proof must not outlive its Owner session or authorize a different action/target. Commit-time policy revision validation from PR #921 remains mandatory. A generic proof must not become a substitute for the separate Owner recovery protocol.

## 5. Implementation sequence — no implementation authorized by this register

1. Confirm the route inventory against the current API surface whenever routes change.
2. Review the candidate R0–R3 assignments and explicitly identify critical permission grants.
3. Produce the final action-to-tier register with proof method, TTL and freshness for each R2/R3 action.
4. Keep existing `device.revoke` and Owner recovery protocols unchanged unless a separate Owner decision authorizes a change.
5. Only after the action register is accepted, create one independent implementation task for a specific action family; do not implement a universal framework first.
6. Prove stale session, expired absolute deadline, policy revision change, wrong target, replay, concurrent consumption, audit failure and notification obligation behavior as applicable.

## 6. Cross-cutting constraints and non-claims

- Seven-day absolute session expiry applies to Owner and Device session families; renewal cannot extend the family deadline.
- Current policy revision must be checked at commit; stale-policy actions have no effect and no success receipt.
- Audit and notification owner decisions in PR #923 apply to future action implementations; durable audit/outbox implementation remains open.
- No authority epoch, fencing, production database, production persistence or multi-instance transaction mechanism is selected.
- No generic step-up runtime, API, schema, migration, test, dependency or configuration is changed by this document.
- Android Ed25519 compatibility anomaly, Android/Windows build lanes, P0/P1/P2, CANDIDATE, GAP_CODE, branch protection, required-ci, RRS and Voice remain untouched.
- PR #899 remains Draft; 047 and 042 remain paused until 041 is complete.


## 7. Route inventory reconciliation — source evidence only

**Inspection source:** `apps/mother-core/src/glafira_core/identity_api.py` at main commit `e13c9101772c0f4178c74bd984133dc8c03a56b5`.
**Disposition:** The routes below were present in the inspected API source but were not individually represented in the candidate action table above. They are added as inventory evidence only. No risk tier, proof factor, freshness, TTL or critical-permission classification is inferred.

| Existing route(s) | Handler/action evidence | Register disposition |
|---|---|---|
| `GET /auth/client-id` | Returns Desktop client identity metadata | UNCLASSIFIED — verify exposure and whether it is security-sensitive before assigning a tier |
| `POST /auth/setup` | Initial Owner setup/bootstrap | UNCLASSIFIED — one-time bootstrap authority boundary; separate from ordinary login |
| `POST /devices/{device_id}/session/challenge`, `POST /bridge/v1/devices/{device_id}/session/challenge` | Issues a short-lived proof challenge to an Owner-approved Device | UNCLASSIFIED — part of dedicated Device proof protocol |
| `POST /devices/session`, `POST /bridge/v1/session` | Exchanges one-use Ed25519 proof for a short-lived Device token | UNCLASSIFIED — dedicated Device authentication protocol, not generic Owner step-up |
| `POST /devices/session/renew/challenge`, `POST /bridge/v1/session/renew/challenge` | Creates a renewal challenge bound to the presented Device token | UNCLASSIFIED — session renewal proof flow |
| `POST /devices/session/renew`, `POST /bridge/v1/session/renew` | Rotates a Device token after fresh key proof | UNCLASSIFIED — token renewal; preserve the absolute session-family deadline |
| `GET /devices/session`, `GET /bridge/v1/session` | Returns authenticated Device's own session metadata | UNCLASSIFIED — self-read route; preserve live session and grant checks |
| `POST /devices/session/logout`, `POST /bridge/v1/session/logout` | Revokes the presented Device session | UNCLASSIFIED — self-session revocation |
| `POST /internal/bridge/shutdown`, `GET /internal/bridge/shutdown/challenge` | Same-peer, nonce/proof-bound Desktop shutdown control | UNCLASSIFIED — separate local process-control protocol, not a generic Owner action |
| `GET /internal/bridge/challenge` | Proves Core process identity | UNCLASSIFIED — internal process identity route |
| `POST /auth/sessions/recover/status` | Reads a committed Owner session-recovery receipt | UNCLASSIFIED — remains part of the dedicated recovery receipt protocol |

### 7.1 Confirmed route families already represented

The inspected source also confirms the existing register's route families for Owner login/handoff, Owner recovery, pairing and claim, Device approval/grants/revocation, and Bridge TLS lifecycle. The existing `device.revoke` proof remains a dedicated 60-second action-bound proof; the Owner recovery routes remain a separate recovery ceremony.

### 7.2 Explicit non-decisions

- This inventory does not assign R0–R3 to the newly listed routes.
- It does not decide whether Device session proof is sufficient for any separate privileged action.
- It does not define additional step-up for bootstrap, login, session renewal, self-logout or Bridge shutdown.
- It does not infer criticality from route names or permission scope names.
- The candidate action register remains unaccepted as a final proof contract until the Owner explicitly accepts the per-action mapping and proof requirements.
