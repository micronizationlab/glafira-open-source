# GLAFIRA Android ↔ Windows Mother Core Lite responsibility contract

**Status:** Stage 1 responsibility summary; implementation status is tracked separately.

**Normative decisions:** [ADR-0010](adr/0010-stage1-authority-model.md) through [ADR-0016](adr/0016-stage1-owner-authentication-cryptography.md), especially ADR-0010 (authority/topology), ADR-0011 (Core Lite profile), ADR-0012 (offline synchronization), ADR-0013 (pairing and device sessions), ADR-0014 (Model Router boundary), ADR-0015 (component policy) and ADR-0016 (owner authentication). API/Bridge and domain contracts remain authoritative for wire formats and operation-specific permissions.

> **STAGE 1 TOPOLOGY — OWNER-ACCEPTED.** The owner-operated Windows PC hosts Mother Desktop (Tauri 2 + React/TypeScript), a separate Python 3.12/FastAPI Core Lite process and its SQLite database. GLAFIRA Android is an authenticated client connected through the Bridge. Core Lite is the sole authority for shared/project data, shared task lifecycle, device enrollment, permissions, accepted operations and durable receipts. There is no mandatory rented server, hosted database or automatic authority failover. **STAGE 2** may move shared authority and persistence to full Mother Core/PostgreSQL behind the same domain and operation semantics.

The capabilities below are responsibility boundaries and acceptance targets, not claims that every feature is implemented.

## 1. Runtime and authority boundary

### Windows Mother Desktop and Core Lite

- Mother Desktop is the user-facing Windows shell and control surface. It is not a second business-logic authority.
- Core Lite owns shared state, domain rules, owner/device identity, sessions, permissions, task lifecycle, accepted operation receipts and audit records.
- Core Lite owns the SQLite database and is the only process that writes authoritative shared data.
- Core Lite must start and remain useful without an LLM, PostgreSQL, Redis, Docker, GPU or paid service.
- The local Model Router may use an explicitly configured local adapter such as llama.cpp. No silent cloud fallback, automatic provider egress or model-generated authorization is allowed.
- The Desktop shell communicates with Core Lite over the native loopback boundary. The Android client is intended to reach Core Lite through the authenticated Bridge over the owner's local network; exact endpoints and transport details belong to the API/Bridge contracts. The Core Lite listener remains loopback-only until the ADR-0013 TLS transport with pairing-time certificate/key pinning is implemented and verified. LAN exposure is not authorized before that gate passes.

### Android client

Android owns only:
- device-local owner vault material protected by Android Keystore;
- private notes/drafts and device settings;
- permitted local files and Android OS-authorized device state;
- presentation/navigation state and freshness-bounded read-only cache;
- a bounded durable outbox for operations explicitly allowed by their owning contracts.

Android is not a second Core. Local cache, drafts and queued operations do not become shared authority merely because they exist on the device. A shared mutation becomes authoritative for all clients when Core Lite validates and durably commits it. Android keeps its outbox item pending until it independently verifies the durable acknowledgement; a lost ACK does not undo a Core Lite commit.

Python and the Python interpreter are not packaged in the Android application. Kotlin is the native application boundary; Jetpack Compose is the intended presentation layer, not a replacement for Android platform services.

## 2. Responsibility matrix

| Capability | GLAFIRA Android | Windows Mother / Core Lite |
|---|---|---|
| Owner/device identity | Device-bound key material, pairing UX, local session signals and protected local state | Owner profile, device registry, session issuance/validation, permission policy, audit and revocation |
| Pairing | Scan/confirm QR and protect device credentials with Android Keystore | Create/validate pairing challenge, enroll device, issue scoped session and record trust state |
| Shared project data | Authenticated reads; submit only explicitly allowed typed operations | Sole authority; validate and durably commit shared changes |
| Shared tasks / task queue | Render safe task metadata; perform only operations granted by a versioned Bridge contract | Own task records, lifecycle, durable state events, authorization and receipts; executor is a separate capability |
| Private notes and drafts | Device-local by default | No access or sync unless a separate owner-approved contract explicitly permits it |
| Offline outbox | Retain eligible operations with stable IDs/idempotency keys; reconcile unknown outcomes | Revalidate session/device/policy; deduplicate; commit operation and receipt transactionally; return durable ACK |
| Local model | Optional installed on-device inference for explicitly local tasks, subject to device resource limits | Local Model Router configuration and inference boundary; no automatic cloud fallback |
| Chat / AI | Future client UX; chat history remains separate from owner memory | Core Lite authority for approved shared chat operations; implementation remains blocked by Proposed ADR-0020 and owner decisions in #522 |
| VPN, payments and other privileged domains | Only typed, explicitly approved native capabilities when their domain contract permits | Authoritative policy and domain transitions; outside this generic Android/Bridge contract unless separately in Stage 1 scope |

## 3. Pairing, sessions and authority

- Pairing uses the approved QR challenge and explicit owner confirmation. Pairing is enrollment, not blanket permission.
- Device sessions are distinct from owner sessions. A device session never inherits owner-only authority or may call an owner-only route.
- Device permissions are default-deny and operation-scoped. Core Lite revalidates the device, session, permission, expiry and revocation at operation acceptance/commit.
- Revoking a device blocks future privileged operations and synchronization. An offline device cannot learn about a new revocation and must reauthenticate before further Core-authoritative work.
- Device identifiers are not secrets and do not replace authentication. Do not use IMEI, serial number, MAC address or other restricted hardware identifiers as persistent identity.
- Store device key material using Android Keystore-backed APIs. Never log keys, session credentials, recovery material or Bridge secrets.

