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


## Desktop handoff source-coverage correction — after #998/#1005/#1026

- Successful Desktop handoff: \`owner.desktop_login.committed\` is appended in the same Core Lite SQLite transaction as the committed handoff state.
- Failed/expired/superseded/cancelled handoff cleanup: source inventory #998 identifies the state transitions; no dedicated failure Audit event catalogue is accepted or implemented.
- Owner failed password and cooldown denials: implemented by merged #1005 with same-transaction Audit and failure rollback tests.
- #995 and #1000 are closed unmerged attempts; #1005 is the merged implementation.

The distinction between arbitrary malformed requests and validated security-state cleanup remains mandatory. No event class, notification recipient or production transaction guarantee is inferred.


## Owner recovery concurrency correction — PR #903 merged

- **#903** implements first-accepted-ID-wins for one pending Owner recovery attempt in Core Lite.
- Same-ID retry is idempotent; a different ID receives HTTP 409 and cannot replace the pending ID or challenge.
- After process-epoch change, the same ID re-anchors the full 24-hour monotonic delay; a competing ID still conflicts.
- Deterministic competing-start tests prove one winner and one conflict under the current local SQLite transaction boundary.
- This closes the local Core Lite implementation gap only. It does not prove production multi-instance serialization, authority epochs or fencing.


## Current implementation status correction — policy revision and notifications

| Contract | Merged evidence | Current Core Lite result | Remaining boundary |
|---|---|---|---|
| Policy revision | #921 | Local revision state, authorization-state triggers, admission snapshot, apply-time commit revalidation, stale-operation quarantine and HTTP 409 POLICY_VERSION_MISMATCH | Production/cross-instance revision propagation, authority and fencing remain unselected |
| Recovery notification source | #964 and #1027 | Only Owner recovery started/completed accepted; event-time trusted-Device snapshot in same caller-owned SQLite transaction as source Audit | Android client poll/display/ACK consumer absent |
| Notification outbox | #932 and #961 | Immutable recipient snapshot, safe message allowlist, retry/expiry, snapshot failure rollback | Core Lite only; production durability not established |
| Notification polling and ACK | #979 | Authenticated Device-bound poll/ACK; delivery state distinct from application acknowledgement | Android caller/display path absent |
| Device revocation | #982 and #1025 | Existing obligations for exact revoked Device become revoked; no ACK fabrication or redirection | Production/multi-instance guarantee absent |

Current Android source tree has no notification-named source file and code search for notification polling/ACK under apps/android returns no matches. Therefore the server-side notification subsystem is not equivalent to end-to-end Android notification delivery.


## Audit source and lifecycle coverage correction — merged Core Lite evidence

| Audit capability | Merged PRs | Current result | Remaining boundary |
|---|---|---|---|
| Append-only writer / metadata policy | #931 | Caller-owned SQLite transaction, append-only guards, bounded allowlist/redaction | Core Lite only; production durability unselected |
| Append failure injection | #937 | Storage failure propagates; no event/success state persists; caller transaction rollback tested | Production store/backup failure model open |
| Owner / Security Auditor read and export | #967 | Owner + active read-only Auditor read; Owner-only bounded redacted export; access/export are audited | Not every route/source transition integrated |
| Access-journal failure | #978 | Reader/export fails closed if access Audit append cannot commit | Production access audit durability open |
| Export reference redaction | #983 | Opaque session references embedded in event IDs are hashed on export | Does not establish external tamper-proof anchoring |
| Legal-hold release and purge | #958/#970/#1013 | Owner-only idempotent release, active-hold matching, bounded purge, savepoint rollback and purge audit | Numeric retention defaults require jurisdiction/legal validation |
| Failure matrix | #1020 | Current Core Lite failure cases mapped to tests | Cross-resource/production failure model open |
| Selected identity transitions | #959/#964/#966/#1005 | Device authority, Owner recovery, Owner login/logout/bootstrap and failed Owner auth integrated | Desktop handoff validated cleanup and other unaccepted source families remain gaps |

The recorded retention defaults are SECURITY 365d, AUTHORITY 7y, OPERATION 365d, DELIVERY 90d; these remain proposed operational defaults pending legal/jurisdiction validation. No production durability or compliance claim.
