# GLF-041 — R2 Device grant Step-up

**Date:** 2026-12-18
**Scope:** Core Lite + authenticated Windows Desktop client only.

## Owner decisions preserved

- Require fresh Owner Step-up for exactly `device.operations_write` and `device.shared_read`.
- Keep `owner.model.generate` at R0 under active Owner-session authentication only; no mandatory Step-up.
- Preserve the existing `device.revoke` proof endpoint, proof store and 60-second semantics.

## Grant mutation contract

1. Desktop asks the owner for the password when either grant toggle changes.
2. Tauri submits the password and exact action to `POST /devices/{device_id}/grant-step-up` using the active Owner session.
3. Core verifies the password and binds the one-use proof to the exact Device ID, action, Owner-session hash and current policy revision.
4. Proof lifetime is 60 seconds maximum. The Desktop client verifies the returned action and expiry.
5. Tauri sends the proof with the exact `operations-write` or `projects-read` mutation. Core consumes it atomically with the grant update.
6. Missing, expired, replayed, stale, misbound or wrong-action proofs fail closed without a grant change.

Passwords and proof request buffers are zeroized in the Tauri command. The UI clears its password state on submit and cancel and does not optimistically change the displayed grant state.

## Backup compatibility

Schema v25 adds the dedicated R2 grant-proof table. Existing encrypted v24 backups remain valid recovery inputs. Restore drill and staged restore decrypt to a temporary copy, verify the source schema is either v24 or v25, and run the existing ordered `Database.initialize()` migration only on that copy. Staged restore then rotates the change-feed generation, clears transient proofs and verifies current-schema invariants before activation. The authenticated archive and active Core database are never modified.

## Boundaries

- Core Lite remains a development/test harness, not production Mother Core authority.
- No production database, PostgreSQL, Bridge transport, Android permission or offline authority behavior changes.
- No Step-up is added to `owner.model.generate`.
- No 047, voice, RRS or subproject runtime blocks are included.
