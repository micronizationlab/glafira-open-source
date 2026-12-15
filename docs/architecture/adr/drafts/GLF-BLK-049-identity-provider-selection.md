# ADR draft — GLF-BLK-049 Identity provider selection for GLF-BLK-041

- Status: Proposed — owner selection recorded; evidence and implementation gates remain
- Date: 2026-12-15
- Related: GLF-BLK-041 identity authority, enrollment and recovery; ADR-0010, ADR-0013, ADR-0016

> Separate provider-selection study. This ADR does not amend the authority contract or select an identity provider.

## Context and decision boundary

GLF-BLK-041 establishes one GLAFIRA domain authority: the server-hosted Mother Core. It owns GLAFIRA owner/device lifecycle, sessions, permissions, revocation and operation authorization across all authenticated clients. Windows Core Lite is a development/test harness only and never an identity authority. An identity provider, if adopted, may authenticate an external principal or provide federation only; it must not become a competing GLAFIRA authority.

The prior owner decisions state that an external IdP is not required for Stage 1 or Stage 2. External IdP integration is optional, only on owner request, and requires a separate decision. This draft evaluates the alternatives without reversing that decision.

## Decision

**Owner-selected option (2026-12-15): Core-owned identity.**

- **Selected:** Core-owned GLAFIRA identity, with Core retaining the complete owner/device/session/permission/revocation and operation-authorization authority.
- **Rejected:** Keycloak and Authentik. An external identity provider is not required and is not to be introduced for this design.
- **External IdP adoption:** Not selected; no external IdP integration is authorized.

The alternatives below remain in the historical comparison for traceability only. They are not open candidates for re-selection unless the owner explicitly reopens this decision.

1. **Core-owned identity (selected)** — native owner authentication and credential lifecycle inside Core, using established cryptographic libraries and reviewed protocols rather than inventing cryptography.
2. **Keycloak (rejected)** — external identity/federation service; not required.
3. **Authentik (rejected)** — external identity/federation service; not required.

This selection fixes the architecture direction. It does not waive the threat-model, protocol, recovery, implementation review or exact-library/license evidence gates below.


## Non-negotiable invariants

- Core remains the only GLAFIRA authority for owner, device enrollment, permission grants, session acceptance, revocation and operation authorization.
- Provider assertions are authentication inputs, not permission grants. Core maps a verified external subject to an explicitly owner-approved GLAFIRA owner identity.
- Provider outage, deletion, compromise, misconfiguration or timeout fails closed; no implicit local fallback or authority transfer.
- The Mother Core authority must operate without an external IdP unless the owner separately opts in. Core Lite harness tests must not create an alternate identity authority.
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

## Owner selection and implementation conditions

The owner selected Core-owned identity on 2026-12-15. Keycloak and Authentik are rejected and must not be re-proposed as default alternatives. Core remains the sole GLAFIRA authority.

Implementation remains subject to the security and recovery evidence in this ADR, the existing owner/device/session contract, and separate review of any exact cryptographic library or protocol profile. This ADR does not authorize a new dependency, custom cryptography, or a change to the existing authentication contract.

## Consequences

**Positive:** preserves the single Mother Core authority independent of an external identity service and makes any optional federation adapter replaceable.

**Trade-offs:** Core-owned identity retains project responsibility for authentication lifecycle; external IdPs add deployment, upgrade, backup and integration burden.

## Approval

- Owner decision: Recorded — 2026-12-15.
- Selected option: Core-owned identity.
- Rejected options: Keycloak; Authentik.
- External IdP: Not required; not selected.
- Implementation authorization: Subject to the security, recovery and compatibility gates in this ADR; no new dependency is authorized by this selection alone.
- Decision date: 2026-12-15.

## Governance boundary

The owner selection is fixed: Core-owned identity. Keycloak and Authentik are rejected; do not reselect or add an external IdP unless the owner explicitly reopens the decision. GLF-BLK-041's broader registration state is not changed by this ADR update. No cryptographic library, protocol profile or dependency is newly approved. No code, workflow, RRS, WS13–WS16 or Voice changes. No production-readiness claim.
