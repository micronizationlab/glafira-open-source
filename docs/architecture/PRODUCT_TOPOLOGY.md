# GLAFIRA Product Topology

**Status:** canonical product boundaries; scope and platform decisions are governed by ADR-0003, ADR-0006 and ADR-0007.
**Active delivery scope:** WS00–WS12 for the Android + Mother first stage. **WS13–WS16 are frozen until v1.0.**

This document is the single reference for the five GLAFIRA product groups. Android and iOS are two platform deliverables of one Mobile product group.

## Current Android + Mother Desktop test-profile override

For the current Stage 1 acceptance configuration, use only GLAFIRA Android on the phone and GLAFIRA Mother Desktop on Windows. Each has its own local core and SQLite; Bridge connects them. No third separately deployed GLAFIRA Server is required for Stage 1. This current topology is normative under [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md). [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md) defines future local, LAN and server deployment profiles for the same Python Core; a separately deployed Server is a supported future profile, not a separate codebase or a Stage 1 dependency.

## Five product groups

| Product | Form | Primary user | Owns | Explicitly does not own |
|---|---|---|---|---|
| GLAFIRA Mobile | Android and iOS apps | Individual user | Personal interaction, local-first assistant, local personal memory, local task queue, device permissions and approvals | Mother administration, global task truth, Agent host privileges |
| GLAFIRA Desktop | Windows user application | Individual user | Desktop interaction, local files and workflows, user-level device/task views | Mother administration, privileged infrastructure configuration |
| GLAFIRA Mother | Server platform/process | Owner and authorized services | Shared server coordination, durable server tasks, device registry, policy enforcement, server model/tool adapters, authoritative domain services assigned to Mother | Windows GUI administration; local node execution delegated to Agent |
| GLAFIRA Mother Console | Separate Windows admin application | Mother administrator/operator | Privileged Mother configuration, monitoring, backup/restore operations, deployment/update control, Agent inventory and revocation | Ordinary user chat, personal assistant client role, arbitrary host command execution |
| GLAFIRA Agent | Installable node runtime for approved Windows/Linux/server targets | Node owner/operator; Mother scheduler | Local bounded execution, node health/capability reporting, resource enforcement, isolated workspace, signed result submission | Global task ownership, identity authority, permission issuance, ledger mutation, self-granted privileges |

## Interaction model

1. Mobile and Desktop are peer user clients. Both can perform supported local work when Mother is unavailable.
2. Mother is an optional escalation and coordination tier. Basic local interaction must not depend on a server connection.
3. Mother Console uses a dedicated privileged API and administrator identity. It is not a privileged mode of Desktop.
4. Agent enrolls as a distinct node identity. Mother assigns signed, scoped, expiring task manifests; Agent validates the signature, local policy, consent and resource budget before execution.
5. Mother owns the durable shared task lifecycle. Agent owns only local execution state and evidence for the assigned attempt.
6. Agent reports results to Mother using idempotent submission. A revoked, expired or disconnected Agent cannot accept new privileged work; already-running work follows explicit cancellation/reconciliation policy.
7. Mobile/Desktop may request pause or revocation through authorized APIs; they do not open arbitrary shells on Agent nodes.
8. Mother Console displays operational metadata by default. Private prompts, personal memory and customer dossiers are excluded unless a separate permission and audited purpose explicitly allow access.

## Product identity and trust separation

- Each product has its own application/runtime identity, release artifact, update policy and capability manifest.
- User sessions, administrator sessions, server service identities and Agent node credentials are distinct.
- Mother Console is least-privileged by default; elevation/step-up is required only for sensitive operations.
- Agent's OS-specific privileged adapters are isolated from its protocol and task parser.
- The first Agent release target OS set must be explicitly approved; a Windows implementation does not imply Linux support.

## Product-to-workstream ownership

