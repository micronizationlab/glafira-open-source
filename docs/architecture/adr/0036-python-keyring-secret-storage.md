# ADR-0036: Python keyring for OS credential-store access

- **Status:** Proposed — owner selection recorded 2026-12-15; platform and custody evidence remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-06 Identity & Security

## Context and requirements

Python Core components require a bounded interface to operating-system credential stores. Secret storage must remain separate from session authority, permission policy, encryption protocol and application data persistence.

## Decision

**Selected: Python keyring.** Use the Python keyring package as the selected OS credential-store abstraction for the scoped Core integration. This does not replace Core-owned sessions, stdlib session primitives, Core policy functions, or the existing owner/device/session/permission authority. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Python keyring | Selected by owner |
| Authlib | Not selected for session management |
| Application plaintext configuration | Rejected |
| External identity provider | Not selected |

## Component and license evidence

- Upstream: https://github.com/jaraco/keyring
- Exact release/revision: not confirmed
- Package license: MIT metadata; exact release and backend licenses require verification
- Backend selection, availability, unlock behavior and fallback semantics: evidence required

## Consequences

The abstraction provides access to supported OS credential stores; it does not guarantee every platform backend has equivalent security properties. Missing or locked credential stores must fail closed for protected operations.

## Validation and acceptance criteria

Verify Windows Credential Manager behavior, backend allowlisting, no silent plaintext fallback, error handling, secret redaction, access scope, account separation and behavior under locked/unavailable stores.

## Migration and exit strategy

Credential identifiers and storage schema must be documented independently of backend-specific item formats. Backend replacement must not alter session or permission authority.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact release, backend mapping, backend licenses/notices and platform behavior remain open.
- Implementation authorization: Not granted.
