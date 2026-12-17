# GLAFIRA 041 — Core Lite Audit legal-hold lifecycle contract

**Date:** 2026-12-17  
**Scope:** Core Lite test harness only; this is not a production retention or purge contract.

## 1. Current source state

The merged `AuditJournal` currently provides:

- Owner-only `place_legal_hold`;
- an `audit_legal_holds` table with `created_at`, `released_at`, `created_by` and `released_by`;
- a placement event `audit.legal_hold.placed`;
- append-only update/delete guards on `audit_events`.

Current limitations observed:

- Selector keys are currently restricted to `event_class`, `event_id`, `from` and `to`, but their values and timestamp range are not fully validated.
- There is no release method or `audit.legal_hold.released` event.
- `purge_expired` intentionally returns zero and does not delete records.
- Opaque object-reference selectors are not implemented.

## 2. Bounded selector contract for Core Lite

A legal-hold selector is a JSON object containing one or more of these exact keys:

| Selector key | Validation | Match behavior |
|---|---|---|
| `event_class` | One of SECURITY, AUTHORITY, OPERATION, DELIVERY | Exact event-class match |
| `event_id` | Non-empty opaque event ID, max 128 chars | Exact event ID match |
| `from` + `to` | Both required together; ISO-8601 timestamps with explicit offsets; `from < to` | Inclusive lower bound and exclusive upper bound on `occurred_at` |
| `opaque_ref` | Object with exactly one allowed field: `actor_ref`, `device_ref`, `session_ref` or `correlation_ref`; non-empty string, max 128 chars | Exact match against the selected metadata field |

All supplied selector criteria are combined with AND. A selector must contain at least one criterion. No arbitrary SQL, JSON path, wildcard, regular expression or free-form predicate is accepted.

## 3. Hold lifecycle

1. **Place:** Owner only. Validate hold ID and selector before writing. Insert one active hold and append `audit.legal_hold.placed` in the same Core Lite caller-owned transaction.
2. **Read:** Owner and active Security Auditor may read audit records under the accepted reader policy; neither role may mutate a hold unless Owner.
3. **Release:** Owner only. Release an existing active hold exactly once by setting `released_at` and `released_by`; append `audit.legal_hold.released` in the same Core Lite transaction. A repeated release returns an idempotent no-change result and must not rewrite the original release evidence.
4. **Match:** An event is held when it matches every criterion in any active hold. Released holds do not protect records from future purge.
5. **Audit-of-audit:** Hold placement, release and purge completion each produce a separate AuditJournal record. Raw selector payloads and free-form personal data are not copied into those records; use only the approved metadata allowlist and an opaque correlation reference.

## 4. Core Lite purge sequence

The following is the recommended local test-harness sequence, not production purge authorization:

1. Accept an explicit timezone-aware UTC-normalized `now` value.
2. Select only records with `retention_until <= now`.
3. Exclude every event matching any active legal hold.
4. Begin or require a caller-owned SQLite write transaction (`BEGIN IMMEDIATE` in the Core Lite harness).
5. Temporarily remove only the `audit_events_no_delete` trigger inside that transaction, delete the exact preselected expired/unheld event IDs, then recreate the trigger before commit.
6. Append `audit.retention.purged` with actor type `MOTHER_CORE`, an opaque run reference and a bounded count/reason code. Do not include event payloads or deleted metadata.
7. If selection, delete, trigger restoration or audit append fails, roll back the whole Core Lite transaction. The trigger must exist after every committed path.
8. Keep hold rows and their release history; do not delete the hold register as part of event purge.

The internal purge caller is a Core Lite maintenance operation, not an HTTP route, Device action or Security Auditor capability. A production purge actor, scheduler, authority and durable transaction contract remain unselected.

## 5. Retention behavior

Use the accepted Owner policy values without reinterpretation:

- SECURITY: 365 days
- OPERATION: 365 days
- DELIVERY: 90 days
- AUTHORITY: 7 years

The retention deadline is calculated when the event is appended. Purge eligibility uses the stored `retention_until`, not a newly recalculated policy value. Active holds override expiry. Releasing a hold does not reset or extend the event's retention deadline.

## 6. Required Core Lite tests for the later implementation PR

- Owner can place and release; Security Auditor and Device cannot.
- Invalid/empty selectors, one-sided ranges, naive timestamps and unsupported opaque-ref fields fail closed.
- AND semantics and inclusive/exclusive range boundaries are exact.
- An active hold preserves an otherwise expired event; releasing it makes the event eligible at its original retention deadline.
- Purge removes only expired, unheld records and preserves non-expired and held records.
- The delete trigger exists after success and after every injected failure.
- Failure at delete, trigger restoration or purge audit append rolls back the local transaction; no false purge success is returned.
- Purge run event is recorded with bounded metadata; no deleted payload is exported.
- Repeated release/purge request identity does not create duplicate lifecycle effects.

## 7. Explicit boundaries

- This contract does not implement purge or legal-hold release.
- SQLite remains a Core Lite dev/test candidate only.
- No production durability, legal compliance certification, authority, fencing, multi-instance or production transaction guarantee is claimed.
- No production purge actor/scheduler is selected.
- No runtime, schema, test, dependency, Android/Windows build or protected path is changed.
- PR #899 remains Draft; 047 and 042 remain paused.
