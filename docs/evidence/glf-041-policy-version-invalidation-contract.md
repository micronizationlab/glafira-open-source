# GLAFIRA 041 — policy revision invalidation contract

**Governing issue:** #906  
**Controlling contract:** identity-transition-contract-suite-v0.1.md pinned at bf36c1ff1a5a481897d59924e1a5f935d65fec9e  
**Status:** Required authorization semantics are explicit; revision representation, persistence, propagation and commit mechanism remain unselected.

## 1. Purpose

The identity transition contract requires every protected transition and operation to be evaluated against the current Mother Core policy version. A cached session scope, client claim or authorization result must not preserve access after a policy revision changes.

The current implementation has useful live-grant checks, but no persisted policy revision field or consistent policy-revision comparison at session, grant and operation commit boundaries. Those existing grant checks are not equivalent to a complete policy-version mechanism.

This document is a successor design note only. It does not modify the pinned v0.1 contract and does not select a production database, persistence layer, authority epoch, fencing mechanism or transaction guarantee.

## 2. Normative semantics

1. **Mother Core owns the current policy revision.** Clients cannot supply, advance, restore or assert a policy revision.
2. **Every authorization decision is revision-bound.** The revision under which a decision was evaluated must be identifiable when the protected operation is committed.
3. **A revision change invalidates stale authorization.** Any cached permission, scope, session claim or preflight authorization derived from an older revision is insufficient by itself.
4. **Commit-time revalidation is mandatory.** Mother Core re-evaluates current Owner, Device, Session, Permission, resource/scope and policy revision at the operation's authoritative commit boundary.
5. **Explicit mismatch result.** A stale revision yields POLICY_VERSION_MISMATCH. The protected effect is not applied and no success receipt is issued.
6. **No silent downgrade or retry under old authority.** A client may fetch current state and submit a new operation under current authorization, but cannot replay an old authorization result as current.
7. **Revocation remains immediate.** A revoked grant, Device, Session or Owner state denies access even if a policy revision has not changed.
8. **No client-side authority.** Offline caches, Bridge messages, local queues and model/agent assertions cannot preserve a stale grant.

## 3. Revision-changing events

The successor contract must treat at least the following changes as authorization-relevant:

| Change class | Required invalidation effect |
|---|---|
| Permission/grant created, narrowed, revoked or expired | Invalidate cached decisions that depend on the affected grant/scope |
| Device trusted, suspended, restored, compromised or revoked | Invalidate authorization derived from the prior Device state |
| Owner locked, compromised, recovered or credentials/security posture changed | Invalidate affected Owner/Device/Session authorization |
| Session revoked, replaced or materially re-bound | Invalidate decisions bound to the old Session |
| Policy evaluator/rule set changed by a release or configuration update | Invalidate every cached decision derived from the prior policy |
| Resource ownership/scope classification changed | Invalidate decisions derived from the prior resource policy |
| Step-up requirement or evidence policy changed | Invalidate proofs/decisions evaluated under the previous requirement |

The exact dependency graph and whether each event increments a global revision, a scoped revision, or a revision vector are not selected here. The successor contract must state the required invalidation coverage without assuming a storage representation.

## 4. Existing implementation evidence (not full policy-version enforcement)

- identity.py: device-session issuance snapshots server-granted scopes from current device grants.
- identity.py: device-session renewal filters existing scopes against live operation-write and shared-read grants; it does not widen scopes.
- identity.py: device_session_has_scope_in_connection checks the stored session scope and current live grant.
- identity.py: owner grant changes invalidate active device sessions and append a narrow grant event.
- operations.py: OperationJournal.record checks a live device-write grant before admitting a protected operation.
- operations.py: OperationJournal.apply checks the live grant again inside the operation write transaction before applying the domain handler.

These controls correctly make ordinary grant revocation visible to the current local harness. However, the inspected identity, operation and database files do not expose a persisted policy_revision field or a consistent comparison of the decision revision with the current policy revision. A software policy-rule change that leaves the current grant rows unchanged is not represented by those live-grant checks.

