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


## Current-source verification — after PR #1019

PR #1019 is merged and provides a more detailed source reconciliation:

- `BridgeCertificateStore.stage` creates a staging generation directory, protects/writes the private-key file, flushes file content and atomically renames the staging directory into its final generation path. This is a filesystem-local operation.
- `activate` switches the active manifest to the selected generation after the Owner API has checked listener readiness and the expected certificate fingerprint.
- `disable` switches the active manifest to the disabled state and retains generation material for possible rollback.
- `retire_generation` refuses to retire the active generation and removes inactive generation material. A reversible quarantine/tombstone phase is not evidenced in the current method.
- The Owner API routes call these filesystem methods and return operation results. The inspected handlers do not demonstrate a persisted saga operation ID, Audit intent event before mutation, completion event after read-back, compensation phase event or reconciliation receipt.
- AuditJournal appends through a caller-owned SQLite connection. A filesystem rename or deletion is outside that SQLite transaction; rolling back SQLite cannot undo it.

### Current verdict

The source boundary is verified; the proposed saga contract is not implemented. Stage has a filesystem-local staging/rename sequence, activate/disable have manifest transitions, and retire has an irreversible delete step without a source-evidenced quarantine. No handler may claim a fail-closed Audit-integrated success until a separately accepted saga implementation has explicit operation identity, intent/completion/failure evidence, compare-before-write compensation, crash recovery and no-success behavior when Audit completion cannot commit.

No production transaction, distributed lock, authority epoch, fencing token, PostgreSQL or filesystem journal is selected. Core Lite evidence only. No runtime, schema, API or build changes are made.
