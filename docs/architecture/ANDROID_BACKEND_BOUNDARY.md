# GLAFIRA Android ↔ Mother Desktop / Core responsibility contract

**Normative decisions:** [ADR-0002](adr/0002-python-backend-kotlin-android-client.md) for the selected Android/backend technology baseline; [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md) for the current Android + Mother Desktop test topology and synchronization policy.
**Scope:** architecture and responsibility boundaries; listed capabilities are not claimed to be implemented.

> **Current test profile:** two applications only — GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Each has its own local core/runtime and SQLite database. Mother Desktop includes a small local Mother core. Bridge connects them over REST + WebSocket. There is no third separately deployed GLAFIRA Server application in this test configuration. The older Python/FastAPI backend descriptions below are applicable only where an explicitly approved backend/service is actually deployed; they must not be read as a requirement to add a third app to the current test pair.

## 1. Runtime boundary

Android contains its own Kotlin application logic, presentation, native Android system adapters, local core/runtime boundary, bounded Bridge Outbox/Inbox state and protected local SQLite data. Mother Desktop contains its own small local Mother core and its own SQLite database. The Bridge transports authenticated, versioned messages and synchronization operations between the two applications; it does not become a third application or an authority independent of the endpoint cores.

Python code and a Python interpreter are not packaged in the Android application. Compose is the presentation layer, not a replacement for Android platform services. The exact Android UI implementation remains subject to the actual app code and ADRs; this document does not claim the current smoke-test shell is a finished Compose application.

## 2. Responsibility matrix

| Capability | GLAFIRA Android (current) | Mother Desktop local core / explicitly approved future Core service |
|---|---|---|
| VPN client | VpnService, user consent, tunnel lifecycle and local state | Authenticate device; issue, validate, expire and revoke entitlement/configuration |
| Foreground service | Qualifying user-visible ongoing work with required notification | Accept task state and cancellation; do not depend on an always-on phone process |
| Device identity | Random app-installation ID; device credential in Android Keystore; minimal session signals | Pair, authenticate, scope, audit, quarantine and revoke devices |
| Secure storage | Keystore-backed keys, encrypted local records, redacted logs | Authoritative server secrets in server-side secret management |
| Battery / thermal governor | Observe system signals; defer optional inference, sync, downloads and backup | Advertise workload requirements and accept client deferral/capability state |
| Heartbeat | Bounded liveness signal when platform scheduling permits | Track last-seen, session expiry, liveness and revocation |
| Task execution | Typed allow-listed local capabilities; persist state and report evidence | Own task assignment, policy, lifecycle, capability scope and authoritative completion |
| Payments | Display quote and obtain exact user confirmation; show verified status | Validate quote, integrate provider, verify payment, enforce idempotency and record settlement |
| Backup / restore | Prepare local snapshot and perform authorized restore | Coordinate remote metadata/retention and cross-device authorization where applicable |
| Chat / AI | Capture input, local intent handling and optional native inference | Route approved remote inference and orchestrate agents |

## 3. Transport selection

- **HTTPS request/response:** authentication, pairing, task submission/status, configuration, backup metadata, payment quote/status and ordinary commands.
- **SSE:** server-to-client task progress and event streams when one-way streaming is sufficient.
- **WebSocket:** genuinely bidirectional low-latency sessions; not the default for every API call.
- All transports use TLS, authenticated sessions, versioned payloads, per-operation authorization, bounded message sizes and timeouts.
- Reconnect resumes from an opaque cursor/sequence where supported. Duplicate events are safe; side effects require idempotency keys.
- Heartbeats and telemetry never contain secrets, full private prompts or unrestricted personal memory.

## 4. Android lifecycle and device capabilities

### VPN
Use Android VpnService for tunnel lifecycle and OS permission flow. Validate a current server-issued entitlement and configuration before activation; react to revocation/expiry; never expose VPN keys in logs or UI. A connected UI state is not proof of valid entitlement.

### Foreground service
Use a foreground service only for work qualifying under current Android platform rules and meaningfully user-visible, such as an explicitly started VPN or ongoing user-requested transfer, subject to service type and permission. Show the required notification and support stop/cancel. Do not keep a generic heartbeat or idle agent alive this way.

