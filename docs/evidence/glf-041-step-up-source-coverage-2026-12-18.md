# GLAFIRA 041 — full Step-up source-route coverage 2026-12-18

**Scope:** Source inspection across all seven current Mother Core API modules.  
**Decision status:** Inventory only. No action tier, factor, freshness, TTL or replay policy is accepted by this document.  
**Implementation status:** No generic Step-up runtime is authorized.

## 1. Coverage result

The current per-action draft already covers the principal Owner mutation families in Identity, Bridge TLS, Backup, Task Queue and Owner Memory. The route-level inventory was narrower than the full API surface. This pass adds an explicit disposition for the remaining modules and identifies one Owner-session-protected action missing from the draft:

**`POST /owner/v1/model/generate` (`model.generate`)** in `model_api.py`.

The route requires a valid Owner session, validates bounded messages and dispatches to the configured local Model Router. It currently has no action-bound fresh proof. It must be added to the Owner decision inventory as **UNCLASSIFIED / OWNER_DECISION_REQUIRED**; no R0–R3 tier is inferred.

## 2. Owner state-changing route families

| Module | Route/action | Current source guard | Current register coverage |
|---|---|---|---|
| Identity | `POST /auth/recovery-key/rotate` | Owner session + password reauthentication in dedicated recovery-key flow | Covered; keep separate from generic proof |
| Identity | `POST /devices/pairing`, `/devices/pairing/cancel` | Owner session; creates/cancels pairing challenge | Covered |
| Identity | `POST /devices/{id}/approve` | Owner session; exact Device ID | Covered |
| Identity | `POST /devices/{id}/operations-write` | Owner session; exact Device ID and grant enabled state | Covered; criticality still pending Owner |
| Identity | `POST /devices/{id}/projects-read` | Owner session; exact Device ID and grant enabled state | Covered; criticality still pending Owner |
| Identity | `POST /devices/{id}/revoke-proof`, `/revoke` | Existing fresh Owner password proof, one-time, Owner-session/action/exact-Device binding, 60-second TTL | Existing protocol; preserve unchanged |
| Identity | `POST /bridge/tls/stage`, `activate`, `disable`, `retire` | Owner session, exact generation/idempotency binding and operational state checks | Covered; action proof remains unaccepted |
| Backup | `POST /owner/v1/backup/pre-update` | Owner session via `_authorize`; creates and verifies pre-update backup | Covered |
| Backup | `POST /owner/v1/backup/restore-drill` | Owner session; exact backup ID and recovery-key use | Covered |
| Backup | `POST /owner/v1/backup/stage-restore` | Owner session; verified pre-update archive and staged generation | Covered |
| Task Queue | `POST /owner/v1/task-queue` | Owner bearer session; revalidated at write boundary | Covered |
| Task Queue | `POST /owner/v1/task-queue/{id}/cancel` | Owner bearer session; exact task ID and current state; revalidated at write boundary | Covered |
| Task Queue | `POST /owner/v1/task-queue/{id}/retry` | Owner bearer session; exact task ID and FAILED-state precondition; revalidated at write boundary | Covered |
| Owner Memory | `POST /owner/v1/memory` | Owner session + rate limit; write transaction | Covered |
| Owner Memory | `PUT /owner/v1/memory/{id}` | Owner session + rate limit; exact memory/version | Covered |
| Owner Memory | `POST /owner/v1/memory/{id}/rollback` | Owner session + rate limit; exact memory and target version | Covered |
| Owner Memory | `DELETE /owner/v1/memory/{id}` | Owner session + rate limit; version-checked deletion | Covered |
| Owner Memory | `POST /owner/v1/memory/{id}/purge` | Owner session + rate limit; explicit confirmation and permanent purge | Covered |
| Model Router | `POST /owner/v1/model/generate` (`model.generate`) | Valid Owner session; bounded request; local Model Router dispatch | **Missing from register — add as unclassified Owner action** |

A route being covered means only that it appears in the candidate register. It does not mean the proposed tier or proof has been accepted.

## 3. Separate authentication and control-plane protocols — not generic Step-up actions

| Protocol family | Routes / source behavior | Why it remains separate |
|---|---|---|
| Owner login/session | `/auth/setup`, `/auth/login`, `/auth/login/commit`, `/auth/login/cancel`, `/auth/session`, `/auth/logout` | Bootstrap, password authentication and session lifecycle; do not silently convert them into action-bound Step-up tokens |
| Owner session recovery | `/auth/sessions/recover`, `/auth/sessions/recover/status` | Dedicated password-authenticated, idempotent recovery receipt protocol; preserve its own contract |
| Owner recovery ceremony | `/auth/recovery/start`, `/challenge`, `/complete` | Recovery key, delay and trusted-device/no-device branches; never replace with generic Step-up |
| Device enrollment/session | `/devices/claim`, session challenge/issue/renew/logout routes | Ed25519 Device proof and Device-session lifecycle, not Owner proof |
| Device notifications | `GET /devices/notifications`, `POST /devices/notifications/{id}/ack` | Authenticated Device-bound polling/acknowledgement; no Owner action proof |
| Device operation | `POST /bridge/v1/operations` | Device bearer session plus live `device:operations:write` scope; separate principal and authorization boundary |
| Internal Desktop control | `/internal/bridge/challenge`, `/internal/bridge/shutdown/challenge`, `/internal/bridge/shutdown` | Process-identity and shutdown request proof; not an Owner API |
| Bridge read transport | `GET /bridge/v1/changes/{domain}`, `POST /bridge/v1/snapshots`, snapshot/read endpoints | Device-session-authorized data reads; snapshot creation writes a bounded ephemeral snapshot artifact, not an Owner privilege grant |

The existing `device.revoke` proof and Owner recovery ceremony remain single-purpose protocols. Do not generalize their TTL, proof envelope or authorization semantics.

## 4. Read-only and operational routes

- Backup status, task worker status/list/detail/events, Owner Memory list/detail/version reads and Model Router health are read/diagnostic routes.
- Bridge TLS status is Owner-authenticated status, not a trust mutation.
- Read APIs and receipts do not receive a Step-up tier merely because a route uses POST or creates a bounded snapshot file.
- Operational checks such as listener readiness, archive verification, task state, rate limits and request-size limits are not authentication factors.

## 5. Required Owner decisions remain unchanged

1. Add or explicitly exclude `model.generate` from the Step-up action register.
2. Accept per-action tiers under risk model C.
3. Accept exact factors, freshness, TTL, Owner-session/action/target/policy binding, one-time consumption, replay/concurrency and no-effect denial semantics.
4. Accept the critical grant classification for `device:operations:write` and `device:projects:read` separately from lost-key Option A.
5. Preserve the existing Device revoke proof and Owner recovery ceremony unchanged unless a separate Owner decision explicitly supersedes them.

## 6. Non-claims

- No R0–R3 tier or proof factor is assigned by this inventory.
- No generic Step-up middleware, verifier, API, schema, database table, migration or permission change is implemented.
- No production authority, persistence, database, transaction, epoch, fencing or multi-instance semantics are selected.
- No external model provider egress is enabled; the inspected Model Router route is documented only as an Owner-session-protected local generation route.
- GLAFIRA 041 remains INCOMPLETE; DeepSeek remains NOT_PERFORMED; 047 and 042 remain paused.
