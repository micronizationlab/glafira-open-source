# GLAFIRA 041 — Audit and Notifications failure-injection matrix

**Status:** Test-design evidence only. Not implementation or production durability evidence.  
**Scope:** Core Lite dev/test harness only.

## 1. Invariants under test

### Audit (Owner policy in PR #923)

- SECURITY: 365 days.
- AUTHORITY: seven calendar years.
- OPERATION: 365 days.
- DELIVERY: 90 days.
- Legal hold: Owner only.
- Readers: Owner and read-only Security Auditor.
- Export: Owner only, with sensitive fields redacted.

### Notifications (Owner policy in PR #923)

- Recipient snapshot at event time.
- Mother Core authenticated polling only.
- Exponential retry with full jitter; cap six hours.
- Fixed expiry: seven days.
- Delivery and application acknowledgement are separate states.

## 2. Failure matrix

| ID | Injection point | Expected Core Lite evidence | Explicit non-claim |
|---|---|---|---|
| AUD-F01 | Audit table unavailable / append raises | Writer returns failure to caller; no audit row is reported as persisted; caller does not claim successful audit append | Does not prove production failover or source-operation atomicity |
| AUD-F02 | Audit append inside a caller transaction, then caller rollback | Audit row is absent after rollback | Only proves same local SQLite transaction behavior for that tested caller |
| AUD-F03 | Metadata includes secret/token/proof/payload/free text | Reject before persistence; no sensitive value appears in stored row or error text | Does not prove redaction of unrelated application logs |
| AUD-F04 | Non-Owner attempts legal hold | Permission denied; no hold row and no success result | Does not define legal-hold release or jurisdictional retention validity |
| AUD-F05 | Owner places legal hold | Hold row and corresponding allowed audit event are recorded in Core Lite | Does not enable purge or automatic deletion |
| NOT-F01 | Recipient snapshot/outbox insert fails | No partial obligation set remains; retrying the same source event is idempotent | Does not prove atomic coupling to an upstream production event |
| NOT-F02 | Retry scheduling fails during poll | Delivery/attempt mutation rolls back; obligation remains pollable | Does not prove a distributed queue or worker guarantee |
| NOT-F03 | Poll response is lost after local delivery mark | Same unacknowledged obligation becomes eligible after persisted retry deadline | At-least-once polling can duplicate delivery; consumer must tolerate it |
| NOT-F04 | Device A polls for Device B obligation | No obligation is disclosed or acknowledged across Device IDs | Does not prove production authentication topology |
| NOT-F05 | ACK repeats for same Device and obligation | Idempotent result; other Device cannot ACK it | Does not imply user/application-level semantic receipt beyond approved ACK contract |
| NOT-F06 | Retry deadline reaches/passes fixed expiry | Obligation is no longer returned at or after expiry; retries never move expiry | Does not define archival/deletion policy beyond the seven-day obligation window |
| NOT-F07 | Device is revoked or re-enrolled | Existing recipient snapshot is not silently reassigned; access behavior must follow authenticated current Device status | Recipient replacement/re-enrollment semantics remain an explicit contract gap if not implemented |

## 3. Required deterministic test controls

- Inject UTC clock values rather than sleeping.
- Inject a deterministic full-jitter source with values at lower, middle and upper bounds.
- Inject storage failures at individual SQL/write boundaries.
- Re-open the Core Lite database after each operation to prove persisted state rather than relying on in-memory objects.
- Assert both positive rows and absence of forbidden rows/receipts.
- Keep audit and notification failure injection independent.
- Use exact Device IDs in all poll/ack tests.

## 4. Transaction-boundary discipline

The Core Lite Database.connection() context can demonstrate local SQLite transaction rollback for writes issued through that connection. It does not establish:
- an atomic transaction spanning unrelated connections or production services;
- multi-instance serialization or fencing;
- production authority ownership;
- crash-safe replication or backup semantics;
- atomicity between an upstream domain transition and a notification/audit event unless both are explicitly shown to share the same local transaction.

Tests must label their transaction boundary and never infer production guarantees from the SQLite harness.

## 5. Implementation sequence

1. Merge and inspect the final Audit writer implementation; reconcile AUD-F cases against its public methods.
2. Merge and inspect the final Notifications outbox implementation; reconcile NOT-F cases against its public methods.
3. Create one independent Core Lite test PR for audit failure/redaction/legal-hold cases.
4. Create one independent Core Lite test PR for notification failure/retry/ACK/expiry cases.
5. Update OQ-041-005 and OQ-041-006 only after implementation and tests are merged; until then both remain IMPLEMENTATION/PROOF OPEN.

## 6. Boundaries

- Core Lite only; SQLite remains a candidate.
- No production durability, PostgreSQL, authority, fencing or multi-instance choice.
- No Android/Windows source or build.
- No CI/workflow or branch-protection change.
- PR #899 remains Draft; 047 and 042 remain paused.
- No protected project boundary is changed.
