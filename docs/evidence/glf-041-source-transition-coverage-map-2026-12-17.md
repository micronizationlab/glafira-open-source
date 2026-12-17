# GLAFIRA 041 — Audit and Notifications source-transition coverage map

**Snapshot:** 2026-12-17. This is a coverage index, not a production durability statement.

| Transition family | Audit evidence | Notification evidence | State |
|---|---|---|---|
| Owner bootstrap, password login, desktop login commit, logout | #966 — AUTHORITY/SECURITY events in the existing IdentityStore transaction | No additional notification source accepted | Merged |
| Owner recovery start and completion | #964 — AUTHORITY events, stable recovery correlation | #964 — event-time snapshot to trusted active Devices; replay does not duplicate | Merged |
| Device claim, approval, grant changes, revocation | #959 — SECURITY/AUTHORITY events in the existing transaction | No new notification source mapping accepted | Merged |
| Device session issue, renewal, self-revocation | #965 — SECURITY events in the existing transaction | No new notification source mapping accepted | Merged |
| Device notification poll and ACK | N/A — delivery receipt is not an Audit source event | #979 — authenticated Device-bound polling/ACK | Merged |
| Device revocation cleanup of existing obligations | #959 records Device revocation | #982 — marks only the revoked Device's existing obligations terminal; no redirection | Merged |
| Bridge TLS stage/activate/disable/retire | No runtime Audit integration | No notification source mapping accepted | Cross-resource protocol candidate documented in #988; runtime remains blocked |

## Shared helper and failure evidence

- #932 — Core Lite outbox with event-time recipients, full-jitter retries, seven-day expiry and separate delivery/ACK states.
- #937 — Audit append failure/rollback evidence.
- #961 — Notification snapshot failure/rollback evidence.
- #967 — Owner-managed Security Auditor access, bounded reads and Owner-only redacted export.
- #970 — Audit retention purge with legal holds; merged.
- #978 — Audit read/export access-journal failure injection; merged.
- #983 — pseudonymize exported event IDs to prevent embedded session-reference leakage; merged.
- #986 — current route-level Owner proof guard inventory; merged.
- #988 — Bridge TLS filesystem/Audit reconciliation candidate protocol; open.
- #989 — per-action generic step-up acceptance worksheet; open.

## Coverage boundaries

1. Existing IdentityStore event tables are not substitutes for AuditJournal rows or notification obligations.
2. Notifications are accepted as required sources for Owner recovery start/completion only; other event families are not silently promoted.
3. Device revocation cleanup applies to already-snapshotted obligations addressed to that Device; it does not create a new notification event or transfer obligations.
4. Bridge TLS operations mutate filesystem state outside the SQLite Audit transaction. No fail-closed atomic integration is claimed.
5. All evidence is Core Lite/test-harness evidence only; no production persistence, authority, fencing, multi-instance or durability guarantee follows.

## Remaining 041 gates

- Generic step-up per-action proof mapping remains unaccepted; #989 merged the exact missing Owner acceptance worksheet, without selecting any tier/factor/freshness/TTL/replay or critical-permission values.
- Device key rotation operation allowlist and authority/persistence/commit boundary unresolved.
- TLS current+backup SPKI pins and permitted Android source-validation path absent.
- Bridge TLS cross-resource intent/completion/reconciliation candidate documented in #988; runtime integration remains unresolved.
- Production authority/fencing/persistence remains unselected; PR #899 remains Draft.

041 remains incomplete. 047 and 042 remain paused.


## Desktop login handoff evidence

- #998 — source inventory of Owner Desktop login handoff failure paths; merged as documentation only. It does not authorize additional Audit event types.
- #1000 — checked Owner password failures and cooldown denials as SECURITY Audit events; active Core Lite implementation and test PR (successor to stale-base #995).


## Current evidence delta — after PRs #1002 and #1007–#1020

