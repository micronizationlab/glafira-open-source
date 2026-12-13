# GLAFIRA Android ↔ Windows Core Lite responsibility contract

**Status:** Stage 1 responsibility boundary. Capabilities below are requirements or design targets, not claims of implementation.

**Normative decisions:** [ADR-0010 — Stage 1 Authority Model](adr/0010-stage1-authority-model.md), [ADR-0011 — Windows Core Lite Profile](adr/0011-core-lite-profile.md), [ADR-0012 — Offline Synchronization Protocol](adr/0012-offline-sync-protocol.md), [ADR-0013 — Device Pairing and Session Model](adr/0013-device-pairing-and-session-model.md), [ADR-0014 — Model Router Boundary](adr/0014-model-router-boundary.md), [ADR-0015 — Temporary Component Policy](adr/0015-temporary-component-policy.md), and [ADR-0016 — Stage 1 Owner Authentication Cryptography](adr/0016-stage1-owner-authentication-cryptography.md). These accepted ADRs supersede conflicting Stage 1 topology statements in ADR-0006–ADR-0009.

> **STAGE 1 TOPOLOGY.** The owner-operated Windows computer hosts the Tauri 2 + React/TypeScript Desktop shell, a separate Python 3.12/FastAPI Core Lite process, and the SQLite database owned exclusively by Core Lite. Android is an authenticated Bridge client. No rented server, hosted Mother Core, PostgreSQL, Redis, Docker, or external API is required to prove Stage 1. **STAGE 2** may move shared authority to the full Mother Core/PostgreSQL deployment; it is not a Stage 1 prerequisite.

## 1. Runtime and authority boundary

- **Windows Core Lite** is the sole Stage 1 business authority for shared/project data, shared memory, shared task lifecycle, device enrollment, sessions, permissions, accepted operations, durable receipts, and authoritative domain transitions.
- **Tauri Desktop shell** is a presentation and narrow OS-integration client. It calls Core Lite over loopback and does not own business rules, the shared operation journal, or SQLite access.
- **Python Core Lite** owns domain/application services, policy checks, Bridge API, durable task/operation handling, Model Router boundary, and SQLite transactions. It runs as a separate supervised process, not inside the WebView.
- **Android** is an authenticated Bridge client. It may own explicitly device-local data and OS-authorized phone operations; it is not a second Core and cannot promote cached or queued state to shared authority.
- **Stage 2 Mother Core** is a migration target. It must preserve domain contracts, operation IDs, idempotency outcomes, tombstones, and audit provenance.

Python code and a Python interpreter are not packaged in the Android application. Kotlin/Android is the native client boundary; Jetpack Compose is the presentation layer, not a replacement for Android platform services. Bridge is an authenticated transport boundary, not an independent authority.

## 2. Responsibility matrix

| Capability | Android client | Windows Core Lite / Desktop |
|---|---|---|
| Shared/project data and shared memory | Render permitted data; retain bounded cache and eligible pending operations | Core Lite validates, commits and owns authoritative state |
| Shared tasks | Display task state; submit only contract-authorized operations | Core Lite owns policy, lifecycle, execution authority and durable receipts |
| Device identity and pairing | Random installation ID; device key protected by Android Keystore; QR enrollment proof | Owner approves enrollment; Core Lite issues/revokes scoped sessions and records audit |
| Permissions | Request/display scoped permissions; never infer authority from UI or LAN presence | Core Lite evaluates permission at operation execution and commit |
| Local credential vault | Device-local, owner-unlocked, platform-protected; never synchronized by default | No automatic access to Android secrets |
| Private notes and drafts | Device-local unless a separate owner-approved sync contract applies | No implicit import or authority over Android-only drafts |
| Local phone capabilities | Typed allow-listed Android OS-authorized personal-phone capabilities; require local owner unlock and the relevant OS permission | Core Lite may authorize a specific operation where the owning contract requires it |
| Model inference | Local inference only through an explicitly installed and approved local adapter | Model Router selects approved Core-side runtime/provider; no model output grants permission |
| Backup and recovery | Protect permitted local data and device keys; follow explicit restore authorization | Core Lite owns authoritative backup/restore metadata, integrity and shared-state recovery |
| Desktop UI preferences/cache | Not applicable | Local to the Desktop client; not shared authority |

## 3. Pairing, sessions and transport

Follow ADR-0013: Owner → Device → Session → Permission → Operation. Owner approval is required for enrollment, revocation and privileged scopes. Pairing uses a short-lived QR challenge and proof of device-key possession; QR data must not contain reusable session tokens or private keys. LAN presence is not trust.

