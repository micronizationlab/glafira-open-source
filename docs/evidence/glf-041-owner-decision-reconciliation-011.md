# GLAFIRA 041 — Owner decision reconciliation delta 011

**Snapshot:** 2026-12-17
**Issue:** #1090
**Scope:** Reconcile accepted Owner policy packets with current merged Core Lite evidence.
**Disposition:** 041 remains **INCOMPLETE**. DeepSeek control review remains **NOT_PERFORMED**.

## 1. Accepted Owner policy — decisions are no longer pending

| Area | Accepted policy | What remains open |
|---|---|---|
| Audit OQ-041-005 | Retention defaults: SECURITY 365 days, AUTHORITY 7 years, OPERATION 365 days, DELIVERY 90 days; Owner-only legal hold; Owner and read-only Security Auditor roles; Owner-only bounded redacted export | Audit writer, durable commit/fail-closed behavior, retention/purge and legal-hold runtime, access/export implementation and failure-injection evidence. Production persistence/transaction mechanism remains unselected. |
| Notifications OQ-041-006 | Immutable recipient snapshot at source-event commit; authenticated Mother Core polling only; exponential backoff with full jitter (1-minute initial ceiling, ×2, 6-hour max); seven-day expiry; delivery and application acknowledgement are separate | Durable obligation/outbox, authenticated polling and acknowledgement endpoints, revocation/expiry reconciliation, restart/failure injection and commit boundary. No push/email provider. |
| Planned Device key rotation OQ-041-010 | Preserve Device ID; old-key and new-key proof; 24-hour transition; old key remains active until commit; revoke Device sessions at commit; preserve non-critical grants; critical grants require Owner reapproval | Lost/compromised-old-key exception; exact critical-permission mapping; transition allowlist; runtime state machine and atomic commit/authority boundary. Fail closed; no recovery bypass is inferred. |
| Step-up OQ-041-009 | Risk model C (risk-tiered matrix) selected | Per-action tier, factor, freshness, TTL, target/session binding, replay and failure semantics remain unaccepted. No generic step-up runtime. Existing Device revoke proof and Owner recovery ceremony remain separate. |
| Android TLS OQ-041-012 | OkHttp CertificatePinner; SPKI SHA-256; current plus backup pin; ordinary chain validation and hostname verification retained | Authenticated current/backup pin values, canonical production hostname, independent provenance, overlap/retirement details and an Owner-permitted source-validation path. No Android/Windows build is authorized by this task. |
| Session OQ-041-008 | Seven-day immutable session-family absolute ceiling; renewal cannot extend it; current 12-hour Owner / 15-minute Device TTLs remain distinct | Production authority/time/persistence semantics remain unselected. |
| Policy revision OQ-041-004 | Stale authorization must fail; revalidate at protected-operation commit | PR #921 implements the Core Lite harness slice only. Production persistence, authority and cross-instance enforcement remain open. |

The numeric audit retention periods are Owner-supplied project defaults, not a legal opinion. They require jurisdiction-specific legal validation before production use.

## 2. Merged implementation evidence — narrow boundaries

- **PR #921:** Core Lite schema-v22 monotonic policy revision and commit-time stale-operation guard. Does not prove production or multi-instance enforcement.
- **PR #925:** Core Lite seven-day session-family absolute-expiry enforcement. Does not select production clock, persistence or authority topology.
- **PR #919/#922:** OQ-041-015 CLOSED only for the Core Lite executable loopback-only network boundary. No production deployment or Android rollout claim.
- **PR #1058:** Core Lite filesystem/SQLite Bridge TLS saga with audit intent/completion, idempotency, compensation, quarantine, startup reconciliation and failure-injection tests. No production cross-resource atomicity, distributed crash consistency, fencing or authority guarantee.

## 3. Production decisions that remain unselected

1. Mother Core production authority topology, authority epoch and fencing.
2. Production persistence/database, transaction isolation and multi-instance semantics.
3. Cross-resource Audit/Bridge certificate commit and crash-recovery guarantees.
4. Durable Audit and Notification storage/commit coupling.
5. Backup/restore interaction with revoked identity (047 remains paused).
6. Local identity migration (042 remains paused).

Do not select PostgreSQL or infer a production database from Core Lite SQLite evidence.

## 4. Current blockers and work order

1. Continue the Desktop Tauri Store/Window State task in PR #1089; its exact lockfiles have been promoted, but the rebased PR's checks must pass.
2. Keep Android TLS source integration blocked until authenticated pins, canonical hostname and a permitted no-build validation path exist. PR #929 remains closed unmerged.
3. Keep Device key rotation fail-closed until the old-key loss/compromise path, critical-permission map and commit boundary are resolved.
4. Keep generic step-up runtime blocked until the per-action acceptance register is complete.
5. Implement Audit and Notifications only within an explicitly approved persistence/commit boundary; do not invent a production mechanism.

## 5. Controlling disposition

- **041: INCOMPLETE.**
- **DeepSeek control review: NOT_PERFORMED.**
- Owner accepted alternate review remains provisional and is not architectural approval.
- **047 and 042 remain paused.**
- PR #899 remains Draft and unauthorized to merge.
- This delta supersedes older statements that the policy choices in the table above are still awaiting Owner selection. It does not close the associated implementation or production gates.


## 6. Subsequent Owner decisions recorded after delta 011

### 6.1 Device rotation lost-old-key exception

On 2026-12-17 23:29 UTC the Owner selected **Option A — strict fail-closed and new Device enrollment**. Lost, inaccessible or suspected compromised old key cannot bypass old-key proof through continuity recovery or an offline credential. Revoke the old Device using the existing proof contract and enroll a new Device ID. No session or grant transfer. This does not change the accepted planned rotation path with old+new proof, 24-hour transition, stable Device ID, session revocation at commit, permission preservation and critical-grant Owner reapproval.

### 6.2 Step-up scope/factors

Previously accepted Step-up scope: recovery-key change, revoke-all, data export and permission changes. Accepted factor set: password, biometrics or recovery key; recovery additionally requires proof-of-possession and existing-Device confirmation when available. Risk model C remains selected. The exact per-action tier/factor/freshness/TTL/binding/replay/failure matrix in PR #1097 remains pending Owner acceptance.
