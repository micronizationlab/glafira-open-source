# 06. Identity & Security

**Status: draft; security architecture requires independent review.** Establishes identity, authorization, data protection, execution isolation and security operations.

## Packages
06.01 Identity — user/device registration, trusted devices, sessions.
06.02 Authorization — roles, agent/tool permissions, sensitive-action approval.
06.03 Data protection — encryption, secrets, local storage, key rotation/recovery.
06.04 Execution security — isolation, prompt-injection defenses, filesystem/network boundaries, audit trail.
06.05 Security operations — threat model, vulnerability management, incident response and security testing.

## Candidate research
[Keycloak](https://github.com/keycloak/keycloak), [Authentik](https://github.com/goauthentik/authentik), [OpenBao](https://github.com/openbao/openbao), [OPA](https://github.com/open-policy-agent/opa), [Casbin](https://github.com/casbin/casbin), [age](https://github.com/FiloSottile/age).

Audit least privilege, local deployment, attack surface, key recovery, supply chain, license and maintainability.
