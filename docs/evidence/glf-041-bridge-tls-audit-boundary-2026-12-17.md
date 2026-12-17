# GLAFIRA 041 — Bridge TLS Audit integration boundary

## Observed implementation

Bridge TLS certificate lifecycle is managed by the filesystem-backed `BridgeCertificateStore`: staging writes a generation directory, activation/disablement switches an active manifest, and retirement removes an inactive generation. Owner-only API routes call these store operations in an executor.

## Transaction boundary mismatch

The AuditJournal writes to the Core Lite SQLite connection and supports caller-owned transaction rollback. Bridge TLS state mutation is performed by filesystem operations and does not currently participate in that SQLite transaction. Therefore an Audit append cannot be made atomic with the certificate-store mutation by simply adding an AuditJournal call after the store operation.

## Unsafe shortcuts rejected

- Append a success Audit event before filesystem mutation: may record success when the mutation later fails.
- Append only after mutation: an Audit storage failure may leave a completed filesystem mutation without its completion record.
- Claim SQLite rollback reverses filesystem state: false.
- Add a best-effort log and call it fail-closed: false.

## Required design before runtime integration

1. Define intent, completion and failure event semantics for stage/activate/disable/retire.
2. Define how incomplete intent is reconciled after process crash.
3. Define compensating action/rollback guarantees for each filesystem mutation, including failure of compensation.
4. Define whether API success is withheld until the Audit completion record is committed.
5. Define an auditable correlation identity without exposing certificate/private-key material.

No production authority, persistence, filesystem journal or distributed transaction is selected here. No runtime change is made.

**Disposition:** source boundary verified; safe fail-closed integration remains blocked pending an explicit cross-resource commit/reconciliation contract.