| Transition / contract family | Latest evidence | State and boundary |
|---|---|---|
| Owner failed-password/cooldown Audit | #1005 merged; test_identity_api.py covers same-transaction failure Audit and rollback on Audit append failure | Core Lite source transition covered |
| Device protected-write absolute expiry | #1009 merged; seven-day family deadline enforced at protected-write authorization | Core Lite only; production clock rollback resistance not proven |
| Audit legal-hold release and purge | #1013 merged documentation reconciliation after #958/#970 | Core Lite lifecycle evidence; no production retention guarantee |
| Step-up privileged action routes | #1014 merged source-grounded proof-gap register; #989 merged Owner acceptance worksheet | Action tiers/factors/freshness/TTL/replay and critical-permission mapping remain Owner-unaccepted |
| Device public-key rotation | #1015 merged source evidence | No rotation runtime; old-key exception, allowlist, critical grants and commit boundary remain open |
| Android TLS/SPKI | #1016 material readiness; #1017 Android dependency inventory; #1007 offline PEM/SPKI parser hardening | Authenticated current/backup SPKI pins and canonical hostname missing; no Android integration |
| Clock/deadline semantics | #1011 implementation inventory; #1018 candidate contract evidence | UTC wall-clock evidence only; production time authority/rollback/skew policy unselected |
| Bridge TLS filesystem/Audit | #994 candidate protocol; #1019 current-source reconciliation | Runtime saga integration and cross-resource failure/reconciliation remain open |
| Audit/Notifications failure injection | #1020 matrix reconciled with Audit/Outbox tests | Core Lite test coverage mapped; production guarantees not inferred |

### Supersession notes

- #988 closed unmerged; #994 is the merged documentation-only replacement.
- #989 is merged; it remains an acceptance worksheet, not accepted step-up policy.
- #1005 is the merged Owner authentication failure Audit implementation; #995/#1000 are stale/superseded attempts.
- PR #899 remains Draft. No active 041 implementation/evidence PR remains from this wave.

### Current 041 gates

1. Production authority, persistence, fencing and database remain unselected.
2. Android requires authenticated current/backup SPKI material, canonical hostname, provenance and a separately authorized source-validation path; no Android/Windows build was run.
3. Device key rotation still needs lost/compromised-old-key policy, transition allowlist, critical-grant classification and an approved commit boundary.
4. Generic step-up still needs Owner acceptance of every action's tier, proof, freshness, TTL, binding, replay and failure behavior.
5. Bridge TLS filesystem/Audit saga runtime and crash-reconciliation tests remain open.
6. Core Lite Audit/Notifications tests do not establish production durability or cross-resource atomicity.

041 remains incomplete. 047 and 042 remain paused.


## Current source-coverage delta — after PRs #1023–#1027

| Transition / contract family | Latest merged evidence | State and boundary |
|---|---|---|
| Device key rotation | #1015 source map; #1023 implementation-gate packet | No key-rotation runtime; transition allowlist, old-key exception, critical grants and commit boundary remain open |
| Bridge TLS filesystem/Audit | #1019 saga source reconciliation; #1024 boundary packet | No saga operation-ID/Audit phase runtime; filesystem and SQLite are separate resources |
| Owner authentication/recovery | #1026 current-source inventory; #1005 failed-auth integration; #964/#966 recovery and Owner lifecycle Audit | Existing event paths mapped; Desktop handoff failure event catalogue remains unaccepted |
| Notification recipient mapping | #1027 correction after #964/#979/#982 | Only recovery start/completion are accepted sources; exact Device recipient snapshot and poll/ACK; no redirection |
| Notification revocation | #1025 source reconciliation | Pending/delivered unacknowledged rows become revoked for exact Device; acknowledgement remains pending; terminal timing remains open only if new state/scheduler requested |
| Clock/deadline | #1011 inventory; #1018 candidate; #1028 pending inventory refresh | Persisted UTC deadlines remain wall-clock based; production time authority/rollback/skew policy unselected |

#1028 is the only active 041 PR in this update and must pass required-ci on its current head. PR #899 remains Draft. No other 041 PR is reported as open from this work wave.

041 remains incomplete. 047 and 042 remain paused.


#1028 is merged as documentation-only clock evidence; production time authority, rollback resistance and clock-skew policy remain open.