### Device identity and secure storage
Use a random app-installation identifier and scoped/session credentials. Do not derive persistent identity from IMEI, serial number, MAC address or other restricted hardware identifiers. Store key material using Android Keystore-backed APIs; encrypt sensitive local records and redact diagnostics.

### Battery and thermal governor
Use supported battery/thermal signals, including PowerManager and thermal status APIs where available, to defer optional inference, large downloads, non-urgent sync and backup. Critical security actions, revocation and user-visible cancellation must not be silently disabled. Record decisions with bounded, privacy-safe metadata.

### Heartbeat and background work
Heartbeat is bounded liveness, not a permanent service. Use WorkManager or platform push/scheduling mechanisms appropriate to freshness and Android version. Distinguish offline, delayed, expired and revoked states. Do not promise fixed intervals Android cannot guarantee under Doze/OEM restrictions.

### Local task execution
A local task is a typed capability request, not arbitrary code. Validate schema, target, expiry, idempotency key, permission and resource budget. Support pause/cancel and reconcile unknown outcomes with Core after reconnect. Model output never authorizes an operation.

### Payments and backup
Payment confirmation binds to exact quote, amount, currency, payee and expiry. Server verification is authoritative; client success callbacks are not settlement evidence. Backup/restore requires explicit account/device authorization, integrity checks and recoverable failure states. Restore is complete only after verification.

## 5. Offline and reconnect state model

Use explicit states: local, queued, submitted, running, awaiting_confirmation, completed, failed, cancelled and needs_reconciliation.

The Android outbound queue is durable pending work, not an authoritative shared-data store. For the current pair, Mother Desktop wins conflicts only for records explicitly designated as shared synchronized data, regardless of timestamps; Android-only local records remain local. Reconnect uses stable IDs and idempotency keys. This rule does not authorize generic overwrite of payments, permissions, VPN entitlements, identity or task completion, which retain their own domain-specific authority and transition rules. Unknown outcomes are queried before retrying side effects.

## 6. Security invariants

1. Android's local core is authoritative for Android-only local data; Mother Desktop is authoritative for shared synchronized data under ADR-0005. Neither client UI nor model output may override domain-specific identity, payment settlement, entitlement or privileged task authority.
2. Offline mode does not grant permissions.
3. Device/session identifiers are not secrets and do not replace authentication.
4. VPN activation requires a current Core-issued entitlement.
5. No unrestricted shell, arbitrary code download or model-generated executable command.
6. Side effects are typed, scoped, auditable and idempotent.
7. Keys remain in platform/server secure storage and are never logged.
8. Heartbeat and diagnostics contain bounded metadata only.
9. Revocation, cancellation and expiry are enforced by the authoritative service.
10. Local and remote processing are visibly distinguished; remote context is task-scoped and minimized.

## 7. Verification matrix

| Area | Minimum evidence |
|---|---|
| Build/runtime | APK contains no Python runtime; Kotlin/Compose build and instrumentation pass |
| API | OpenAPI/schema validation and Android contract fixtures |
| Network | TLS/auth tests; SSE reconnect and duplicate-event handling; WebSocket authorization if used |
| VPN | Permission, activation, expiry, revocation, reconnect and no-entitlement negative tests |
| Foreground service | Correct notification, service-type/permission behavior, stop/cancel and process lifecycle |
| Identity/storage | Reinstall/revoke behavior, Keystore failure handling, no sensitive logs |
| Resource governor | Battery/thermal transitions, bounded work, no silent security downgrade |
| Tasks | Allow-list denial, expiry, cancellation, idempotent retry and unknown-outcome reconciliation |
| Payments | Forged success rejected; duplicate callback idempotency; exact quote and server verification |
| Backup/restore | Integrity, authorization, interrupted restore and post-restore verification |

## 8. Explicit non-goals

This boundary does not select exact dependency versions, database, hosting provider, payment provider, VPN protocol, backup destination, local inference runtime, heartbeat interval or device-trust scoring formula. Each requires separate evidence and, where applicable, owner/security/legal approval.
