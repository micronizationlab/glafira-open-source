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
