# GLAFIRA 041 — controlling residual status delta 013

**Snapshot:** 2026-12-17
**Governing issue:** #1114
**Owner decision:** Device rotation exception **Option A selected** (2026-12-17 23:29 UTC).
**Disposition:** GLAFIRA 041 remains **INCOMPLETE**. DeepSeek control review remains **NOT_PERFORMED**.

## 1. Device rotation — Option A selected

The Owner selected **A — strict fail-closed and new Device enrollment** for a Device whose old private key is lost, inaccessible or suspected compromised.

- No bypass of old-key proof, no Owner continuity-recovery exception, and no offline recovery credential.
- Revoke the old Device under the existing revoke proof contract: fresh Owner password, one-time, bound to Owner session, revoke action and exact Device ID, 60-second TTL.
- Enroll and approve a new Device identity with a new Device ID using the existing pairing/approval contract.
- No automatic transfer of sessions or grants; the new Device starts fresh.
- If the existing revoke proof cannot be satisfied, the old Device remains blocked. No support override or silent alias.

This selection affects only the lost/inaccessible/compromised-old-key exception. The accepted planned rotation path remains unchanged:

- Preserve stable Device ID.
- Require proof from both the currently trusted old key and the proposed new key.
- Enforce a 24-hour transition; the old key remains active until commit and the pending key cannot authenticate ordinary Device operations.
- At commit, replace the key/fingerprint for the same Device ID and revoke every Device session.
- Preserve eligible permissions; critical permissions remain ineffective until explicit Owner reapproval.
- Bind the transition to a unique operation ID and Device ID; replay resolves to the same transition.
- Failure/expiry before commit leaves the old key active and does not partially transfer grants.

**Still unresolved:** exact critical-vs-noncritical permission classification. Do not infer criticality from permission names. Do not revoke all grants as a substitute for the accepted preservation rule.

## 2. Step-up — accepted scope clarified

The Owner's previously accepted Step-up scope is:
- Recovery-key change.
- Revoke-all.
- Data export.
- Permission changes.

Accepted proof-factor set: password, biometrics or recovery key. Recovery additionally requires proof-of-possession; confirmation from an existing Device is used when available.

Risk model C remains selected. The merged per-action register draft #1097 is an inventory/proposal, not acceptance of every row. Exact per-action tier, factor selection, freshness window, TTL, target/session binding, replay/consumption and failure mapping remain pending Owner acceptance. No generic Step-up runtime is authorized by this delta.

## 3. Other accepted Owner policy and implementation boundaries

| Area | Accepted policy | Current implementation boundary / remaining gate |
|---|---|---|
| Audit | SECURITY 365 days; OPERATION 365 days; DELIVERY 90 days; AUTHORITY 7 years; Owner legal holds; Owner and granted read-only Security Auditor reads; Owner-only bounded redacted export | Core Lite slices #959/#964/#965/#966/#967/#970/#978/#983; production authorization, durable commit/storage and jurisdiction-specific legal validation remain open |
| Notifications | Immutable event-time recipient snapshot; authenticated Mother Core polling; bounded exponential full-jitter retry (1-minute initial ceiling, ×2, 6-hour maximum); seven-day expiry; delivery and application acknowledgement separate | Core Lite outbox/poll/ACK #932/#964/#979; production persistence, delivery and availability guarantees remain open |
| Session | Seven-day absolute session-family ceiling | Core Lite slice #925; production clock/persistence/authority semantics remain open |
| Policy revision | Stale authorization must fail at protected-operation commit | Core Lite slice #921; production authority/persistence and cross-instance enforcement remain open |
| Core Lite isolation | Loopback-only executable local boundary | #919/#922 close OQ-041-015 only for Core Lite |
| Bridge TLS | Filesystem/SQLite saga with audit intent/completion, idempotency, compensation, quarantine and reconciliation | #1058 Core Lite only; no production/distributed guarantee |
| Android TLS | OkHttp CertificatePinner with SPKI SHA-256 current and backup pins | Authenticated pin values, canonical production hostname and permitted no-build validation path remain absent |

## 4. Remaining 041 gates

1. Implement the accepted planned Device key-rotation lifecycle in Core Lite, preserving stable Device ID and eligible permissions, with old/new proof, 24-hour transition, session revocation at commit, idempotency, audit and failure-injection tests. The lost-old-key exception is Option A only.
2. Resolve and record the exact critical-vs-noncritical permission map before wiring Owner reapproval. Unknown permissions must not be silently treated as noncritical.
3. Complete Owner acceptance of the per-action Step-up register before implementing generic Step-up runtime.
4. Obtain authenticated current/backup Android SPKI pin material, canonical hostname and the approved no-build source-validation path before Android pinning.
5. Production authority, persistence/database, transaction model, epoch, fencing, multi-instance semantics and production Audit/Notification durability remain unselected. Do not choose PostgreSQL.
6. DeepSeek control review remains NOT_PERFORMED. The Owner-accepted alternate review is not DeepSeek approval.

## 5. Current disposition

- **041 remains INCOMPLETE.**
- Option A is selected; B/C/D are rejected for the lost-old-key exception.
- Planned rotation policy is accepted but runtime implementation is not complete.
- Critical-permission classification and per-action Step-up acceptance remain Owner gates.
- 047 and 042 remain paused. PR #899 remains Draft and untouched.