No claim is made that the local SQLite transaction is a production commit/fencing guarantee.

## 5. Required operation envelope and failure semantics

A successor contract must define a policy revision binding for each protected operation. At minimum the authoritative decision must be able to establish:

- the current policy revision at admission;
- the revision under which any preflight authorization was evaluated;
- the current revision at commit;
- the Owner, Device, Session, Permission, resource and scope references checked at commit;
- whether the revision remained compatible through the commit boundary.

If the relevant revision changed between authorization and commit:
- return POLICY_VERSION_MISMATCH;
- do not invoke the domain effect handler;
- do not create an applied/committed success receipt;
- preserve an idempotent, privacy-safe denial record only if the final audit contract authorizes it;
- require a fresh authorization under the current revision before a new operation can be admitted.

A denied stale operation must not be silently re-labelled as a success or transparently re-authorized using the old client payload.

## 6. Cache and session behavior

- Session claims are not permanent grants. A session must not preserve a scope after the current policy no longer permits it.
- Device session renewal must not widen scope based on client assertions.
- A policy revision change invalidates cached authorization results even if the device's key and token remain cryptographically valid.
- Re-authentication alone does not restore a revoked Permission or Device.
- A new policy revision does not resurrect revoked grants, sessions, devices, recovery attempts or consumed proofs.
- Any cache invalidation propagation mechanism must fail safe when the current revision cannot be established.

The exact choice between eager session revocation, lazy commit-time mismatch, cache epoch invalidation or a combination is not selected.

## 7. Unresolved mechanism decisions

| Decision | Candidate design space | Status |
|---|---|---|
| Revision representation | Monotonic integer, opaque random generation ID, content digest, scoped revision vector | Not selected |
| Revision scope | Global Mother Core policy; Owner scope; resource/grant scope; composed vector | Not selected |
| Persistence | Existing metadata facility in Core Lite; a future production store; another owner-approved mechanism | Not selected |
| Change propagation | Eager invalidation, commit-time compare, bounded cache epoch, or combination | Not selected |
| Atomicity | Exact relation between revision read, authorization check, effect and receipt | Not selected |
| Multi-instance safety | Shared revision visibility and concurrent policy changes | Separate authority/persistence decision; no fencing choice |
| Rollback/recovery | How policy revisions remain monotonic across restore/rollback | Separate owner decision; do not infer backup authority |

No database is selected. PostgreSQL is not selected. SQLite remains a candidate only for the existing Core Lite dev/test harness. No authority epoch, fencing token, lease or production transaction guarantee is chosen.

## 8. Required proof gates for implementation

1. Stale revision at request admission is denied.
2. Revision changes after admission but before commit prevent the domain handler from running.
3. A denied stale operation has no effect and no success receipt.
4. A grant revoke remains effective even if the client presents a still-valid token and old scope claim.
5. A Device/Owner/Session state change invalidates the appropriate cached decisions.
6. A policy evaluator revision change invalidates prior decisions even where grant rows are unchanged.
7. Concurrent policy change and operation commit produce one deterministic outcome under the eventual owner-approved transaction model.
8. A restart/restore cannot roll the current policy revision backward or silently revive an old authorization.
9. Failure to read the current revision fails closed for protected operations.
10. Audit records contain only approved opaque references and bounded result classes; no secrets or payloads.

Tests 1–6 can be implemented in the Core Lite harness once the revision semantics and test boundary are approved. Tests 7–8 require the separate persistence/authority decision. This packet does not add artificial runtime hooks or claim any test has already passed.

## 9. Disposition

OQ-041-004 remains OPEN_IMPLEMENTATION_GAP. The normative behavior and proof matrix are now explicit. The revision representation, persistence, invalidation propagation and commit mechanism remain unselected and require a separate implementation task after the owner has accepted the successor contract. This is not a DeepSeek architecture approval.