| Product | Primary WS responsibilities |
|---|---|
| Mobile | WS02 local inference adapter, WS03 personal memory, WS04 local task queue, WS06 device-side enforcement, WS07 pairing client, WS08 local backup/restore, WS09 mobile UI, WS10 capture/playback, WS11 local telemetry, WS12 mobile release |
| Desktop | WS02 local inference adapter, WS03 local user knowledge, WS04 local task queue, WS05 local integrations, WS06 user/device security, WS07 bridge client, WS08 local backup/restore, WS09 user UI, WS10 desktop voice, WS11 telemetry, WS12 desktop release |
| Mother | WS01 orchestration, WS02 server inference gateway, WS04 durable shared workflows, WS05 shared connectors, WS06 identity/policy authority, WS07 transport/control plane, WS08 server data/recovery, WS11 service observability, WS12 server deployment; WS13–WS16 frozen until v1.0 |
| Mother Console | WS05 admin API client, WS06 privileged operator identity, WS07 secure admin connection, WS08 Mother backup/restore controls, WS09 admin UI, WS11 operational dashboards, WS12 deployment/update administration |
| Agent | WS01 task protocol adapter only (not global planner), WS02 optional local inference capability, WS04 assigned-attempt execution only, WS05 allow-listed tools, WS06 node identity and local policy enforcement, WS07 authenticated node channel, WS08 task-artifact handling only, WS09 headless configuration/status, WS11 node telemetry, WS12 signed install/update |

## Non-goals and rollout

These boundaries do not require five independently deployed services or one service per WS. Mother starts as a modular monolith; Agent is a separate runtime because it executes on a separately administered node. Mobile/Desktop/Console are distinct apps. WS13–WS16 are frozen and out of active scope until v1.0; archived specifications do not authorize implementation.

See [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md), [Agent Security and Lifecycle](AGENT_SECURITY_LIFECYCLE.md), [Backup and Restore Verification](BACKUP_RESTORE_VERIFICATION.md) and [Performance Benchmark Plan](PERFORMANCE_BENCHMARK_PLAN.md).


## Authority clarification from follow-up audit 01

Mother/Core is authoritative for shared/network domains: user/account identity, device enrollment and revocation, sessions/access grants, global task state, trust policy, token ledger (only if approved), and VPN entitlements. Bridge authenticates/transports/versioned messages and sync metadata; it does not grant those authorities. Clients may keep user-controlled local memory, preferences and bounded offline work, but cannot self-approve network, economic or privileged operations. Cached server state must expose freshness and cannot override revocation/expiry.

Identity, device, session, wallet/ledger, VPN entitlement/profile and agent role/capability are separate entities with independent identifiers, scopes and lifecycle. See ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md.


## Five-plane system architecture (owner clarification)

The five product groups above sit within five logical architecture planes. These planes are responsibilities and contract boundaries, not a requirement to deploy five independent services.

| Plane | Responsibility | Boundary |
|---|---|---|
| **GLAFIRA Core** | Brain, orchestration, identity and policy authority, durable task decisions, authorization and audit | Owns shared/network authority; delegates transport, model execution and node work |
| **Bridge** | Secure exchange between devices and server: pairing, authenticated transport, synchronization and delivery | Transports versioned messages; does not become a policy or ledger authority |
| **Clients — Android / Desktop / iOS** | User interaction, local permissions, status, approvals and bounded local capabilities | Lightweight user clients with platform-appropriate local cores/capabilities; Android is first implementation target, Desktop follows by role, iOS is frozen until Android/Core acceptance |
| **Intelligence Center** | Model routing, model/runtime adapters, knowledge and retrieval, evaluation and quality measurement | Supplies intelligence capabilities to Core and clients through versioned interfaces; model output cannot grant permissions |
| **Commercial Network** | Token ledger/economy, VPN entitlements/services, billing/payment integration and B2B commercial interfaces | Separate commercial domain with its own ledger, entitlements, authorization, audit and legal/security gates |

### Relationship between planes and product groups

- GLAFIRA Core is the policy/orchestration authority; it may initially run as a modular monolith.
- Bridge is a logical subsystem and secure protocol boundary; it is not another user-facing product.
- Android, Desktop and iOS are clients, not independent sources of truth. Their local-only user data and offline behavior remain explicitly user-controlled.
- Intelligence Center is a logical capability plane, not a synonym for Core and not necessarily a separately deployed service in the first release.
- Commercial Network is a logical product/domain plane. Token, VPN, billing and B2B concerns must not be embedded as client-side business authority or mixed into model inference.
- Mother Console remains a separate privileged administration application from the five logical planes and must not be conflated with an ordinary client.

