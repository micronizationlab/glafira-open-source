# Tombstone anti-resurrection UX v0.1

**Status:** UX contract only; retention and storage mechanisms are not selected.

## Terminal operation states
- A tombstoned Operation ID is closed where current policy requires; the UI must not offer a blind retry.
- Same ID plus same fingerprint resolves to the same known result.
- Same ID plus a conflicting fingerprint is denied and shown as a conflict, not silently retried.
- A failed or unresolved transaction must not produce a success receipt.

## Identity restore boundary
- Restore must not resurrect a revoked Session, Device or Permission.
- A terminal revoked identity cannot be reactivated from client cache or backup state.
- A revoked Device requires a new enrollment/identity procedure; old sessions remain revoked.
- The UI must not offer “restore access” for a revoked identity as if it were reversible.

## User-visible copy
- “This request is closed.”
- “This request conflicts with an earlier request.”
- “Access was revoked. Pair the device again if the owner permits.”
- “We could not confirm the result. Check status before trying again.”

## Unknowns
Tombstone retention and persistence mechanisms remain **UNKNOWN / NEEDS_OWNER_DECISION**. Mother Core is the sole authority; Core Lite is a dev/test harness only. No second authority or cloud fallback.

**Rollback:** remove this documentation file.