# ADR-0033: filelock for Core file coordination

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-01 AI Core

## Context and requirements

Selected Core workflows require bounded cross-platform coordination around files. File locks must not be mistaken for database transactions or distributed locks.

## Decision

**Selected: filelock.** Use filelock as the selected Python file-locking utility for scoped file coordination. It does not replace SQLite/PostgreSQL transactions, durable operation semantics, or distributed coordination. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| filelock | Selected by owner |
| Ad hoc lock-file protocol | Not selected |
| Treat file lock as DB/distributed transaction | Explicitly rejected |

## Component and license evidence

- Upstream: https://github.com/tox-dev/filelock
- Exact release/revision: not confirmed
- Direct/transitive license and notices: not confirmed
- Windows filesystem semantics, stale-lock handling and process-crash behavior: evidence required

## Consequences

The scope is limited to file-level mutual exclusion. Data integrity continues to depend on atomic replacement and database transaction boundaries.

## Validation and acceptance criteria

Verify multi-process contention, timeout behavior, process termination, stale-lock recovery, path handling, network filesystem limitations and Windows compatibility.

## Migration and exit strategy

Replacement must preserve lock scope and failure semantics; database transaction and durable journal boundaries remain independent.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and platform behavior remain open.
- Implementation authorization: Not granted.
