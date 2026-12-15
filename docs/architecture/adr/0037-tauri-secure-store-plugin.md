# ADR-0037: tauri-plugin-secure-store for Desktop secret storage

- **Status:** Proposed — owner selection recorded 2026-12-15; upstream and platform evidence remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-06 Identity & Security

## Context and requirements

The Tauri Desktop client needs a constrained native boundary for storing client-held secrets. Renderer state and ordinary application configuration must not become secret stores. Desktop storage must not create a competing identity/session authority.

## Decision

**Selected: tauri-plugin-secure-store.** The owner selected this plugin for the scoped Tauri Desktop secure-storage capability. The canonical upstream repository, exact artifact and license are not yet verified. This selection does not authorize adding the plugin, changing dependencies or implementing secret storage.

## Alternatives considered

| Alternative | Decision |
|---|---|
| tauri-plugin-secure-store | Selected by owner; exact upstream/artifact evidence pending |
| Renderer localStorage / ordinary config files | Rejected for secrets |
| Core-owned identity/session policy | Remains authoritative; not replaced by a storage plugin |

## Component and license evidence

- Canonical upstream: not verified
- Exact version/revision: not verified
- Direct/transitive licenses and notices: not verified
- Windows credential backend, encryption-at-rest, access-control and failure behavior: evidence required

## Consequences

The plugin is a storage adapter only. It cannot grant permissions, issue sessions, establish owner identity or bypass Core authorization. Unsupported or unavailable protected storage must fail closed rather than fall back to plaintext.

## Validation and acceptance criteria

Verify upstream provenance, Tauri 2 compatibility, Windows backend and credential isolation, lock/unlock semantics, process boundary, secret redaction, backup exclusion and behavior when the OS credential store is unavailable.

## Migration and exit strategy

Secret references must remain abstracted from backend item formats. Replacement must preserve secret isolation and must not expose plaintext during migration.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: canonical upstream, exact artifact, license/notices and platform-security evidence remain open.
- Implementation authorization: Not granted.
