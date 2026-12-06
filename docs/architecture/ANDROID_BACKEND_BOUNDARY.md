# GLAFIRA Android ↔ Server Mother Core responsibility contract

**Normative decisions:** ADR-0001 for the Core stack/runtime; ADR-0002 for the Android/backend technology boundary; ADR-0003 for first-release platform scope; ADR-0004 for account isolation; ADR-0005 through ADR-0007 and the P0.1 canonical ADR/topology baseline for the owner-approved Stage 1 server-hosted topology.

**Scope:** architecture and responsibility boundaries. Listed capabilities are requirements or design targets, not claims of implementation.

> **OWNER-APPROVED STAGE 1 TOPOLOGY — 2026-12-05.** There are exactly two user-facing Stage 1 applications: GLAFIRA Android and GLAFIRA Server Desktop. Both are authenticated clients of the server-hosted GLAFIRA Mother main Core. The server hosts the authoritative Core, the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces. Android does not contain a separate authoritative Core and does not become an authority when disconnected. The server is infrastructure, not a third user-facing application.

## 1. Runtime and authority boundary

Android contains Kotlin application logic, presentation, Android platform adapters, device-bound credential handling, permitted local UI state, explicitly allowed cache, drafts and bounded pending/outbox state where the approved API contract permits them.

The server hosts the Python/FastAPI Mother Core and authoritative persistence. It owns server-side identity and account isolation, policy, permissions, task orchestration, provider/model routing, shared memory/data, audit records and domain-specific authoritative transitions.

- Python code and a Python interpreter are not packaged in the Android application.
- Kotlin/Android is the native client boundary; Compose is the presentation layer, not a replacement for Android platform services.
- Android is not a second Mother Core and does not maintain an independently authoritative task, policy, identity or ledger domain.
- Bridge is the authenticated transport/synchronization boundary. It does not become an independent authority.
- Server API/Bridge endpoints, schemas, authentication flow and event protocol must be defined by their owning contracts. This document does not invent endpoint paths or wire formats.
- A server outage never causes silent authority failover to Android.

## 2. Responsibility matrix

| Capability | GLAFIRA Android client | Server Mother Core / server infrastructure |
|---|---|---|
| VPN | Android VpnService lifecycle, OS consent, local tunnel state and user controls | Authenticate device; issue, validate, expire and revoke entitlement/configuration; authoritative policy |
| Foreground service | Qualifying user-visible ongoing work with required notification | Accept task state and cancellation; never depend on an always-on phone process |
| Device identity | Random app-installation identifier; device-bound credential protected by Android Keystore; minimal session signals | Pair, authenticate, scope, audit, quarantine and revoke devices |
| Secure storage | Keystore-backed device keys; protect permitted local drafts/cache; redacted logs | Authoritative server secrets and persistent data in server-side protected storage |
| Battery / thermal governor | Observe system signals; defer optional downloads, sync and local UI work | Advertise workload requirements and accept client deferral/capability state |
| Heartbeat | Bounded liveness signal when platform scheduling permits | Track last-seen, session expiry, liveness and revocation |
| Task execution | Present task state; perform only explicitly approved native device capabilities | Own task assignment, policy, lifecycle, capability scope and authoritative completion |
| Payments | Display exact quote and obtain user confirmation; show verified status | Validate quote, integrate provider, verify payment, enforce idempotency and record settlement |
| Backup / restore | Select/prepare permitted local data and perform authorized client-side steps | Coordinate authoritative backup metadata, retention, restore authorization and cross-device consistency |
| Chat / AI | Capture input, render responses, manage permitted drafts and session UI | Route approved inference, enforce data/policy boundaries and orchestrate agents/models |

## 3. Transport and service contracts

- **HTTPS request/response:** authentication, pairing, task submission/status, configuration, backup metadata, payment quote/status and ordinary commands.
- **SSE:** server-to-client task progress and event streams when one-way streaming is sufficient.
- **WebSocket:** genuinely bidirectional low-latency sessions; not the default for every API call.
- All transports use TLS, authenticated sessions, versioned payloads, per-operation authorization, bounded message sizes and timeouts.
- Reconnect resumes from an opaque cursor/sequence where supported. Duplicate events are safe; side effects require idempotency keys.
- Heartbeats and telemetry never contain secrets, full private prompts or unrestricted personal memory.
- Exact choice and use of transport per operation is determined by the accepted API/Bridge contract, not by this general list.

## Owner-approved local autonomy clarification — 2026-12-06

Internet access and Mother-server connectivity are separate states. Android must remain useful when the internet works but the owner's computer/server is switched off, unreachable or disconnected. The device-local owner credential vault, local settings, notes/drafts, permitted files and Android OS-authorized personal-phone capabilities do not require Mother Core. These operations require local owner unlock and the relevant Android permission; they do not grant server permissions or create a local Mother Core. Secrets remain device-local by default and are excluded from model context, logs and synchronization.

A locally installed llama.cpp model may execute explicitly local tasks. Server-only orchestration and shared-state operations remain pending until the owner-operated server is reachable.

## 4. Android lifecycle and device capabilities

### VPN

Use Android VpnService for tunnel lifecycle and OS permission flow. Validate a current server-issued entitlement and configuration before activation; react to revocation/expiry; never expose VPN keys in logs or UI. A connected UI state is not proof of valid entitlement.

### Foreground service

