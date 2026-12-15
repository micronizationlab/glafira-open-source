# ADR-0016 — Stage 1 Owner Authentication Cryptography Dependencies

- **Status:** Accepted for Stage 1 implementation; security merge gate remains in force
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0011, ADR-0013, ADR-0015

## Context

The server-hosted Mother Core needs password-based owner setup and login, plus Ed25519 verification for device proof-of-possession. These are security boundaries, not places for custom cryptographic implementations. The server-authoritative architecture uses Python 3.12 and must not depend on paid identity services. Stage 1/Stage 2 are architecture labels, not project phases. The Realme 8i is not a target for server-side password hashing or local private-key verification.

## Decision

Select two maintained Python libraries for the server-hosted Mother Core process:

| Capability | Selected component | Exact version | License | Use |
|---|---|---:|---|---|
| Password hashing | [argon2-cffi](https://github.com/hynek/argon2-cffi) | 25.1.0 | MIT | Argon2id password hash/verify |
| Ed25519 verification | [cryptography](https://github.com/pyca/cryptography) | 46.0.5 | Apache-2.0 OR BSD-3-Clause | Verify signed device pairing claims |

Required transitive runtime packages are pinned and inventoried separately: argon2-cffi-bindings 25.1.0 (MIT), cffi 2.1.1 (MIT-0), and pycparser 2.23 (BSD-3-Clause). Exact wheel SHA-256 values are recorded in `apps/mother-core/requirements.lock` and the Windows bundle lock. The dependency ledger records upstream source and license evidence.

Use Argon2id with the configured parameters (time_cost=3, memory_cost=65536 KiB, parallelism=2, hash_len=32, salt_len=16). Hashing and verification share a non-blocking two-slot semaphore; repeated setup is rejected before hashing. A failed-password cooldown slows guesses but never invalidates the correct owner password; failed attempts during an active cooldown do not extend it and are rate-limited to one Argon2 verification per second. Verifications admitted before the cooldown commit may finish, but paced verification waits for all such in-flight checks to complete. The transition gate is held only across the short identity-state database transaction and never waits for Argon2 while holding a database writer lock. Active sessions are capped at ten per owner; when the cap is reached, a new login is rejected rather than revoking an existing session. A separate password-authenticated recovery operation revokes all active sessions so an owner can reclaim capacity if every session is orphaned. Never store raw passwords or bearer tokens.

Use the `cryptography` Ed25519 verifier only for public-key signature verification. Device private keys are generated and protected by the platform client (Android Keystore / Windows protected storage); private keys are not persisted by Mother Core. Ed25519 signatures do not encrypt transport; TLS and pinning remain separate ADR-0013 requirements.

## Alternatives considered

| Alternative | Advantages | Disadvantages / reason not selected |
|---|---|---|
| Python stdlib `hashlib.scrypt` | No extra package; memory-hard password hashing | Argon2id is the selected password-hashing scheme; using scrypt would change the approved hash format and require a separate parameter and migration policy |
| bcrypt via `bcrypt` | Widely deployed password hashing | Fixed input-length behavior and legacy compatibility constraints; no benefit over the selected Argon2id profile |
| PyNaCl / libsodium for Ed25519 | Mature crypto API and native implementation | Adds a second native dependency family; `cryptography` already provides the required Ed25519 verification API and is used as a single reviewed crypto boundary |
| Custom Python/Rust cryptography | Avoids a package dependency | Rejected: unacceptable implementation and maintenance risk |
| Defer authentication to a later deployment profile | No Stage 1 dependency | Rejected: leaves the Android/Desktop trust boundary without an implementable local owner identity foundation |

## Security, privacy and resource consequences

- Argon2 parameters are intentionally bounded for the Windows host. Each verification allocates approximately 64 MiB; the shared two-slot gate caps concurrent password-hashing memory to approximately 128 MiB, excluding process overhead.
- Setup, login and recovery are additionally bounded by request-body size, request-read deadline and concurrent request slots. Auth validation errors omit submitted input values, and transient SQLite busy/locked errors map to retryable HTTP 503 responses. Failed attempts during cooldown are throttled to one expensive Argon2 verification per second while preserving a valid owner's ability to authenticate. Failed attempts, lockouts and session recovery emit privacy-safe structured events without password, token, setup secret, or device private-key values. SQLite recursive triggers are enabled on every connection so REPLACE cannot bypass append-only identity-event delete guards.
- The ten-session cap prevents unbounded active-session row growth without evicting another live device. Password-authenticated session recovery lets the owner reclaim capacity when all existing sessions are orphaned. Login is non-idempotent because raw bearer tokens are never stored; clients must not automatically retry a login after a lost response. The owner can reclaim all slots through a password-authenticated session-recovery endpoint. Recovery is non-idempotent if another login occurs between attempts; clients must not automatically retry it after a lost response. Expired/revoked sessions are cleaned during successful login.
- No external identity provider, external telemetry service, paid API, or Android Argon2 workload is introduced.
- This ADR is a dependency and implementation decision, not a cryptographic certification or a legal opinion. Distribution still requires license notices and per-artifact SBOM review.

## Validation

Server-side Python 3.12 CI must install exact hashes, run the identity/API tests, verify password hashes with Argon2, verify bearer-token SHA-256 storage, exercise session revocation/cap, test setup and verification concurrency, and enforce request size/time/concurrency limits. Deployment packaging is validated separately for the server target. License/provenance checks must confirm every direct and transitive package against the dependency ledger.

## Migration and exit strategy

The application depends on password-hasher and signature-verifier interfaces rather than exposing package-specific objects in contracts. Mother Core remains the single identity authority in the current architecture. Any future identity implementation change must preserve Argon2id verification or use a separately approved controlled hash upgrade; no authority handoff from server-hosted Mother Core is implied. Device public-key identity can migrate; private keys never move. Replacing either library requires a new ADR, compatibility tests and a migration/rotation plan.

## Approval

- Owner accepted the auditor's requirement for Argon2id owner authentication and Ed25519 device identity on 2026-12-06.
- The exact maintained Python implementations and versions above remain the owner-selected authentication/verification components in the current server-authoritative architecture. The Stage 1 label is architectural metadata, not a project phase.
- AGENTS.md still requires direct owner authorization for the specific merge because this change modifies security/device-trust code. This ADR does not waive that gate.

## Maintenance amendment — 2026-12-15

The existing `pyca/cryptography` provider is unchanged. Its pinned release was advanced from 46.0.3 to 46.0.5 solely to remediate CVE-2026-26007 (merged in PR #788). This amendment does not change the Ed25519 verification boundary, key ownership, or provider selection. Version 46.0.5 remains affected by later upstream advisories documented in `docs/security/DEPENDENCY_VULNERABILITY_REPORT_2026-12-15.md`; any further version update requires a separate owner decision.
