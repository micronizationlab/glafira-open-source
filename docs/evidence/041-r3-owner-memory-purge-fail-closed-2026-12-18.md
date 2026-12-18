# GLF-041 R3 — Owner memory purge fail-closed

**Date:** 2026-12-18
**Scope:** Core Lite Owner-only memory API.

## Reuse-first review

- Reviewed the component catalogue and block linkage evidence, the cross-stage reusable-block map and the GLUE Pack Owner Memory / R0-R3 sections.
- Existing `OwnerMemoryRepository` supports create, read, update, version history, rollback and soft-delete. No approved hard-purge implementation or independent R3 proof provider exists.
- Existing `device.revoke` and R2 Device grant proofs are action-scoped and are not rebound to irreversible memory purge.

## Fail-closed contract

`POST /owner/v1/memory/{memory_id}/purge` requires an active Owner session, shared rate limit, bounded strict body, expected version and exact `PERMANENTLY PURGE` phrase. These controls do not constitute an independent second factor. Until an R3 provider is separately designed, approved and tested, a valid Owner request returns `403 R3_SECOND_FACTOR_UNAVAILABLE` with `Cache-Control: no-store`.

No memory content is included in the error. The route does not call a repository mutation, delete data, erase versions, compact tombstones or write a successful purge audit event. Invalid confirmation is `422`; unauthenticated and Device-only sessions are `401`.

## Tests

- Owner can continue normal create/update/version/rollback/soft-delete operations.
- A valid purge request remains blocked and leaves version history intact.
- Unauthenticated and Device-only callers cannot invoke purge.
- Error responses disclose no memory content.

## Not implemented

This is not a purge feature. It is a fail-closed API contract until an independent R3 second factor exists. No UI, database migration, new dependency, external service or production authority change is included.
