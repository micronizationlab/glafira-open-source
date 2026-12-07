# ADR-0017 — Stage 1 Authority Model Correction

- **Status:** Proposed — requires explicit owner acceptance
- **Date:** 2026-12-07
- **Decision owner:** Repository owner
- **Supersedes:** conflicting Stage 1 authority and hosting statements in ADR-0010 and ADR-0011, if accepted
- **Related:** ADR-0012, ADR-0013, ADR-0014, ADR-0015; README.md; docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md

## Context

The current repository contains conflicting accepted statements:
- README.md describes Stage 1 as Android and Server Desktop authenticated clients of a server-hosted, server-authoritative Mother Core.
- ADR-0010/0011 instead make Windows Core Lite the Stage 1 authority for shared data and describe a Windows-local SQLite host.
- The implementation register records the Core Lite implementation as a local process with loopback API and explicitly says Android Bridge/pairing/outbox are incomplete.

A local implementation profile must not silently redefine the product's authority model. The product authority is a logical/server-side role, not a property granted to whichever process currently has a database file. Stage 1 must preserve the authenticated-client boundary and must never promote offline client state or a local Core Lite profile to shared authority.

## Decision proposed

1. **Stage 1 product authority:** server-hosted Mother Core is authoritative for server-owned/shared identity, device registry, sessions, permissions, policy, tasks, shared memory/data, operation journal, durable receipts, model routing policy and audit.
2. **Core Lite:** a bounded local runtime/development/packaging profile of Core implementation. It may provide a local profile for development, single-owner demonstrations or an explicitly configured host, but it is not a second Mother, not a competing authority and not an authority failover. Its local SQLite state is not authoritative shared state merely because it is durable.
3. **Clients:** Android and Server Desktop are authenticated clients. Their caches, drafts and pending outboxes are local, non-authoritative state. No client may claim a server-side mutation completed before a durable server acknowledgement.
4. **Local-only domains:** Android's owner-only credential vault, device settings, private drafts/notes and OS-authorized device state remain device-local authorities only for those explicitly local domains. They are not implicitly synchronized.
5. **Bridge/API:** authenticated transport and synchronization boundary only. It validates transport/session context but does not create a new authority or make client state authoritative.
6. **Stage 2:** full production Mother Core remains the target central authority and replaces temporary Core Lite persistence/identity/deployment adapters. PostgreSQL and other Stage 2 infrastructure remain deferred until separately authorized; this ADR does not authorize their installation.
7. **Outage behavior:** no silent authority failover. Shared/server-owned operations remain pending or unavailable while Mother is unreachable.

## Authority matrix

| Domain | Authority | Client/local copy | Offline behavior |
|---|---|---|---|
| Owner/account identity | Mother Core | Protected device credential references only | Authentication/privileged actions unavailable offline |
| Device enrollment, trust, sessions, permissions | Mother Core | Device private key in platform-protected storage | No new server-authoritative action; revocation is enforced on reconnect |
| Shared project data, shared memory, tasks | Mother Core | Bounded cache and drafts | Read-only stale cache; local drafts; shared writes queued only by contract |
| Operation log, commit result, durable ACK, audit | Mother Core | Durable client outbox until terminal ACK | Retain operations; query unknown outcomes before retry |
| Model/provider allowlist and routing policy | Mother Core | Non-authoritative runtime config cache | No model operation unless explicitly local and permitted |
| Android private vault, settings, notes/drafts, phone OS state | Android device | Device-local only | Continue local functions; never auto-sync secrets |
| Server Desktop UI preferences and transient state | Desktop client | Local | Continue presentation-only behavior |
| Core Lite process, local cache and SQLite profile | No independent authority | Local implementation/runtime state | Must not self-promote or accept shared writes as final authority |

## Alternatives

- **Windows Core Lite is the Stage 1 shared authority:** simpler offline single-PC demo, but contradicts the server-hosted product boundary and turns a local profile into a separate authority. Rejected by this proposal.
- **Two peer authorities (Android + Desktop):** creates split-brain and duplicated policy. Rejected.
- **Server-hosted Mother with authenticated clients:** preserves the stated product boundary and gives one place for shared authorization and durable commit. Proposed.
- **Defer authority definition:** leaves client/server behavior ambiguous. Rejected.

## Consequences and constraints

- The current Core Lite loopback implementation is a useful implementation artifact, not proof of server-hosted Mother readiness or Stage 1 product acceptance.
- A Bridge listener, authenticated Android client, pairing flow and end-to-end sync remain implementation gaps.
- Business logic remains Python/FastAPI Core. Do not move domain logic into Rust, React or Android.
- Local state must be explicitly classified as device-local, cache, draft, outbox or server-owned replica.
- Any transition from Core Lite to server-hosted Mother must preserve operation IDs, idempotency outcomes, tombstones, cursor semantics and audit provenance.

## Validation / acceptance

- Architecture checks assert that clients never own server-shared authority.
- API tests prove that only Mother Core can issue authoritative receipts and commit shared operations.
- Offline tests prove that queued client operations remain pending and are not rendered as completed.
- Core Lite profile tests prove that its local database cannot silently become the shared authority.
- A reconnect test proves durable server commit → per-operation ACK → client outbox removal.
- Physical deployment test verifies authenticated Bridge connectivity and server outage behavior.

## Approval

No owner acceptance is recorded in this proposal. Until this ADR is explicitly accepted, ADR-0010/0011 remain the repository's formally accepted decisions and the authority conflict remains open.
