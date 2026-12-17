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


## 7. Implementation/test reconciliation — after PRs #931, #932, #958 and #970

**Inspected main:** `ef49f7a992a95bb725f3b396ba73b6e12f1292da`. The implementation sequence in section 5 is historical: the Core Lite Audit writer, notification outbox, Owner-only legal-hold release and bounded retention purge are now merged. The matrix below maps existing tests to the failure cases; it does not imply production durability.

### 7.1 Audit failure and retention coverage

| Matrix item | Current test evidence | Current disposition |
|---|---|---|
| AUD-F01 storage/append failure | `test_audit_storage_failure_propagates_without_persisted_event`; `test_audit_writer_can_append_after_injected_storage_failure_is_removed` | Core Lite SQLite trigger injection proves append error propagation and absence of persisted event |
| AUD-F02 caller rollback | `test_audit_append_rolls_back_with_the_callers_transaction`; `test_audit_append_failure_rolls_back_callers_core_lite_transaction` | Same-connection local transaction only |
| AUD-F03 sensitive metadata | `test_audit_rejects_unallowlisted_or_sensitive_metadata`; `test_rejected_sensitive_metadata_is_not_persisted_or_echoed` | Allowlist and error non-echo covered |
| AUD-F04 non-Owner hold | `test_legal_hold_is_owner_only` | Owner-only placement covered |
| AUD-F05 Owner hold | Placement, selector validation, release/idempotency and caller rollback tests | Placement/release lifecycle covered in Core Lite |
| Retention purge | Tests cover active hold, opaque reference/time range, corrupt selector, inclusive deadline, delete failure, Audit append failure, trigger restoration and idempotent purge ID | Bounded Core Lite purge and rollback covered; no production scheduler/durability claim |

### 7.2 Notification failure and delivery coverage

| Matrix item | Current test evidence | Current disposition |
|---|---|---|
| NOT-F01 snapshot/outbox failure | `test_snapshot_rolls_back_atomically_with_source_event`; `test_snapshot_insert_failure_rolls_back_source_and_event_markers` | Same local connection transaction; event-time snapshot is idempotent |
| NOT-F02 retry scheduling failure | `test_poll_delivery_state_rolls_back_if_retry_schedule_fails` | Local delivery/attempt mutation rolls back on scheduling failure |
| NOT-F03 response loss / retry | `test_unconfirmed_poll_retries_but_confirmed_delivery_stops_retry`; `test_delivered_unacknowledged_obligation_is_not_retried` | Unconfirmed prepared delivery remains retryable; confirmed delivery stops retry |
| NOT-F04 Device isolation | `test_delivery_and_acknowledgement_are_separate_and_device_scoped`; API auth tests | Cross-Device poll/ACK isolation covered in Core Lite/API tests |
| NOT-F05 ACK replay | Device-scoped ACK test and API auth tests | Repeated ACK is idempotent for the exact Device/obligation |
| NOT-F06 expiry | Seven-day exact-boundary, delivered-unacknowledged expiry and retry-does-not-extend-expiry tests | Fixed expiry and exact boundary covered |
| NOT-F07 revocation/re-enrollment | Revoked Device poll/ACK denial, revocation marks unacknowledged obligation revoked, acknowledged obligation remains terminal, exact recipient snapshot tests | Revocation behavior covered; a newly enrolled Device does not inherit the prior recipient snapshot |

### 7.3 Current source transaction boundary

- `AuditJournal.append(connection, ...)` writes through the caller-supplied SQLite connection; it does not create an independent transaction.
- `NotificationOutbox.snapshot(connection, ...)` also writes through the caller connection and captures the trusted Device recipient set at event time.
- Existing identity transitions that explicitly call AuditJournal/NotificationOutbox on the same local connection can be tested for Core Lite rollback as one local transaction.
- This evidence does not prove that every protected transition, every Bridge TLS filesystem operation or every future production service shares that connection. Bridge TLS filesystem mutations and SQLite Audit remain separate resources without a shared atomic commit.

### 7.4 Remaining failure-injection gaps

1. Add a dedicated source-transition test for each high-risk IdentityStore operation where Audit append failure must prove that the protected state change, source event, Audit event and notification snapshot all roll back together on the same connection.
2. Add a direct test for notification outbox insertion failure at each relevant source transition, proving no success receipt or partial state survives.
3. Keep filesystem-backed Bridge TLS failure/reconciliation separate; the local SQLite tests above do not exercise cross-resource crashes.
4. Keep restart/reopen checks for each test that claims persisted state; do not substitute in-memory assertions.
5. Do not treat a Core Lite failure-injection pass as production durability, backup/restore, cross-instance authority or fencing proof.

OQ-041-005/006 are closed only for the merged Core Lite writer/outbox slices and the tests actually present. Any remaining source-transition coupling or production durability claim remains separately open. No PostgreSQL, production authority, fencing, schema, dependency, Android/Windows source/build or CI/workflow choice is made.
