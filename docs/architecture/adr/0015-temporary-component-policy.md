# ADR-0015 — Temporary vs Permanent Components and Android Lifecycle

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0010–ADR-0014

## Context and requirements

Stage 1 intentionally uses a lightweight local topology to prove Android + Windows integration. Temporary implementation choices must not leak into domain logic or block Stage 2.

## Decision

| Component | Stage 1 | Stage 2 | Classification |
|---|---|---|---|
| Python domain/application services | Windows Core Lite | Full Mother Core | Retain; same domain interfaces |
| Tauri 2 + React/TypeScript | Windows UI shell | Desktop client | Retain; never business authority |
| SQLite | Core Lite persistence | PostgreSQL | Temporary storage adapter |
| SQLite-backed LocalTaskQueue/operation journal | Durable local records | PostgreSQL durable task/operation store; Redis/Valkey optional ephemeral coordination | Temporary adapter; durable semantics permanent |
| Local owner/device registry and QR pairing | Local enrollment/session | Central Mother identity | Temporary identity adapter; trust semantics permanent |
| Local Bridge listener/LAN transport | Android ↔ Core Lite | Stage 2 Bridge/API | Replaceable transport adapter |
| Operation envelope, idempotency, durable ACK, tombstones, domain conflict rules | Stage 1 sync | Versioned server contracts | Permanent protocol semantics |
| Model Router interface | Stable Core boundary | Same boundary with server adapters | Permanent |
| Optional llama.cpp adapter | Local inference if installed | Optional/local profile; server Qwen profiles | Replaceable adapter |
| PostgreSQL | Not required | Authoritative Mother persistence | Stage 2 |
| Redis/Valkey | Not required | Ephemeral locks/rate limits/presence only | Optional Stage 2; never source of truth |
| Qwen server model profiles | Not required | Approved Stage 2 inference | Stage 2; license/capacity gated |

LocalTaskQueue means durable storage-backed task/operation records, not an in-memory queue. Redis/Valkey is not the Stage 2 durable task store. No temporary component may be referenced directly by domain rules or exposed as a public contract. Adapters require deterministic tests and documented export/import. Stage 1 migration must preserve IDs, receipts, tombstones and audit provenance.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Explicit component classification and adapter boundaries | Makes migration testable | Requires interface discipline | Selected |
| Treat Stage 1 components as permanent | Less migration now | Locks SQLite/local identity into multi-node future | Rejected |
| Build all Stage 2 infrastructure now | Fewer adapter changes later | Violates Stage 1 resource goal and delays integration | Deferred |
| Leave migration implicit | No immediate effort | Hidden coupling and rewrite risk | Rejected |

## Component and license evidence

No dependencies are added by this ADR. Exact versions and direct/transitive licenses are checked in dependency manifests and license CI when implementation pins are selected.

## Consequences

**Positive:** stable semantics separated from temporary adapters; explicit Stage 2 migration.

**Trade-offs:** adapter and migration tooling require tests.

**Security/privacy:** preserve key ownership, revocation and audit semantics without exporting private keys or raw secrets. Local Stage 1 authority is not a general multi-user trust model.

**Resource/cost:** Stage 1 needs no PostgreSQL, Redis, Docker, GPU or paid service.

## Validation and acceptance criteria

Static checks prevent domain modules importing SQLite/local identity implementations directly. Adapter tests cover SQLite and deterministic fakes. Export/import preserves IDs, idempotency outcomes, tombstones, cursors and audit metadata. Stage 1 demonstrates Android ↔ Core Lite ↔ Desktop. Stage 2 migration rehearsal imports into PostgreSQL without duplicate effects.

## Android lifecycle and device constraint (normative)

- **WorkManager is not used as the critical execution path for time-sensitive or urgent user-visible operations.** It is for deferrable, retryable maintenance and eventual synchronization; Android/Doze/OEM policies may delay it.
- A user-initiated operation that must continue promptly outside the foreground uses a compliant Foreground Service only where current Android policy permits, with required type/permissions, visible notification and stop/cancel behavior. It is not a general background-execution bypass.
- Critical local actions execute in foreground where possible and persist state before yielding. Network operations remain resumable and idempotent.
- Reference device: Realme 8i, 4 GB RAM. Android-local LLM is experimental and **disabled by default**; it is not required for startup, chat, pairing, sync or acceptance. Resource checks consider memory pressure, thermal state, battery and user activity.

## Migration and exit strategy

Replace persistence, queue and identity adapters independently. Migrate SQLite through versioned export/import; verify counts, hashes, receipts, tombstones and cursors. Expired operations are not replayed. Replace local pairing with central identity and reissue sessions.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Supersedes conflicting Stage 1 component-hosting assumptions in earlier ADRs. Does not expand Stage 1 beyond Android + Windows integration.
