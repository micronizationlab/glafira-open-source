# Agent Permission Matrix

**Status:** owner-provided least-privilege baseline; exact scopes and enforcement adapters require implementation and security tests.
**Authority:** GLAFIRA Core / WS06. A role name or model prompt is never an authorization grant.

## Enforcement rules

- Deny by default. Each agent has a distinct workload identity, short-lived credential, resource scope and capability manifest.
- Check the exact action, resource, tenant, arguments, policy version, expiry and revocation state at execution time.
- Approval is bound to the exact action, arguments and target, with actor and expiry. A generic “approved” flag is insufficient.
- Enforce policy both in Core and at the local execution boundary where the agent runs.
- Denied, expired, replayed and privilege-escalation attempts are audited.
- Agents cannot issue credentials, expand their own scopes, delegate authority or modify policy.
- Read access is also scoped and audited where it exposes sensitive business or personal data.

## Role matrix

| Agent | Allowed scopes | Explicit denies / approval gates |
|---|---|---|
| VPN Agent | `vpn.entitlement.read:self`, `vpn.profile.status.read:self` | No `ledger.spend`, `ledger.post`, entitlement issue/extend/revoke, key export or arbitrary network administration |
| OSINT Bot | `osint.source.read:public`, approved source adapter scopes | No private personal data, leaked data, credentials, private accounts, private user memory or unauthorized source access |
| Procurement Bot | `sales.read:assigned_tenant`, `inventory.read:assigned_tenant` | No price changes, order placement, refunds, supplier changes or payment execution without exact action approval and policy |
| Code Bot | Read/write in assigned repository worktree or sandbox; approved build/test capabilities | No arbitrary shell, host escape, unrestricted filesystem/network, secret access, privileged deployment or unreviewed production side effects |

## Special boundaries

- **VPN:** entitlement is a Core-authoritative object separate from token balance. Reading entitlement does not grant spending rights.
- **OSINT:** public source access is purpose-bound. Candidate/person reports require a separate lawful-purpose workflow; OSINT Bot cannot access private personal data by default.
- **Procurement:** price changes require exact approval, including product, old/new price, tenant, effective time and expiry. Approval does not authorize unrelated changes.
- **Code:** write access is limited to an assigned sandbox/worktree. Build/test execution uses a finite allowlist of named tools and resource budgets; “write code” does not imply arbitrary command execution.

## Required negative tests

For each role, prove denied actions fail even if requested by the model, injected through retrieved content, replayed with a prior approval, or invoked after expiry/revocation. Test cross-tenant access and path traversal. Verify that an approval for one target/argument set cannot be reused for another.

## Owner-governed agent lifecycle and performance

- **Creation:** only the owner may create or authorize creation of a new AI agent, including a temporary agent. Mother may prepare a proposal, role description, capability manifest, risk assessment and justification; proposal does not create an identity or grant access.
- **Roles and scopes:** Mother may recommend roles and permissions, but the owner must approve them before activation. Core enforces the approved role/capability set at execution time. Agents cannot create agents, change their own roles, expand scopes, delegate authority or modify policy.
- **Assignment:** Mother may select and schedule work among already approved agents, within their approved capabilities, project/data boundaries, resource budgets and expiry. Assignment is not permission expansion.
- **Emergency restriction:** Mother may temporarily suspend task acceptance or restrict a suspected compromised agent to contain an active security threat. Record the trigger, evidence, exact restriction, time and review state. This containment measure is not permanent disablement or deletion.
- **Ordinary disablement/removal:** disabling, retiring, replacing or deleting an agent outside emergency containment requires owner approval. Revocation of credentials remains immediate when the owner authorizes it or when a narrowly scoped security containment rule requires temporary denial pending owner review.
- **Performance rating:** maintain a traceable, evidence-based rating from verified task outcomes: correctness/quality, reliability, speed/latency, deadline adherence and frequency/severity of errors. Retain the underlying measurements, task class, environment and reviewer evidence. Do not rank agents solely by self-reported metrics.
- **No automatic privilege changes:** ratings may inform routing, monitoring and recommendations, but must not silently create agents, alter roles/scopes, disable agents or remove them. Such changes follow the owner-approval rules above.
- **Disagreement handling:** Mother compares arguments, competence and source reliability; an independent reviewer may be assigned. Escalate unresolved material disagreements or owner-reserved decisions with evidence and competing positions.

Performance ratings are decision-support data, not a substitute for per-action authorization, deterministic validation, tester independence or appeal/review.
