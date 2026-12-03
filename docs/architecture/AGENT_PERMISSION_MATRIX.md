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