Use a foreground service only for work qualifying under current Android platform rules and meaningfully user-visible, such as an explicitly started VPN or ongoing user-requested transfer, subject to service type and permission. Show the required notification and support stop/cancel. Do not keep a generic heartbeat or idle agent alive this way.

### Device identity and secure storage

Use a random app-installation identifier and scoped/session credentials. Do not derive persistent identity from IMEI, serial number, MAC address or other restricted hardware identifiers. Store key material using Android Keystore-backed APIs; protect permitted local records and redact diagnostics. Server-owned secrets remain server-side.

### Battery and thermal governor

Use supported battery/thermal signals, including PowerManager and thermal status APIs where available, to defer optional downloads and non-urgent synchronization. Critical security actions, revocation and user-visible cancellation must not be silently disabled. Record decisions with bounded, privacy-safe metadata.

### Heartbeat and background work

Heartbeat is bounded liveness, not a permanent service. WorkManager is best-effort: Android does not guarantee immediate execution, and Doze, battery optimization, network state and OEM policies may delay or stop scheduled work. The outbox and retry protocol must tolerate delayed execution and process death. Distinguish server-unreachable, internet-unavailable, delayed, expired and revoked states. Do not promise fixed intervals.

For a qualifying long-running, user-visible operation (for example, a user-started transfer), use a Foreground Service only where current Android rules permit it, with the required service type, visible notification and stop/cancel control. A Foreground Service is not a universal workaround for background restrictions and must not keep generic idle work alive.

### Native device capabilities

A local Android operation is a typed, allow-listed device capability, not arbitrary code. Validate schema, target, expiry, permission and resource budget. Support pause/cancel and report evidence to the server when connected. The server owns task assignment, policy and authoritative completion. Model output never authorizes an operation.

### Payments and backup

Payment confirmation binds to exact quote, amount, currency, payee and expiry. Server verification is authoritative; client success callbacks are not settlement evidence. Backup/restore requires explicit account/device authorization, integrity checks and recoverable failure states. Restore is complete only after verification by the owning service.

## 5. Offline and reconnect behavior

When Mother Core is unavailable, Android distinguishes internet availability from server reachability. In both outage cases (internet available/server unreachable, or both unavailable), it may use the owner-only local credential vault, local settings, notes/drafts, permitted files, Android OS-authorized phone operations and an installed local model for explicitly local tasks. It may also read freshness-bounded server cache and retain bounded server-bound operations under the synchronization contract. It must not report server tasks, shared-memory writes, permission changes or other server-owned operations as completed.

Server-owned tasks, model inference, policy decisions, account/device administration, payments, entitlement changes and other authoritative operations remain pending or unavailable. Android must not claim they completed.

On reconnect:

- authenticate and revalidate the session/device;
- reconcile pending operations using stable operation IDs and idempotency keys;
- retain pending state until durable server acknowledgement;
- query uncertain outcomes before retrying side effects;
- apply server responses according to domain-specific version/conflict rules;
- label cached content and stale data accurately.

No blanket last-write-wins or client-wins rule is established here. Domain-specific conflict resolution belongs to the authoritative data/API contract. Android-only ephemeral drafts remain local until explicitly submitted; they do not become authoritative shared records merely by existing on the device.

## 6. Security invariants

1. Server Mother Core is authoritative for server-owned identity, policy, permissions, task orchestration, shared memory/data, payment settlement and entitlements.
2. Android local state, cache and outbox are not an independent Core or source of authority.
3. Offline mode does not grant permissions and does not enable authority failover.
4. Device/session identifiers are not secrets and do not replace authentication.
5. VPN activation requires a current server-issued entitlement.
6. No unrestricted shell, arbitrary code download or model-generated executable command.
7. Side effects are typed, scoped, auditable and idempotent.
8. Keys remain in platform/server secure storage and are never logged.
9. Heartbeat and diagnostics contain bounded metadata only.
10. Revocation, cancellation and expiry are enforced by the authoritative service.
11. Local device processing and server processing are visibly distinguished; remote context is task-scoped and minimized.
12. Account and tenant isolation is enforced by the server, not by client-side UI filtering.

## 7. Verification matrix

| Area | Minimum evidence |
|---|---|
| Build/runtime | APK contains no Python runtime; Kotlin/Android build and instrumentation pass |
| API | OpenAPI/schema validation and Android contract fixtures |
| Network | TLS/auth tests; reconnect and duplicate-event handling; WebSocket authorization if used |
| VPN | Permission, activation, expiry, revocation, reconnect and no-entitlement negative tests |
| Foreground service | Correct notification, service-type/permission behavior, stop/cancel and process lifecycle |
| Identity/storage | Reinstall/revoke behavior, Keystore failure handling, no sensitive logs |
| Resource governor | Battery/thermal transitions, bounded work, no silent security downgrade |
| Tasks | Allow-list denial, expiry, cancellation, idempotent retry and unknown-outcome reconciliation |
| Payments | Forged success rejected; duplicate callback idempotency; exact quote and server verification |
| Backup/restore | Integrity, authorization, interrupted restore and post-restore verification |
| Authority boundary | Offline Android cannot mutate server-owned state or report server tasks as completed; reconnect reconciles pending operations |

## 8. Explicit non-goals

This boundary does not select exact dependency versions, hosting provider, server hardware/OS, payment provider, VPN protocol, backup destination, exact model identities, inference routing, API endpoints, heartbeat interval or device-trust scoring formula. Each requires evidence and, where applicable, a separate ADR and owner/security/legal approval.