Exact permission names, scopes, claims, API paths and request/response schemas must be defined by their owning contracts. This document does not invent them.

## 4. Offline and reconnect behavior

Internet availability and Windows Core Lite reachability are separate states.

1. **Core Lite reachable:** Android may use authenticated Bridge operations that are explicitly allowed by the current device session and domain contract.
2. **Internet available, Core Lite unreachable:** After local owner unlock, Android may continue local vault access, local settings, private notes/drafts and permitted local files. Personal-phone capabilities additionally require the applicable Android OS permissions. Freshness-bounded cached shared data is read-only. Core-dependent operations remain pending or unavailable.
3. **No internet and no Core Lite connection:** the same permitted local capabilities remain available; eligible Core-bound operations remain in the bounded outbox for later reconciliation.

On reconnect:
- reauthenticate and revalidate the device/session;
- reconcile unknown outcomes with the same operation ID/idempotency key before retrying side effects;
- retain pending operations until a verified durable Core Lite acknowledgement;
- apply authoritative state, tombstones and domain-specific conflict rules;
- label cached/stale data accurately.

The accepted ADR-0012 protocol governs operation identity, at-least-once delivery, durable ACK, tombstones, conflict policy, the 90-day retry/idempotency horizon and the Android 1 MiB configurable outbox/queue-full behavior. No generic last-write-wins, client-wins rule or automatic authority failover is permitted. Queue pressure may block only new operations requiring synchronization; unrelated local application work remains usable.

## 5. Model and data boundary

- Core Lite can run with no model configured. Core startup, pairing, local data and ordinary app operation must not depend on an LLM.
- Model-backed requests use the local Model Router boundary and explicit owner configuration. No automatic cloud fallback, silent external provider use or automatic model download.
- External provider access requires separate explicit owner consent for the specific action and data scope.
- Model output is untrusted. It cannot grant permissions, enroll devices, authorize task execution, mutate shared state or bypass owner confirmation.
- Chat history is separate from persistent owner memory. Automatic memory extraction or RAG ingestion is not authorized.
- Android chat implementation remains blocked until ADR-0020 is accepted, the owner decisions in #522 are resolved, and the corresponding API/Bridge contract is approved. No E2EE dependency, key hierarchy, chat scope or message endpoint is selected by this summary.

## 6. Lifecycle and resource constraints

- Use Android foreground services only for qualifying user-visible work under current Android platform rules, with the required service type, notification and stop/cancel control. Do not keep generic heartbeat or idle-agent work alive.
- WorkManager is best-effort; Doze, battery optimization, network state and OEM policy may delay execution. The outbox and retry protocol must tolerate process death and delayed scheduling.
- Use supported battery/thermal signals to defer optional downloads and non-urgent work. Do not silently disable revocation, security actions or user-visible cancellation.
- Keep caches, pending operations, payloads, logs and network requests bounded. File/attachment transfer is a separate explicit operation with its own authorization, integrity, size, retention and retry rules.
- Do not promise fixed heartbeat intervals or guaranteed background execution.

## 7. Security invariants

1. Windows Core Lite is the sole Stage 1 shared-state authority.
2. Offline Android state never promotes itself to shared authority.
3. Pairing does not grant blanket chat, task-write or owner permissions.
4. Device sessions never become owner sessions.
5. Core Lite revalidates permission, device trust, expiry and revocation when accepting operations.
6. Side effects are typed, scoped, idempotent and auditable.
7. No unrestricted shell, arbitrary code download or model-generated executable command.
8. Secrets and private content are excluded from ordinary logs and operation metadata.
9. Local and Core-authoritative processing are visibly distinguished.
10. Backup/restore, chat E2EE and other domain-specific behavior must follow their own accepted ADRs and contracts.

## 8. Verification matrix

| Area | Minimum evidence |
|---|---|
| Topology | Windows Core Lite + SQLite is the only Stage 1 shared authority; Android cannot promote local state |
| Offline | Local vault/notes/drafts remain usable while Core Lite is unreachable; shared operations remain pending |
| Pairing/identity | QR enrollment, wrong-device/session denial, expiry and remote revocation |
| Synchronization | Duplicate delivery, lost ACK, same-key retry, unknown-outcome reconciliation, tombstone anti-resurrection and queue-full behavior |
| Tasks | Android cannot claim task completion or access worker/lease internals without an explicit contract |
| Model boundary | No-model startup; local adapter only when configured; no silent cloud fallback or secret-bearing prompt |
| Resource lifecycle | Doze, process death, thermal/battery deferral, bounded outbox and cancellation |
| Privacy | No secrets or unauthorized message content in logs, diagnostics, cache or external-provider requests |

## 9. Stage 2 migration and explicit non-goals

Stage 2 may move shared authority from Windows Core Lite/SQLite to full Mother Core/PostgreSQL. The migration must preserve domain semantics, operation IDs, idempotency outcomes, durable receipts, tombstones, device authority and audit provenance. Android remains a client.

This document does not select a hosting provider, server hardware/OS, payment provider, VPN protocol, exact model identities, heartbeat interval, API endpoint, cryptographic suite or device-trust scoring formula. Those require separate evidence, owner approval and, where applicable, a dedicated ADR and contract.

Historical server-hosted Mother Core/PostgreSQL statements describe the deferred Stage 2 target only. They are not Stage 1 requirements and must not override ADR-0010–ADR-0016.
