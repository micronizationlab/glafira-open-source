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
| Bridge TLS filesystem/Audit | #994 candidate protocol; #1019 current-source reconciliation; #1058 merged Core Lite saga | PR #1058 adds Audit intent/completion, idempotency, compare-before-write compensation, retirement quarantine, startup reconciliation and failure-injection tests; Core Lite only, no production guarantees |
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
5. Bridge TLS Core Lite saga runtime and crash-reconciliation tests are implemented as a candidate in PR #1053; merge/CI remain pending. Production guarantees remain open.
6. Core Lite Audit/Notifications tests do not establish production durability or cross-resource atomicity.

041 remains incomplete. 047 and 042 remain paused.


## Desktop handoff source-coverage correction — after #998/#1005/#1026

- Successful Desktop handoff: `owner.desktop_login.committed` is appended in the same Core Lite SQLite transaction as the committed handoff state.
- Failed/expired/superseded/cancelled handoff cleanup: source inventory #998 identifies the state transitions; no dedicated failure Audit event catalogue is accepted or implemented.
- Owner failed password and cooldown denials: implemented by merged #1005 with same-transaction Audit and failure rollback tests.
- #995 and #1000 are closed unmerged attempts; #1005 is the merged implementation.

The distinction between arbitrary malformed requests and validated security-state cleanup remains mandatory. No event class, notification recipient or production transaction guarantee is inferred.


## Current evidence delta — after PR #1058 merge (2026-12-17)

| Transition / contract family | Latest evidence | State and boundary |
|---|---|---|
| Bridge TLS filesystem/Audit saga | #1058 merged at `7e568db7c2001128f5cc03c2294b59dec41bd6dd` | Core Lite filesystem/SQLite implementation with idempotency, audit intent/completion, compensation, quarantine, startup reconciliation and failure-injection tests; no production/distributed guarantee |
| Desktop dependency lock baseline | #1038 merged | Exact Desktop package-lock.json and Cargo.lock are in main |
| Desktop Rust toolchain | #1046 merged | Rust 1.100.1 baseline; no plugin permission change |
| Desktop Store/Window State | #1069 open | Tauri Store/Window State and updater pins implemented; Fast CI/Soft CI passed at recorded head, exact-head lockfile promotion still pending |
| Rust/Wasm plugin runtime | #1067 open | Standalone Wasmtime host candidate; no Mother Core or Tauri linkage; no production plugin catalog yet |

### Current supersession and remaining gates

- The earlier row describing #1053 as an unmerged candidate is historical; #1058 is the merged successor.
- The Core Lite non-loopback TLS discrepancy from #910 was already closed for the executable network boundary by PR #919/#922; #1058 adds a separate Core Lite filesystem/Audit saga.
- Authenticated Android current/backup SPKI pins and canonical hostname remain absent.
- Device key-rotation exception/allowlist/critical grants/commit boundary remain Owner decisions.
- Generic step-up per-action tier/factor/freshness/TTL/binding/replay/failure acceptance remains Owner-unaccepted.
- Audit retention/access/export/legal-hold/deletion values and recovery notification delivery semantics remain Owner decisions.
- Production authority, persistence, fencing, epochs and database remain unselected. DeepSeek review remains NOT_PERFORMED.

041 remains INCOMPLETE. 047 and 042 remain paused.


## Core Lite executable isolation — current closure evidence

| Evidence | State | Exact closure boundary |
|---|---|---|
| PR #919 merged at `f2fd6546bd846c2e00bba0e80f7f3780662074b8`; PR #922 companion evidence | **CLOSED** for OQ-041-015 | Local profile only; `GLAFIRA_CORE_HOST=127.0.0.1`; legacy Bridge host/port/TLS environment settings disabled; one loopback control socket; no second non-loopback Bridge socket/TLS server |
| Tests in `apps/mother-core/tests/test_bridge_transport.py` | Merged regression evidence | Non-loopback/TLS env ignored, port-only cannot enable listener, entrypoint binds only loopback |
| Production deployment / Android end-to-end | **NOT PROVEN** | No inference about production network isolation, SPKI trust, server authority or rollout |

This supersedes the earlier statement that the Core Lite non-loopback discrepancy remained open. 041 remains INCOMPLETE for the other unresolved gates.


## 2026-12-17 controlling Owner-decision and implementation delta — Issue #1090

| Transition / contract family | Current evidence | State and boundary |
|---|---|---|
| Audit retention/access/legal hold/export | #967/#970/#978/#983; Core Lite retention defaults SECURITY 365d, OPERATION 365d, DELIVERY 90d, AUTHORITY 7y; Owner legal-hold authority; Owner + granted Security Auditor reads; Owner-only redacted export | Core Lite implementation evidence; production storage/durability/legal compliance not inferred |
| Recovery notifications | #932 outbox, #964 immutable event-time recipient snapshot, #979 authenticated Device polling/ACK; bounded exponential full-jitter retry and seven-day expiry | Core Lite only; delivery and acknowledgement remain distinct |
| Recovery concurrent starts/failure | #903 distinct ID conflicts; #907 failure injection | Core Lite behavior; no cross-instance fencing claim |
| Session absolute expiry | #925 seven-day absolute session-family deadline | Core Lite protected-write enforcement; production clock authority/rollback guarantee open |
| Policy revision | #921 commit-time protected-write revision check | Core Lite only; production persistence/authority not selected |
| Device public-key rotation | #915 source assessment; Issue #1090 records accepted plan (stable Device ID, old+new proof, 24h transition, session revoke at commit, critical grant Owner reapproval) | No rotation runtime; critical-grant classification and tests remain open; lost/compromised old key fails closed |
| Generic step-up | #989 acceptance worksheet; Owner selected risk model C | Per-action mapping remains unaccepted; no generic runtime |
| Android TLS | #911/#1016/#1017 evidence; Owner accepted OkHttp CertificatePinner + SPKI SHA-256 current/backup direction | Actual authenticated pins, canonical hostname and permitted no-build validation path absent |
| Core Lite network isolation | #919/#922 | OQ-041-015 closed only for executable loopback-only local boundary |
| Bridge TLS lifecycle | #1058 | Core Lite filesystem/SQLite saga only; production/distributed guarantees open |

**041 remains INCOMPLETE.** DeepSeek control review remains NOT_PERFORMED. 047 and 042 remain paused.


## 2026-12-17 controlling Device rotation and Step-up decision delta 013

| Contract | Owner decision | Current implementation status |
|---|---|---|
| Planned Device key rotation | Stable Device ID; old+new key proof; 24-hour transition; old key active until commit; revoke all Device sessions at commit; preserve eligible permissions; critical permissions require Owner reapproval | Runtime not yet implemented; exact critical-vs-noncritical grant map still required |
| Lost/inaccessible/compromised old Device key | **Option A selected:** strict fail-closed; revoke old Device using existing Owner proof and enroll new Device ID; no bypass, continuity exception, offline credential, session or grant transfer | No exception runtime; existing revoke and enrollment contracts are reused |
| Step-up | Scope: recovery-key change, revoke-all, data export, permission changes. Factors: password, biometrics or recovery key; recovery also requires proof-of-possession and existing-Device confirmation when available. Risk model C selected. | Per-action tier/factor/freshness/TTL/binding/replay/failure matrix remains pending; no generic runtime |

**041 remains INCOMPLETE.** DeepSeek control review remains NOT_PERFORMED. Production authority/persistence remains unselected. 047 and 042 remain paused.
