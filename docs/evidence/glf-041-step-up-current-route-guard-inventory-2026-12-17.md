# GLAFIRA 041 — current route-level Owner proof guard inventory

**Inspection source:** `apps/mother-core/src/glafira_core/identity_api.py` on main, 2026-12-17.

| Candidate action | Route | Observed guard in current source | What this does not establish |
|---|---|---|---|
| Device approval | `POST /devices/{device_id}/approve` (around line 1904) | `_require_owner_async` and active Owner session; calls `IdentityStore.approve_device`. | No separate fresh-password/scoped proof is invoked by this handler. This is not a decision that step-up is unnecessary. |
| Grant/revoke operations-write | `POST /devices/{device_id}/operations-write` (around line 1928) | `_require_owner_async`; calls `set_device_operations_write`. | No generic step-up proof invoked by this handler. |
| Grant/revoke projects-read | `POST /devices/{device_id}/projects-read` (around line 1961) | `_require_owner_async`; calls `set_device_shared_read`. | No generic step-up proof invoked by this handler. |
| Device revoke proof issuance | `POST /devices/{device_id}/revoke-proof` (around line 1994) | Owner session plus password verification; returns a scoped proof with 60-second expiry. | Existing contract remains separate; do not generalize it to other actions. |
| Device revocation | `POST /devices/{device_id}/revoke` (around line 2030) | Owner session plus previously issued scoped proof; invalid proof returns 403. | This does not establish a generic step-up framework. |
| Recovery-key rotation | `POST /auth/recovery-key/rotate` (around line 1315) | Owner session plus password passed to `rotate_owner_recovery_key`; source describes fresh Owner authentication. | Does not define whether additional generic step-up is required. |
| Bridge TLS stage | `POST /bridge/tls/stage` (around line 2390) | Owner session; PEM and bind-address validation. | No separate action-bound proof in this handler. |
| Bridge TLS activate | `POST /bridge/tls/activate` (around line 2442) | Owner session plus listener-readiness and staged-generation checks. | Operational readiness is not a proof factor. |
| Bridge TLS disable | `POST /bridge/tls/disable` (around line 2497) | Owner session plus listener-stopped checks. | State checks are not a proof factor. |
| Bridge TLS retire | `POST /bridge/tls/retire` (around line 2530) | Owner session plus inactive-generation validation in the store. | No separate action-bound proof in this handler. |

## Interpretation boundary

- The table records what the current handlers invoke; it does not assign R0–R3 tiers.
- An Owner session is not silently relabeled as fresh password proof or another factor.
- Existing `device.revoke` proof remains scoped, single-purpose and 60 seconds.
- Recovery-key rotation's password reauthentication remains separate from generic step-up.
- Listener readiness, state checks and file validation are operational preconditions, not authentication factors.

## Remaining acceptance fields

For each action, the Owner acceptance packet still needs the canonical action ID, tier under risk model C, proof factor(s), freshness window, TTL, replay/binding semantics, critical-permission classification and fail-closed no-effect behavior.

No generic step-up runtime, route middleware, schema or permission classification is changed by this inventory.
