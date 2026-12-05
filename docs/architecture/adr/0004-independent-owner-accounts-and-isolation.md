# ADR-0004: Independent owner accounts and personal GLAFIRA environments

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Related decisions:** ADR-0001, ADR-0002, ADR-0003
- **Scope:** GLAFIRA Open Source repository only

## Context and requirements

GLAFIRA Open Source is an owner-controlled AI environment intended to be usable by different people in their own deployments. The product must make ownership, privacy and authority boundaries explicit. The repository's project vision and master architecture do not define a shared organization or team-workspace product.

This decision belongs only to GLAFIRA Open Source. It does not import architecture, code, dependencies, terminology or implementation assumptions from the separate GLAFIRA AI HUB project.

## Decision

The owner selected **independent owners**.

- GLAFIRA may be used by many different owners, but each personal GLAFIRA environment has exactly one owner authority.
- Each owner's identity, profile, projects, memory, settings, provider credentials, vault/secrets, integrations, permissions, approvals, audit records and backup/recovery material are private to that owner.
- Different owners operate independent GLAFIRA environments. There is no shared organization, team workspace, shared project, cross-owner task delegation or cross-owner data access in the base product.
- A device or client may be paired with an owner's environment only through that owner's explicit authenticated authorization. Pairing does not transfer ownership or grant access to another owner's data.
- Roles and agents operate only within the permissions granted by their own owner. They cannot grant themselves or another owner access.
- Any future collaboration between owners requires a separate owner-approved ADR defining explicit consent, identity, least-privilege membership, data isolation, revocation, audit and recovery behavior. It must not be introduced implicitly through Bridge, integrations, synchronization or an external service.

This ADR defines an ownership boundary. It does not select an authentication provider, database, tenancy technology, deployment topology or synchronization protocol, and it does not claim that account isolation is already implemented.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Decision |
|---|---|---|---|
| Independent owners and private personal environments | Clear ownership; small trust boundary; no accidental sharing; compatible with owner-controlled deployments | Collaboration between owners is unavailable in the base product | **Selected** |
| Shared organizations, teams and projects | Enables collaborative workflows and shared administration | Requires a substantially larger membership, RBAC, consent, revocation, audit, recovery and cross-tenant security model | Not selected for the base product |
| Defer the ownership boundary | Avoids an immediate product constraint | Leaves privacy, account isolation and authority ambiguous during implementation | Rejected |

## Component and license evidence

- No third-party component, identity provider, database, framework or license is selected by this ADR.
- Existing technology and license decisions remain governed by their own ADRs and the repository's dependency/license review process.

## Consequences

### Positive
- The base product has a clear one-owner authority boundary.
- Different users can operate independent deployments without requiring a shared tenant or organization model.
- Product scope avoids prematurely implementing team membership and cross-owner sharing.

### Negative / trade-offs
- Shared projects and collaborative work between different owners are unavailable unless a later ADR explicitly adds them.
- Import/export or transfer between owners must be an explicit owner-controlled operation, not implicit shared access.

### Security and privacy
- Every persistent resource and sensitive operation must remain bound to its owning identity/environment.
- Client pairing, local-network reachability, integrations and agent roles are not proof of authorization.
- Secrets, memory, audit records and backups must not cross owner boundaries.
- Revocation of a device or credential must not require access to another owner's environment.

### Accessibility and platform behavior
- The ownership model is platform-neutral and does not prescribe a particular UI or authentication flow.

### Performance, resource use, and cost
- This ADR does not select a paid hosting provider or third-party identity service. It does not remove the Stage 1 requirement for server-hosted Mother runtime infrastructure established by the canonical topology.
- Isolation mechanisms must be enforced by the authoritative server service and tested at the API/data boundary. Client-local state and UI filtering are not tenant isolation controls.

## Validation and acceptance criteria

Before implementation is considered complete, provide evidence that:
- two separately configured owners cannot read or mutate each other's projects, memory, secrets, settings, task records, audit data or backups;
- a client paired to one owner cannot access another owner's environment by changing a local identifier or endpoint;
- agent/tool authorization is checked at execution time and cannot be widened by model output;
- revocation and recovery preserve owner isolation;
- tests cover unauthorized cross-owner access and fail closed.

This ADR is a target architecture decision, not implementation or test evidence.

## Migration and exit strategy

- Existing single-owner/local deployments can retain their owner boundary; no shared-organization migration is required.
- If collaboration is later approved, introduce it as an explicit additive model with separate authorization and data-isolation contracts. Do not weaken the independent-owner default.
- Revisit this decision only through a new owner-approved ADR.

## Approval

- **Owner decision:** Independent owners; each owner has a separate private GLAFIRA environment. Shared organizations, teams, projects and cross-owner access are excluded from the base product.
- **Decision date:** 2026-12-04
- **Conditions:** implementation must satisfy the security and isolation acceptance criteria above.
