# ADR draft — GLF-BLK-049 Identity provider selection for GLF-BLK-041

- Status: Proposed — owner decision pending
- Date: 2026-12-15
- Related: GLF-BLK-041 identity authority, enrollment and recovery; ADR-0010, ADR-0013, ADR-0016

> Separate provider-selection study. This ADR does not amend the authority contract or select an identity provider.

## Context and decision boundary

GLF-BLK-041 establishes one GLAFIRA domain authority per deployment: Windows Core Lite in Stage 1 and server-hosted Mother Core in Stage 2. The authority owns GLAFIRA owner/device lifecycle, sessions, permissions, revocation and operation authorization. An identity provider, if adopted, may authenticate an external principal or provide federation only; it must not become a competing GLAFIRA authority.

The prior owner decisions state that an external IdP is not required for Stage 1 or Stage 2. External IdP integration is optional, only on owner request, and requires a separate decision. This draft evaluates the alternatives without reversing that decision.

## Decision

No provider selected. No external IdP adoption is authorized by this ADR. Compare three alternatives:

1. **Core-owned identity (custom GLAFIRA identity)** — native owner authentication and credential lifecycle inside Core, using established cryptographic libraries and reviewed protocols rather than inventing cryptography. This is the baseline/continuity option, not permission to implement new auth code under this ADR.
2. **Keycloak** — candidate external identity and federation service, connected through a replaceable adapter.
3. **Authentik** — candidate external identity and federation service, connected through the same adapter contract.

Keycloak and Authentik must be compared as concrete releases and deployment profiles. Edition, license, supported protocols, security advisories, upgrade path and platform requirements are not assumed here.

## Non-negotiable invariants

- Core remains the only GLAFIRA authority for owner, device enrollment, permission grants, session acceptance, revocation and operation authorization.
- Provider assertions are authentication inputs, not permission grants. Core maps a verified external subject to an explicitly owner-approved GLAFIRA owner identity.
- Provider outage, deletion, compromise, misconfiguration or timeout fails closed; no implicit local fallback or authority transfer.
- Stage 1 must continue to work without an external IdP. Stage 2 must also be deployable without one unless the owner separately opts in.
- Provider replacement/removal must not change stable owner IDs, device IDs, permission semantics, audit provenance or recovery policy.
- No provider receives Mother Core data authority, device private keys, recovery secrets or unrestricted access to Core APIs.
- Federation, account linking, MFA policy, logout/revocation propagation and break-glass recovery require explicit contract and test evidence.

## Comparison framework

| Criterion | Core-owned identity | Keycloak | Authentik |
|---|---|---|---|
| GLAFIRA domain authority | Core-native; preserves current boundary | Adapter only; Core remains authority | Adapter only; Core remains authority |
| External federation | Requires separate adapter/protocol work | Candidate capability; verify exact release/profile | Candidate capability; verify exact release/profile |
| Operational footprint | Lowest external service count; Core carries auth lifecycle | Separate service, database, upgrades and monitoring | Separate service, database, upgrades and monitoring |
| Customization | Direct fit, but implementation/security burden stays with project | Evaluate required flows and extension points | Evaluate required flows and extension points |
| Recovery / revocation | Must be proven against GLF-BLK-041 contract | Must be proven end-to-end; provider logout alone is insufficient | Must be proven end-to-end; provider logout alone is insufficient |
| Portability / exit | Avoids external provider lock-in; Core migration remains project responsibility | Export/mapping and replacement drill required | Export/mapping and replacement drill required |
| License / support / platform | Review every library and implementation component | Verify exact release, edition, license and support terms | Verify exact release, edition, license and support terms |

No row is a rating or a selection. Unknown values remain unknown until evidence is collected.

## Required evidence before owner selection

1. A threat model covering credential stuffing, account takeover, provider compromise, issuer/key rotation, token replay, account linking and provider outage.
2. Protocol contract: issuer/audience validation, signing-key rotation, nonce/state, PKCE where applicable, clock skew, token lifetime, logout and revocation propagation.
3. Mapping rules from external subject to immutable GLAFIRA owner ID; no email-address-only identity linking.
4. Owner consent and unlink/revoke UX, plus proof that provider removal does not orphan or transfer GLAFIRA ownership.
5. Recovery compatibility with the owner-approved recovery-key policy in GLF-BLK-041.
6. Reproducible deployment, backup/restore, upgrade, rollback and security update evidence for each concrete candidate.
7. Artifact-specific license, edition, dependency, notice and provenance audit.
8. Operational comparison: resource use, availability, backup burden and support burden under the same test profile.

## Evaluation sequence

- Keep Core-owned identity as the no-external-provider baseline.
- Evaluate Keycloak and Authentik against the same adapter contract and threat model only if the owner confirms an external IdP use case.
- Run a replacement/removal drill and verify unchanged GLAFIRA owner/device/permission state.
- Present measured evidence and unresolved trade-offs for owner decision. Do not infer selection from a recommendation.

## Recommendation (not a decision)

Retain Core-owned identity as the default and treat Keycloak and Authentik as optional external authentication/federation candidates. Do not add an external IdP merely to centralize GLAFIRA authority: that authority already belongs to Core. If an external integration is later requested, compare both candidates using the same deployment, recovery, revocation and exit tests.

## Consequences

**Positive:** preserves the single-authority model, keeps Stage 1/2 independent of an external service and makes provider replacement testable.

**Trade-offs:** Core-owned identity retains project responsibility for authentication lifecycle; external IdPs add deployment, upgrade, backup and integration burden.

## Approval

- Owner decision: Pending.
- Selected option: None.
- Provider: Not selected.
- Implementation authorization: Not granted.
- Decision date: Not assigned.

## Governance boundary

This is a comparison proposal only. No provider, protocol profile, edition, SDK, library or dependency is selected. No code, workflow, RRS, WS13–WS16 or Voice changes. GLF-BLK-041 remains Proposed; it must not be marked REGISTERED by this draft. No production-readiness claim.
