# GLAFIRA 041 — Bridge TLS audit integration boundary

**Inspection date:** 2026-12-17. Boundary analysis only.

The inspected BridgeCertificateStore stages certificate generations in the filesystem, atomically changes an active manifest on activation/disable/restore, and removes inactive generations during retirement. These operations are not a single SQLite transaction with IdentityStore or AuditJournal.

| Operation | Primary state store | Existing atomicity boundary | Audit integration concern |
|---|---|---|---|
| Stage generation | Protected filesystem generation directory | File creation/rename and fsync | Post-stage audit may fail after files exist; pre-stage audit may record a stage that never succeeded |
| Activate generation | Active manifest file | Atomic manifest replacement | SQLite Audit append cannot share the manifest transaction |
| Disable | Active manifest file | Atomic manifest replacement | Same cross-store gap |
| Restore generation | Active manifest file | Atomic manifest replacement | Same cross-store gap |
| Retire generation | Protected filesystem directory | File unlink/rmdir | Same cross-store gap |

Before implementation, define an explicit cross-store failure protocol: durable intent/receipt with reconciliation, or an Owner-approved post-commit audit acceptance. This memo does not choose either. Do not write a misleading pre-commit event or claim atomic coupling.

TLS pinning is separate: current and backup SPKI values must be authentic for the configured endpoint. Do not invent a universal pin for arbitrary self-hosted GLAFIRA servers.

No Bridge TLS runtime, manifest format, key storage, Android source/build, pin values, authority/fencing/database choice or production durability claim is changed. PR #899 remains Draft; 047 and 042 remain paused.