Use authenticated TLS Bridge transport for Android-to-Core Lite communication. Expose only the Bridge listener to the local network; Desktop UI/admin APIs remain loopback-only. The exact endpoint paths, schemas, event protocol, cursor format and per-operation scopes belong to their owning API/Bridge contracts and must not be invented here.

Every operation is authenticated and authorized by Core Lite at execution and commit. Sessions and permissions are revalidated when queued operations reconnect. Revocation blocks future privileged operations; an offline device cannot perform Core-authoritative operations until it reconnects and revalidates.

## 4. Android lifecycle and device capabilities

### Device identity and secure storage

Use a random app-installation identifier, device-bound keys and scoped session credentials. Protect private key material with Android Keystore-backed APIs. Do not derive identity from IMEI, serial number, MAC address or other restricted hardware identifiers. Never place private keys, recovery material, bearer tokens or secrets in QR payloads, prompts, logs or synchronization envelopes.

### Background work and foreground services

Use the existing bounded background scheduling implementation and tolerate delayed execution, process death and OEM restrictions. WorkManager is best-effort and remains a candidate unless a separate adoption decision and measured need justify migration; do not run two competing schedulers. Android OS-authorized personal-phone capabilities remain device-local and require the relevant OS permission. Use a Foreground Service only for a qualifying, user-visible ongoing operation with the required service type, notification and stop/cancel control. Do not keep generic heartbeat or idle agent work alive.

### Local device capabilities

A local Android operation is a typed, allow-listed capability, not arbitrary code or a shell command. Validate schema, target, expiry, permission and resource budget. Support pause/cancel and distinguish device-local completion from Core Lite task completion. Model output never authorizes an operation.

### Resource and privacy boundaries

Observe supported battery and thermal signals to defer optional downloads and non-urgent work. Do not silently disable revocation, security checks or user-requested cancellation. Heartbeats and diagnostics contain bounded, privacy-safe metadata only; never include secrets, full private prompts or unrestricted personal memory.

## 5. Offline and reconnect behavior

Android distinguishes internet availability from Windows Core Lite reachability.

1. **Core Lite reachable:** authenticate the device/session, synchronize eligible operations, and display Core-authoritative shared state.
2. **Internet available, Core Lite unreachable:** local vault, settings, private notes/drafts, permitted files, Android OS-authorized personal-phone capabilities (only after local owner unlock and the relevant OS permission) and explicitly installed local inference remain usable. Cached shared data is read-only; Core-dependent operations remain pending.
3. **No internet and no Core Lite connection:** the same permitted device-local capabilities remain available. Eligible pending operations are retained for later reconciliation.

Offline mode does not create a local Mother Core or grant server permissions. Android must not report shared writes, permission changes, shared-task completion, payment settlement or other Core-owned transitions as complete before durable Core Lite acknowledgement.

On reconnect, Android reauthenticates and revalidates device/session permissions, resubmits eligible operations with the same stable operation IDs and idempotency keys, retains them until durable acknowledgement, reconciles unknown outcomes before retrying side effects, and applies responses under domain-specific conflict rules. No blanket last-write-wins, client-wins or automatic authority failover is permitted.

## 6. Security invariants

1. Windows Core Lite is the only Stage 1 shared business authority.
2. Android local state, cache and outbox are not independent shared authority.
3. The Desktop renderer cannot access SQLite or bypass Core Lite authorization.
4. LAN membership, device identifiers and UI state do not replace authentication.
5. Core Lite rechecks device/session revocation and permission at execution and commit.
6. Side effects are typed, scoped, idempotent and auditable.
7. Model output never bypasses permission or owner confirmation.
8. Secrets and key material are excluded from prompts, logs and synchronization payloads.
9. Backup/restore has separate integrity, authorization and recovery semantics.

## 7. Verification matrix

| Area | Minimum evidence |
|---|---|
| Authority | Android offline cannot mutate shared Core Lite state or claim shared task completion |
| Pairing | Expired/replayed QR challenge, wrong key, revocation and re-enrollment tests |
| Session and permissions | Revocation and permission changes are rechecked at operation execution/commit |
| Offline sync | Duplicate delivery, lost ACK, same-key retry, unknown outcome and tombstone tests |
| Android storage | Keystore failure, reinstall, local-only notes/vault and no-secret-log tests |
| Desktop boundary | Renderer cannot access SQLite or invoke arbitrary Core routes/shell commands |
| Lifecycle | Process death, delayed scheduling, foreground-service restrictions and cancel behavior |
| Backup/restore | Integrity, authorization, interrupted restore and post-restore verification |

## 8. Explicit non-goals

This contract does not select a hosting provider, server hardware/OS, payment provider, VPN protocol, backup destination, exact model identities, API endpoint paths, heartbeat interval or device-trust scoring formula. Each requires evidence and, where applicable, a separate ADR and owner/security/legal approval.
