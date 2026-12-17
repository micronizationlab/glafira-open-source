## 18. Controlling evidence delta — 2026-12-17 (after implementation wave #958–#968)

This section supersedes active-work references in sections 15–17.

### Merged Core Lite implementation/evidence

- #958 — Owner-only legal-hold release, bounded selectors and rollback tests.
- #959 — Audit events for Device claim, approval, grant changes and revocation.
- #964 — Owner recovery Audit and trusted-Device notification snapshots.
- #965 — Audit events for Device session issue, renewal and revocation.
- #967 — Audit Security Auditor grants, bounded reads and Owner-only redacted export.
- #932, #937 and #949 — Notification outbox, Audit append failure tests and hold lifecycle contract.

### Active implementation PRs at this evidence snapshot

| PR | Scope | Status at snapshot |
|---|---|---|
| #961 | Notification snapshot failure injection | Open; latest head has fresh required CI after a stale merge-base validation run. |
| #962 | Authenticated Device notification polling/ACK | Open; required Core Lite tests running. |
| #966 | Owner bootstrap/login/logout Audit integration | Open; required Core Lite tests running. |
| #968 | Core Lite retention purge with active holds | Open; reuse-first timestamp correction pushed; required checks rerunning. |

### Remaining hard gates

1. OQ-041-001 production authority/fencing/persistence remains unresolved and deliberately unselected.
2. OQ-041-009 generic step-up remains candidate-only until action-specific tier, factor, freshness, TTL/replay and critical-permission mapping is accepted.
3. OQ-041-010 Device key rotation policy is fixed, but implementation remains blocked by operation allowlist and authority/persistence/commit boundary. No bypass for lost old key.
4. OQ-041-012 TLS pinning remains blocked by missing authenticated current+backup SPKI pin values and the Android source/build restriction.
5. Bridge TLS certificate lifecycle is file-backed; no direct AuditJournal call is integrated. Do not claim atomicity between file mutation and SQLite Audit append.
6. Notification source mapping is accepted for Owner recovery start/completion only. Other source families are not promoted without an accepted mapping.
7. PR #899 remains Draft; backup/restore evidence is not complete.

**041 remains INCOMPLETE.** Merge #961/#962/#966/#968 only after all required checks are green at unchanged head SHA. Continue independent tasks, but do not start 047 or 042. SQLite remains Core Lite-only; no production database, authority epoch, fencing or multi-instance model is selected.