The initial vertical slice uses only the minimum interfaces required across these planes. Do not implement all five as separately deployed microservices. See `ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md` for delivery gates and unresolved approvals.



## Owner requirements: Intelligence Center and Commercial Network

The Intelligence Center owns model routing, knowledge access and evaluation. The Commercial Network owns token ledger, VPN entitlements, billing/payment adapters and B2B commercial interfaces. Neither plane may grant itself authority: Core policies gate model/tool execution and commercial side effects.

Model placement policy and candidate profiles are consolidated in [Architecture Audit 02](ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md). Local Android candidates are Qwen2.5 0.5B/1.5B/3B Instruct GGUF Q4_K_M with llama.cpp and a 1024–2048 context budget; Primary is 1.5B, Low-end 0.5B, High-end 3B. Output is schema-validated JSON plus short text. Server candidates are specialized by coding/general/reasoning tasks. Small tasks prefer Android local; medium tasks use server quantized models; heavy tasks use server full models or evaluated LoRA; external APIs remain optional premium/fallback routes with explicit egress policy.

Agent permissions are centrally enforced by Core at execution time. The VPN Agent may read its entitlement but cannot spend tokens; OSINT Bot is limited to public/authorized sources and cannot access private personal data; Procurement Bot may read scoped sales/stock but price changes require exact approval; Code Bot may edit only its assigned sandbox and cannot run arbitrary commands.


See [Agent Permission Matrix](AGENT_PERMISSION_MATRIX.md) for the owner-defined VPN, OSINT, Procurement and Code agent scopes and explicit denies.

## Owner-approved Mother operating boundary

For the current integration-test profile, the owner has explicitly selected **GLAFIRA Android + GLAFIRA Mother Desktop**, with a small local Mother core inside Mother Desktop. This is not a deployment of the separately described server-side Mother platform and does not require a third GLAFIRA Server application. See the current test topology section and [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).

The broader server-side Mother and Mother Console descriptions in this document remain target/future product boundaries. They must not be used to silently reinterpret the current Mother Desktop test app as a thin client for a separate server or to introduce an unapproved third process.

For the current pair, Mother Desktop is authoritative for conflicts only on data explicitly designated as shared/synchronized. Android continues local operation while Mother Desktop is unavailable and retains its own local-only data. Queue, journal, retention and reconciliation rules are normative in ADR-0005. The server-side Mother authority model may apply to a future separately approved deployment, but it does not override the current test-pair decision.

Cross-device file transfer remains separate from memory synchronization. Do not infer automatic file-byte replication from the memory change feed.

Mother coordinates only owner-approved agents and capabilities. It may propose new agents, roles and scopes, but creation and activation require owner approval. Temporary restriction is permitted to contain a security threat; ordinary disablement or removal requires owner approval. Performance scores are evidence-based decision support and cannot silently alter agent permissions or roster membership. See `AGENT_PERMISSION_MATRIX.md` and `AGENT_SECURITY_LIFECYCLE.md`.


## Current integration-test topology — owner decision 20–32 (2026-12-04)

The product-group map above describes the broader target product family; it is not the deployment manifest for the current integration test. The current test deployment contains exactly two applications:

1. **GLAFIRA Android** on the phone, with its own mobile core/runtime and local SQLite.
2. **GLAFIRA Mother Desktop** on the Windows laptop, with its own small local Mother core/runtime and local SQLite.

They communicate directly through Bridge using REST + WebSocket. No third, separately deployed GLAFIRA Server application is required or included in this current test pair. Do not infer that the separately described GLAFIRA Mother server product is running merely because Mother Desktop is present. Likewise, do not conflate GLAFIRA Mother Desktop with the separately described Mother Console or user-facing GLAFIRA Desktop; their product boundaries require their own accepted specifications.

For this test pair, Android remains locally operational while the laptop is off. Mother Desktop is authoritative for conflicts only on data explicitly designated as shared/synchronized; Android-only local data remains local. The detailed queue, retention, notification and automatic-sync rules are normative in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md). A future separately deployed Mother server or additional device topology requires a separate explicit deployment/authority decision.
