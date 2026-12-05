# Owner Policy and Micro-Intelligence

**Status:** architecture specification; no executable policy engine is claimed.
**Scope:** owner-governed product behavior, deterministic decision flow and autonomy controls across Android, Server Desktop and server-hosted Mother.
**Authority:** owner-approved Stage 1 topology in ADR-0006/0007; product boundaries in PRODUCT_TOPOLOGY.md.

## 1. Purpose

GLAFIRA is not merely a language-model interface. Deterministic micro-intelligence must continue to perform supported workflows when every LLM provider is unavailable. Models may help interpret ambiguous requests or generate proposals, but they are optional reasoning/generation providers and never the source of authorization.

The owner is the source of GLAFIRA's product behavior policy. Policy must be explicit, versioned, inspectable and owner-editable. A developer-authored product preference or arbitrary prohibition must not silently become an owner decision.

## 2. Policy authority and external constraints

Keep three categories separate:

1. **Owner policy:** what GLAFIRA is permitted or expected to do for this owner, service, device, workspace and task.
2. **Mandatory technical constraints:** operating-system permissions, application sandboxing, device/key-store capabilities, network boundaries, cryptographic requirements and unavailable platform APIs.
3. **Applicable legal constraints:** the law and regulatory profile configured by the owner for the deployment jurisdiction, interpreted through the deployment's approved compliance process.

Technical or legal constraints are not misrepresented as the owner's product preferences. Owner policy cannot override OS permissions, cryptographic limits or applicable law. The runtime must not infer a legal jurisdiction from IP address, SIM, locale or timezone; the deployment jurisdiction is explicit configuration with provenance.

## 3. Policy object

Every executable capability decision is evaluated against a versioned policy object containing, at minimum:

- policy ID, version, effective time and owner-controlled revision;
- subject: owner, service identity, enrolled device or approved agent;
- capability ID and version, service/connector ID and exact target/resource scope;
- permitted operations and data classifications;
- autonomy level and confirmation rule;
- limits: time window, request count, monetary/resource budget, rate and concurrency;
- offline behavior and whether queueing is allowed;
- applicable jurisdiction/compliance profile reference;
- expiry/revocation state and audit requirements.

Policy changes are versioned and auditable. Each durable task records the policy version and decision reference used at authorization time. A later policy change does not silently rewrite the historical reason for an earlier decision; revocation and emergency-deny rules still apply at execution time.

## 4. Autonomy levels

Autonomy is configured per capability, service and target, not as one global on/off switch.

| Level | Meaning | Runtime behavior |
|---|---|---|
| Disabled | Capability is unavailable by owner policy | Do not execute or queue |
| Observe | Read/inspect only | Return facts and evidence; no side effect |
| Recommend | Prepare a proposed action | Wait for an allowed execution path |
| Bounded execute | Execute allow-listed low-risk actions within explicit scope and limits | No blanket confirmation when policy permits; verify postconditions |
| Delegated workflow | Run a named multi-step workflow under an explicit owner grant | Enforce target, time, budget, step and revocation limits; stop at an unapproved boundary |

A delegation is scoped to named capabilities, services, targets, limits and an expiry/revocation mechanism. It is not blanket permission for future unrelated actions.

These levels are a policy vocabulary, not pre-granted permissions. Exact defaults and per-capability mappings remain owner-controlled; the presence of a level in this specification does not enable an action or create an implicit delegation.

## 5. Confirmation and risk

Do not require confirmation for every action by default. The owner policy selects confirmation by capability and context. The policy evaluator considers impact, reversibility, external visibility, data sensitivity, financial/legal consequences and whether the operation can be safely undone.

High-impact, financial, legal, destructive, security-sensitive or materially irreversible actions require explicit owner approval by default unless a narrower, explicit owner delegation already covers that exact class of action and the applicable technical/legal boundary permits it. A model's confidence or recommendation is never an approval.

Approval is bound to the exact action, target, arguments, policy version and expiry. A changed target or materially changed arguments require a new decision. An approval for one operation is not reusable as a general grant.

## 6. Deterministic policy evaluation

The decision path is:

1. Resolve the authenticated subject and requested capability.
2. Validate capability version, input schema, target and preconditions.
3. Check platform availability and OS-level permissions.
4. Apply configured legal/compliance constraints.
5. Evaluate owner policy, autonomy level, scope and limits.
6. Determine whether confirmation is required; verify an exact, unexpired approval if so.
7. Check resource, rate, concurrency and time budgets.
8. Return a typed decision: allow, allow-with-constraints, require-confirmation, deny, unavailable or pending.
9. Execute only through the registered capability adapter.
10. Verify postconditions and record evidence without secrets.

Every non-allow decision includes a stable reason code and a user-readable explanation. An unavailable platform capability is not reported as a policy denial; a policy denial is not reported as a technical failure.

## 7. Model boundary

LLM output is untrusted input. A model may propose a typed intent, plan or tool request. The deterministic runtime must validate the schema, target, capability, policy and preconditions before execution. Model output cannot grant or widen permissions, create or modify owner policy, reveal secret values, bypass OS prompts/authentication/rate limits/approval gates, or mark a task complete without verified execution evidence.

No LLM is required for deterministic commands, schedules, typed workflows, retries, local device capabilities or API adapters.

## 8. Stage 1 offline boundary

Stage 1 has Android and Server Desktop as authenticated clients of one server-hosted Mother Core. There is no local authoritative Mother Core on either client.

Permitted device-local capabilities may continue on the device when the server is unavailable, subject to local OS permissions and owner policy. Shared identity, shared policy, durable global tasks, server memory and server-only API operations remain server-dependent. Those operations become visibly pending or unavailable and resume only under their declared idempotency, authorization and expiry rules. A client must never promote local cache or a queued request into shared-domain authority.

## 9. Audit and inspection

For each decision retain the capability/policy version, subject, target reference, decision result, reason code, confirmation reference where applicable, execution result and evidence reference. Do not store raw secrets, private keys, unrestricted page content or unnecessary personal data in the audit record.

The owner can inspect effective policy, active delegations, limits, denials, approvals and revocations. A policy editor must show the difference between owner rules and mandatory platform/legal constraints.

## 10. Related specifications

- [Deterministic Micro-Intelligence Runtime](MICROINTELLIGENCE_RUNTIME.md)
- [Secret Manager and Credentials](SECRET_MANAGER_AND_CREDENTIALS.md)
- [Device and Browser Automation](DEVICE_AND_BROWSER_AUTOMATION.md)
- [API Integration Gateway](API_INTEGRATION_GATEWAY.md)
- [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md)
- [Task Queue Contract](TASK_QUEUE_CONTRACT.md)
- [Stage 1 Product Topology](PRODUCT_TOPOLOGY.md)

**Implementation status:** specified only. No policy engine, autonomy controller or owner policy editor is claimed as implemented.
