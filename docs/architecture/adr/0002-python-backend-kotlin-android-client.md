# ADR-0002: Python backend and native Android client boundary

- **Status:** Accepted
- **Date:** 2026-12-04
- **Decision owner:** Repository owner (explicit direction)
- **Related workstreams:** WS01 Core; WS06 Identity/Security; WS07 Bridge; WS08 Backup/Restore; WS09 Client Applications & UI; WS11 Observability; WS12 Lifecycle
- **Refinement:** ADR-0007 and the P0.1 canonical baseline place the Python/FastAPI Mother main Core in server infrastructure. GLAFIRA Server Desktop is a Tauri 2 + Rust client and does not supervise a local Mother Core sidecar. Python remains excluded from Android and desktop client packages.

## Context

GLAFIRA Android is a native device client, not merely a chat window. It must integrate with Android lifecycle and system capabilities while remaining useful during network loss. The backend owns shared coordination and authoritative server-side decisions.

## Decision

1. **Backend:** Python, using the modular FastAPI Core baseline recorded in the v0.1 platform integration. Exact versions and deployment topology remain separate decisions.
2. **Android:** Kotlin with Jetpack Compose for presentation. Lifecycle, VPN, foreground work, secure storage, device/session identity, resource governance, local task execution and backup/restore adapters use native Kotlin and Android APIs.
3. **Runtime separation:** Python is not embedded, interpreted or packaged inside the Android application. No Python runtime is required on the device.
4. **Communication:** authenticated HTTPS APIs for request/response; Server-Sent Events (SSE) for server-to-client event streams; WebSocket for genuinely bidirectional low-latency sessions. All use TLS, versioned contracts, bounded reconnect behavior and authorization. Transport is not an authorization boundary.
5. **Authority:** Core/backend remains authoritative for identity, permissions, task ownership, VPN entitlements, payment confirmation and shared state. Android requests actions and presents state; it cannot mint entitlements or assert payment settlement.
6. **Offline behavior:** Android may keep permitted UI state, freshness-bounded read-only cache, local drafts and a bounded pending/outbox queue only where the API contract permits safe replay. Server-owned tasks remain pending/unavailable during outage; reconnect uses stable operation IDs, idempotency and durable server acknowledgements. Offline state is not permission and does not transfer authority to Android.
7. **Local inference:** any on-device inference is a separate native runtime adapter (llama.cpp under ADR-0001), not Python. It is limited to approved device-local functions and does not create a local Mother Core or replace server orchestration, policy or shared-memory authority. Runtime selection remains subject to license and benchmark gates.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Python backend + Kotlin/Compose Android | Clear server/device boundary; native Android APIs | Separate language/toolchain environments; contracts require discipline | Explicit owner selection; verify through contract and device tests |
| Embed Python in Android | Potential code reuse | Adds a Python runtime and complicates packaging, lifecycle and resource control | Rejected by explicit owner direction |
| Flutter Android client | Shared presentation potential | Still needs native Kotlin adapters; adds another framework decision | Not selected; no benchmark evidence |
| Defer the boundary | No immediate migration | Leaves responsibilities ambiguous | Rejected |

## Component and license evidence

- Backend framework baseline: FastAPI, as recorded in the v0.1 integration. Exact pinned version and dependency/license evidence remain in the dependency ledger.
- Android UI: Jetpack Compose / AndroidX; versions remain controlled by the Android build catalog and license audit.
- Platform APIs: Android SDK, including VpnService, foreground services, Android Keystore, WorkManager, PowerManager and thermal status APIs where supported.
- Transport: HTTPS, SSE and WebSocket over TLS; no new transport library is mandated.
- This ADR does not authorize a new dependency or model artifact.

## Consequences

### Positive
- Android uses native lifecycle and system capabilities without embedding Python.
- Shared policy and state have an authoritative server-side owner.
- Transport is selected by interaction needs.
- Offline and server work have explicit, reconcilable states.

### Trade-offs
- Kotlin and Python require separate build, test and release pipelines.
- API schemas and compatibility fixtures require versioning.
- OEM behavior varies; VPN, background execution, thermal reporting and battery behavior need device-matrix testing.

### Security and privacy
- Store device credentials and keys using Android Keystore-backed mechanisms; never log or transmit key material.
- Use a random app-installation identifier and scoped device-session identifiers. Do not build a covert hardware fingerprint from IMEI, serial number, MAC address, advertising ID or other persistent hardware identifiers. Trust signals require purpose limitation, disclosure and data minimization.
- VPN configuration and entitlement are authorized by Core. VpnService implements the tunnel only after validating a current entitlement; it does not issue entitlements.
- Payment UI may collect intent and display a trusted quote/result. Payment execution and settlement verification belong to an approved backend/provider integration; client callbacks are not proof of settlement.
- Local task execution is capability-based and allow-listed. No model-generated shell command or arbitrary executable payload runs directly on the device.
- Backup/restore must preserve confidentiality, integrity, authorization and recovery evidence.

### Accessibility and platform behavior
- Compose UI exposes semantic labels, roles, focus order, large-text behavior, reduced-motion behavior and accessible confirmations.
- Foreground services are limited to qualifying user-visible work with required notification; they are not a generic background-execution workaround.

### Performance, resources and cost
- Heartbeat and synchronization are bounded and adaptive. Use platform scheduling/push mechanisms where suitable; do not keep a permanent foreground service solely for heartbeat.
- Battery and thermal governance defer optional work without silently bypassing security controls.
- VPN, backup, inference and long-running user-requested work have separate resource policies.
- No paid hosting provider or public-cloud product is selected by this ADR; this does not remove the Stage 1 server-hosted Mother runtime requirement.

## Validation and acceptance criteria

- Android build/instrumentation prove startup and lifecycle behavior without a Python runtime in the APK.
- Contract tests validate Android payloads against contracts/v1.
- Integration tests cover HTTPS authentication, SSE reconnect/replay and WebSocket authorization where implemented.
- Negative tests reject offline privilege, forged identifiers, forged VPN entitlement and client-asserted payment success.
- Device tests cover process death, network transitions, foreground-service lifecycle, VPN permission/revocation, Keystore failure, battery saver and thermal status where exposed.
- Task tests prove bounded retries, idempotency, cancellation and reconnect reconciliation.
- Backup/restore tests verify integrity and authorization.
- Heartbeat tests prove bounded frequency and no permanent service requirement.

## Migration and exit strategy

Keep the interface behind versioned contracts. A backend framework change must preserve those contracts. An Android UI toolkit change must preserve Kotlin platform adapters and domain/API contracts. Revisit only with measured evidence that another boundary materially improves reliability, accessibility, maintainability or device behavior.

## Approval

- **Owner decision:** Accepted: Python backend; Kotlin + Jetpack Compose Android client; no Python runtime inside Android.
- **Decision date:** 2026-12-04
- **Conditions:** Exact dependency versions, local model runtime, payment provider, database, hosting and detailed API schemas remain separate decisions.
