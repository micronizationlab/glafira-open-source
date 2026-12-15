# ADR-0041: platformdirs for per-user Core path resolution

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-08 Data & Backup

## Context and requirements

Windows Core needs consistent per-user configuration, state, cache and data path resolution. Path resolution must not blur client-local cache boundaries with authoritative Mother Core persistence or create shared writable locations unintentionally.

## Decision

**Selected: platformdirs.** Use platformdirs as the selected per-user path-resolution utility for scoped Python Core/Desktop paths. It does not define storage authority, encryption, backup inclusion or database semantics. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| platformdirs | Selected by owner |
| Ad hoc OS path concatenation | Not selected |
| Shared user-independent writable paths | Rejected unless separately justified and authorized |

## Component and license evidence

- Upstream: https://github.com/tox-dev/platformdirs
- Exact release/revision: not confirmed
- License metadata: MIT; exact release/transitive licenses and notices require verification
- Windows path behavior, roaming/local semantics and packaging behavior: evidence required

## Consequences

Configuration, state, cache and data locations must remain explicitly distinguished. Client-local SQLite/cache data remains non-authoritative; Mother Core/PostgreSQL remains the shared authority.

## Validation and acceptance criteria

Verify Windows known-folder behavior, per-user isolation, portable/install modes, path length/Unicode handling, permissions, backup exclusions and deterministic test overrides.

## Migration and exit strategy

Paths must be centralized behind a documented resolver. Moving existing data requires an explicit migration plan; no data movement is authorized by this ADR.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact release, provenance, license/notices and platform behavior remain open.
- Implementation authorization: Not granted.
