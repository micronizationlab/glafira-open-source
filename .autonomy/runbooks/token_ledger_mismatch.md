# Runbook: Token Ledger Mismatch

**Default severity:** SEV1 when balances or settlement integrity may be affected.
**Autonomy:** human-led. The model must not repair balances, rewrite postings or resume affected settlement.

1. Stop/isolate the affected ledger operation path through an approved control; do not disable audit or idempotency.
2. Preserve immutable ledger records, event IDs, idempotency keys, sanitized traces and exact software/policy versions.
3. Reconcile derived balance projections against immutable postings and settlement source events.
4. Classify the cause: duplicate delivery, concurrency, partial transaction, projection lag, schema mismatch or unauthorized mutation.
5. Escalate to owner and independent economic/security reviewers. Do not infer a financial correction.
6. If approved, correct with a linked reversal/adjustment; never edit historical postings or set a balance directly.
7. Add a deterministic regression test and verify on an isolated fixture before controlled resume.
8. Record timeline, affected scope, approvals, verification and residual uncertainty.

**Exit gate:** owner approval, reconciled evidence, regression suite passed and audited recovery decision.
