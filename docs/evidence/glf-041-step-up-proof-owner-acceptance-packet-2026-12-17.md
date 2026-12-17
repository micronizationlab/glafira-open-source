# GLAFIRA 041 — generic step-up Owner acceptance packet

**Purpose:** isolate the remaining Owner decisions required before any generic step-up runtime can be implemented.

## Existing evidence

- Risk model C is the Owner-selected model.
- PRs #926, #935 and #939 provide candidate R0–R3 routes and route inventory only.
- Existing `device.revoke` scoped proof (60 seconds) remains separate.
- Owner recovery remains its own recovery ceremony.

## Candidate action families requiring explicit mapping

| Action family | Observed route/evidence | Still unaccepted |
|---|---|---|
| Device approval | `/devices/{device_id}/approve` | Risk tier, required proof factor, freshness, TTL and replay rule |
| Device operation write | `/devices/{device_id}/operations-write` | Same fields plus critical-permission classification |
| Shared project read grant | `/devices/{device_id}/projects-read` | Same fields and whether it requires step-up |
| Recovery-key rotation | `/auth/recovery-key/rotate` | Whether separate Owner recovery ceremony is sufficient or extra step-up is required |
| Bridge TLS stage/activate/retire/disable | `/bridge/tls/*` | Per-action risk and proof requirements; do not infer that all routes are equivalent |

This is a candidate inventory, not a final route catalogue or policy decision. Revalidate every route against current source before implementation.

## Exact fields required for each action

1. Action identifier and canonical route/operation.
2. Tier under risk model C.
3. Accepted proof factor(s) and whether factors are conjunctive or alternative.
4. Proof freshness window and absolute TTL.
5. One-use/replay semantics and binding to Owner session, Device and action parameters.
6. Critical permission classification and reapproval behavior.
7. Failure response and whether the action is guaranteed to have no effect when proof is absent, stale, replayed or mismatched.

## Non-negotiable separation

- Do not change the existing `device.revoke` 60-second proof contract in this task.
- Do not replace or weaken Owner recovery.
- No runtime, schema, route or middleware change until the per-action contract is accepted.
- No inference of factors, TTLs or action tiers from route names.

**Disposition:** ready for exact policy acceptance only; not implementation-ready. 041 remains open.
