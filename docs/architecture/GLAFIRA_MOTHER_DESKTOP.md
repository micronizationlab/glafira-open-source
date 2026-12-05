# GLAFIRA Mother Desktop — product and engineering specification


> **OWNER-APPROVED ARCHITECTURE — 2026-12-05 (supersedes conflicting text below).** Stage 1 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**. The **GLAFIRA Mother main core runs on the server**, together with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces. These are server runtime infrastructure, not a third application and not a local sidecar hosted by the Desktop UI.
>
> **GLAFIRA Server Desktop** is the complete desktop client: it includes all ordinary GLAFIRA Desktop user-facing capabilities plus additional server-administration interfaces and modules. The later ordinary **GLAFIRA Desktop** is derived from the same modular codebase/build system by excluding server-administration modules; it is not a separate Stage 1 application. Common client capabilities and server-only administration capabilities must be separated at module/build-profile boundaries.
>
> Android and Server Desktop are clients of the server-hosted Mother through explicit authenticated service boundaries. Do not assume a local Mother Core sidecar, two independent authoritative local cores, or offline AI execution unless separately approved and specified. Earlier descriptions in this document of Mother Desktop hosting the main Core, local/server mode switching, or a future server profile are historical and superseded where they conflict with this topology. This decision specifies architecture only; it does not claim that server runtime, APIs, models, storage, containers, workspaces or client features are implemented.

**Date:** 2026-12-04  
**Status:** owner-provided architecture direction; documentation only  
**Implementation status:** not implemented or verified by this document

> **Follow-up architecture decisions (ADR-0007):** Mother Desktop launches the Python/FastAPI Core as a supervised local sidecar/service; one Core codebase supports local, LAN and server profiles. React + TypeScript + Vite is the selected frontend. Server is a future deployment profile and does not alter the current two-app Stage 1 test topology. ADR-0007 governs Core lifecycle, domain authority, encryption, pairing, backup, model routing, updates and Windows support.

> **Current test-topology clarification (ADR-0005):** The current integration-test pair is GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Mother Desktop contains the Python/FastAPI Core as a supervised local sidecar/service with its own local data store; Android has its own mobile core and local SQLite. They communicate through Bridge (REST + WebSocket). There is no third, separately deployed GLAFIRA Server application in this current test configuration. A separately deployed Server profile is optional future infrastructure; the local Core remains the default and no paid or public server is required for the current two-app test. For the current topology, the desktop's local core and Android's local core remain independently usable; synchronization policy is defined in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).

## 1. Purpose and product boundary

GLAFIRA Mother Desktop is the Windows-first owner-facing Mother desktop application for the current integration-test configuration. It includes the supervised Python/FastAPI Core sidecar and its own desktop interface; it is not a separately deployed GLAFIRA Server application. It does not become an independent authority for identity, policy, provider routing, permissions, token issuance or ledger state beyond the responsibilities explicitly assigned to its local Mother core.

Keep these products distinct:

- **GLAFIRA Mother Desktop:** the Windows application under test, including its local Mother core and owner-facing desktop interface.
- **GLAFIRA Android:** the phone application under test, with its own mobile core and local SQLite.
- **GLAFIRA Desktop:** the separate user-facing desktop companion, where applicable; it is not automatically the same product as Mother Desktop.
- **GLAFIRA Agent:** a subordinate execution worker, not a second Mother or a replacement for either application.
- **GLAFIRA Core:** policy and task authority according to the accepted Core and Bridge specifications. A desktop UI must not bypass Core authorization boundaries.
- **GLAFIRA Server:** the same Python Core codebase launched with the `server` deployment profile on Linux. It is an optional future deployment profile, not a third application required by the current Android + Mother Desktop Stage 1 test. Local Core operation remains the default user path; remote access is opt-in and governed by ADR-0008.

The current two applications communicate through Bridge over the selected REST + WebSocket mechanisms. Each retains its own local data/runtime boundary. The synchronization authority, offline queue, retention and conflict rules are defined in ADR-0005. A future remote service, if approved, must be treated as a separately scoped deployment decision rather than assumed from the existence of Mother Desktop.

## 2. Owner-approved desktop foundation — Tauri 2 + Rust (ADR-0006)

The desktop shell/host choice is owner-approved: Tauri 2 + Rust for Mother Desktop and the future Desktop Node. This does not automatically approve every frontend library or plugin; exact dependency versions, licenses, maintenance and security posture still require review. Candidate frontend stack:

- Tauri 2 as the desktop shell and Rust host boundary;
- React 19 and TypeScript for the UI;
- Vite for development and production bundling;
- Tailwind CSS 4 and shadcn/ui for the component and styling foundation;
- Zustand for ephemeral client/UI state;
- TanStack Query for remote and local service data fetching, cache, invalidation and synchronization.

Use a maintained Tauri 2 + React + TypeScript + Tailwind starter as the initial scaffold rather than recreating standard frontend infrastructure. Review maintenance activity, exact dependency versions, license, security posture, Windows build support and unnecessary features before adoption. Tauri shell approval does not automatically approve a template or its transitive dependencies.

Zustand must not become a second source of truth for server-owned state. TanStack Query caches data returned by Mother/FastAPI/Ollama; authoritative changes remain on the service that owns the data. UI-only transient state (open panels, selected tab, temporary filters) belongs in Zustand or component state.

## 3. Architecture and service boundaries

### 3.1 Desktop layers

1. **React presentation:** administration screens, dashboards, settings, connection status, operational logs and owner confirmation flows.
2. **Frontend application state:** Zustand for transient UI state; TanStack Query for request lifecycle and cache.
3. **Native host-command boundary:** because Tauri 2 is selected, use narrowly scoped Rust/Tauri commands for OS integration, secure local configuration access, process lifecycle and approved local-service operations. For another ADR-approved shell, use its equivalent native boundary with the same least-privilege guarantees.
4. **Service adapters:** typed clients for Mother APIs, the existing FastAPI service and Ollama's local HTTP API.
5. **Operating-system integration:** Windows credential protection, installer/update lifecycle, notifications and controlled process management.

Do not put secrets, authorization decisions or unrestricted process execution in the UI layer. Native host commands must validate inputs and enforce explicit allowlists. When Tauri is selected, apply its command and capability model; another shell must provide equivalent restrictions. Avoid broad shell, filesystem or arbitrary URL capabilities.

### 3.2 Mother connection

For the current two-app test configuration, Mother Desktop supervises its local Python/FastAPI Core sidecar and local data boundary; Android-to-desktop communication and synchronization use Bridge as defined in ADR-0005. A separately deployed Server connection is not required to launch or exercise the current pair. The local Core is the default and remains usable offline.

If a remote Mother control plane is introduced in a separately approved future deployment, the client must connect to its authoritative endpoints over authenticated TLS, show the selected server identity/environment, connection health, authenticated owner identity, permission scope and last successful synchronization. Administrative operations must be authorized by the owning service and recorded in its audit trail; hiding a UI control is not authorization.

The client must fail closed when server identity, authentication, authorization or operation outcome is uncertain. Retrying a write requires an idempotency key or an explicit status reconciliation. Do not infer success from a timeout.

### 3.3 Local AI connection

The preferred first integration is to reuse the accepted local Core/model runtime rather than embedding another model runtime or building a second orchestration backend.

- Local AI availability is device-specific. Android can use only models/services actually installed and supported on the phone while Mother Desktop is unavailable.
- Mother Desktop uses its local runtime and explicitly configured local AI services according to the accepted Core/provider-routing policy.
- A remote configured FastAPI endpoint, if used in a future deployment, must use its existing authenticated contract over TLS. Never send credentials over plain HTTP to a remote endpoint.
- Prefer routing inference requests through the applicable local Core so policy, project isolation, authorization and audit controls apply. A direct local model connection is allowed only when a separately enforced local authorization boundary validates the user, project, data classification, model and exact request before any prompt or file is sent; client-side UI filtering alone is never sufficient.
- Local model availability does not imply permission to use private project data. Apply project isolation and data-sharing rules before sending prompts or files.
- Default local model service access to loopback only. Do not expose an unauthenticated model endpoint to LAN/WAN. If remote access is deliberately enabled later, require an authenticated, encrypted and owner-approved gateway.
- Surface offline state, selected model, endpoint and actionable connection errors. Never report an inference as completed until the local backend confirms its result.

The exact model runtime and adapter remain governed by the relevant accepted architecture decisions; this section does not select an additional runtime.

### 3.4 Reference projects, not embedded dependencies

- **Jan (Apache-2.0):** reference implementation for an offline-first desktop AI client, local server and MCP integration. It may inform UX and API integration. Embedding Jan's core or redistributing its components requires a separate dependency and license review.
- **NativeLab (AGPL-3.0):** reference only for llama.cpp process lifecycle and model acquisition ideas. Do not copy, link, embed or redistribute its code without an explicit AGPL compatibility and distribution review.
- Neither project is required at runtime in Mother Desktop.

## 4. Secure updater and release distribution

A production-distributed Mother Desktop build must use the official Tauri 2 updater plugin (tauri-plugin-updater) with GitHub Releases as the initial release channel, preserving every trust, signing, rotation, recovery and publication guarantee below.

Expected release flow:

1. Establish an offline root signing key whose public key is embedded in installed clients as the trust anchor. Keep the root private key encrypted offline under owner control; it is never available to CI.
2. Create a separate release-signing key pair. Store the active release private key only in protected GitHub Actions Secrets (for example, TAURI_SIGNING_PRIVATE_KEY and its required password secret, if configured). Never commit it, include it in build artifacts or place it in the installed client. An encrypted offline recovery copy of this release key may be held under owner control; this is the only permitted private-key copy outside CI and must be access-controlled and periodically recovery-tested.
3. Publish versioned updater keyset metadata that is signed by the offline root key. Installed clients trust only keyset metadata whose root signature verifies and whose version is newer than the locally accepted version. The keyset identifies the active release public key; the release private key is not embedded in clients.
4. For Tauri, put the root public verification key and initial signed keyset in the Tauri updater configuration/bootstrap trust data. For another shell, place the same trust anchors in its equivalent protected bootstrap configuration. Generate updater artifacts and detached signatures with the active release key.
5. If a release-signing key is compromised, publish a higher-version keyset signed by the offline root key that revokes the compromised key and selects a replacement release key. The replacement update and manifest must verify under the new keyset; rotation must not depend on a signature from the compromised key.
6. If the offline root key is compromised or unavailable, do not attempt self-update using the compromised trust chain. The recovery path is a clean reinstall from an independently trusted distribution channel, with the new root public key verified out of band by the owner. Preserve user data only through the separately authenticated backup/restore process.
7. Enable the selected updater's artifact-generation mechanism (for Tauri, for example, createUpdaterArtifacts: true) in the release build configuration. Build and sign all artifacts in CI, upload them as an unpublished/draft release, then verify every uploaded artifact's existence, digest and signature from the release endpoint. Publish the updater manifest (commonly latest.json) only after all referenced artifacts are available and verified; publish the manifest last. On any failure, keep the release unpublished and do not expose a partial manifest.
8. Configure the client to check the intended release endpoint, verify keyset, manifest and artifact signatures before installation, enforce monotonic keyset/version state, and present update state clearly to the owner.
9. Test clean install, update from the previous supported version, release-key rollover after simulated compromise, root-key recovery/reinstall, invalid signature rejection, missing artifact/manifest publication failure, interrupted download/install recovery and rollback/recovery behavior before enabling automatic production rollout.

The exact configuration keys, CLI flags, action inputs and manifest behavior must be checked against the pinned versions of the ADR-selected shell, updater and CI actions during implementation. Tauri-specific examples apply only when Tauri is selected. These examples are architectural guidance, not a tested workflow.

**Key custody and compromise recovery:** the offline root private key and the active release-signing private key have different roles. The root key is never stored in CI; the release key is available to the protected release workflow, with an encrypted offline recovery copy under owner control. Compromise of the release key is handled by a higher-version keyset signed by the uncompromised offline root, so installed clients can trust a replacement key without accepting an update signed by the compromised key. Compromise of the root key requires an independently trusted reinstall path and out-of-band verification of the replacement root. Never place private keys in source control, installed clients or public artifacts.

GitHub Releases is the initial distribution choice, not a permanent requirement. Any later alternative distribution channel must preserve signature verification and a trustworthy update origin.

## 5. Windows security and permissions

- Use Windows-protected credential storage (DPAPI-backed or an appropriately reviewed OS credential store) for device-bound tokens and secrets. Do not store secrets in plaintext frontend storage, logs, crash reports or synchronized project memory.
- Because Tauri 2 is selected, use least-privilege Tauri capabilities and narrowly scoped commands, and review the Tauri permission/capability manifest as part of each feature. Other shells must enforce equivalent least-privilege host permissions and command allowlists.
- Restrict local AI connections to explicitly configured endpoints; validate schemes, hosts and ports and prevent arbitrary URL or SSRF-style access through privileged commands.
- Do not enable unrestricted shell execution, arbitrary filesystem access, silent startup persistence, microphone capture or screen capture.
- Any process start/stop feature must use a fixed executable allowlist, validated arguments, bounded output capture and explicit owner-visible controls.
- Destructive, financial, publishing, credential, account, token-ledger and network-policy operations must follow the existing Mother/Core approval and audit requirements.
- Do not log access tokens, signing material, prompts containing private data or full sensitive request/response bodies.

## 6. UI and operational behavior

Mother Desktop should provide an owner-oriented interface for the local Mother runtime and approved operations rather than duplicating the consumer chat client. Initial screen groups may include:

- local Mother core health and runtime status;
- Android Bridge connection and synchronization status;
- service health and operational status;
- account/device administration where supported by accepted local Core contracts;
- task/network overview and bounded worker status;
- model/provider configuration visibility and local model health;
- token ledger and billing views with read-only-by-default presentation;
- approvals and audit history;
- release/update status and diagnostics.

These are target UI areas, not claims that corresponding backend APIs or production operations already exist. Each screen must be backed by an accepted service contract. Unsupported operations must be clearly marked unavailable rather than simulated.

## 6.1 Single tray flower and two interface modes

Mother Desktop has one persistent Windows notification-area (system tray) entry. Its tray icon is the GLAFIRA five-petal flower mark. The application can remain minimized to this icon without keeping a full window open.

### Authenticated health source and local status channel

- A dedicated **Mother Connectivity Monitor** component may report the health of an explicitly configured Mother endpoint while the tray launcher is running. For the current local test configuration, local Mother core health and Android Bridge connectivity are distinct status signals and must not be misrepresented as a remote-server health check.
- The monitor uses a dedicated read-only health credential/scope when a remote endpoint is configured. It must not receive, cache or share Mother administrator credentials, signing keys or general-purpose API tokens.
- The monitor calls only the configured health endpoint over authenticated TLS when that endpoint is remote, validates the configured server identity, and emits a minimal status record: environment/server identifier, online/offline/error state, request generation, check timestamp and expiry. It must not forward prompts, user data or administrative payloads.
- The monitor publishes status to the tray launcher through a local Windows named pipe (or an equivalently ACL-protected local IPC mechanism). Restrict access to the current owner account and the exact launcher identity; validate message schema and freshness. Do not expose a local unauthenticated HTTP status endpoint.
- The launcher consumes status only; it cannot request elevated operations through the monitor channel. If the monitor is unavailable, its credential is invalid, the IPC channel is untrusted or the status expires, the flower must show gray (or red when a verified error is reported), never green.
- The monitor and launcher lifecycle must be visible in the app's diagnostics. Startup-at-login remains opt-in; no hidden background service is installed without owner consent.

### Tray icon and connection status

- The flower is the persistent entry point to the application; do not create separate tray icons for Desktop and Server.
- The flower changes color according to the actual configured status signal:
  - **Green:** the configured target (local Mother core or explicitly configured remote endpoint) is online and has passed its health check.
  - **Gray:** offline, disconnected or not currently verified as online.
  - **Red:** an explicit connection or service error has been detected.
- Do not show green merely because the local desktop process is running. The color reflects verified service connectivity, not application process state.
- If Mother core and Android Bridge have different health states, the interface must show them separately; the primary tray signal must be clearly identified and must not hide the other state.
- Provide an accessible tooltip/status description so color is not the only means of communicating state.

### Interface switcher

The current Android + Mother Desktop test pair does not require a third Server application or a three-process launcher. Any future switcher between separately packaged Desktop and Server products requires a separate approved product-boundary decision. A launcher must not imply that a Server application exists in the current test setup.

### Lifecycle and behavior

- Closing or minimizing the active interface window returns the application to the tray only if tray mode is implemented and enabled; it does not silently stop local Mother services or background connectivity monitoring.
- An explicit **Exit** command is separate from closing/minimizing. Its lifecycle effects must be documented and must not terminate a separately managed process without owner-visible confirmation.
- If the configured Mother target is offline, the flower shows gray (or red for a detected error); local diagnostics remain accessible.
- Switching between available interfaces must preserve each interface's session/navigation state where practical and must not duplicate messages, commands, background jobs or service processes.
- Enforce a Windows single-instance lock for each application identity. A second launch must activate the existing process rather than duplicate it.
- Tray health checks must carry a monotonically increasing request sequence/generation. Apply a response only if it belongs to the newest outstanding check; discard late responses from older checks. A verified-online state expires after a defined freshness TTL and returns to gray until a newer successful check arrives.
- Startup-at-login remains opt-in and reversible. The tray icon must not imply hidden microphone capture, screen capture or unrestricted background activity.

### Acceptance criteria for the tray experience

- A single GLAFIRA flower icon is visible in the Windows notification area while the client is running in tray mode.
- Green/gray/red status reflects a verified configured target and is also available as accessible text.
- The current test setup does not require a third Server application.
- Closing/minimizing and explicit Exit have distinct, documented lifecycle behavior.
- Switching destinations does not create duplicate service processes or bypass authorization.

## 7. Delivery sequence

1. **Specification and contract alignment:** align Mother Desktop's local core with Android, Core and Bridge boundaries; any future remote Mother service requires a separate decision.
2. **Scaffold after ADR acceptance:** implement the desktop shell and frontend using the exact stack and versions approved in the accepted architecture decision record. The candidate list in section 2 is not a mandatory acceptance target; if the ADR selects an alternative, scaffold and test that approved alternative.
3. **Local connectivity:** implement authenticated/local health status for Mother core and Bridge with explicit endpoint identity and clear separation of their health states.
4. **Owner UI foundation:** navigation, environment indicator, connection state, accessible layout and diagnostics.
5. **Authorized operations:** add one service contract at a time, with permission checks, confirmation, idempotency and audit evidence.
6. **Release pipeline:** signed Windows artifacts, updater manifest, key custody and signature-failure tests.
7. **Acceptance:** clean Windows installation, upgrade, signature rejection, offline behavior, revoked-session behavior, local backend unavailable/restart, credential protection and audit verification.

No phase is complete merely because its design is documented.

## 8. Acceptance criteria

- Mother Desktop is clearly separated from GLAFIRA Android, GLAFIRA Desktop and GLAFIRA Agent.
- The current integration-test pair works without a third GLAFIRA Server application.
- Mother Desktop uses its local Mother core; Android retains its own mobile core and local SQLite.
- The application uses the exact desktop stack and versions approved by the accepted architecture decision record and passes reproducible CI checks for that chosen stack. No candidate stack is mandatory before the ADR is accepted.
- Local Bridge requests use the accepted device authentication and Core authorization boundaries; any future remote requests use authenticated TLS and server-side authorization.
- Local AI access is explicitly configured and does not expose an unauthenticated service beyond loopback by default.
- Provider routing, project isolation and owner approval cannot be bypassed through the desktop UI.
- Secrets are protected by the OS and never appear in frontend storage or logs.
- Release artifacts are signed; invalid or missing signatures are rejected.
- An installed supported version can update from a trusted release, and interrupted/failed updates have a documented recovery path.
- Unsupported or unimplemented service operations are not represented as working features.

## 9. Explicit non-goals

- Requiring a third, separately deployed GLAFIRA Server application for the current Android + Mother Desktop integration test.
- Replacing the separate user-facing GLAFIRA Desktop client.
- Turning Mother Desktop into a second Core or an independent policy authority.
- Embedding Jan or NativeLab as mandatory runtime dependencies.
- Bundling or downloading large language models as part of the initial desktop installer.
- Exposing a local model endpoint directly to the public internet.
- Implementing new token, wallet, VPN, identity or scheduler services solely in the desktop UI.

---

This document records an intended architecture and selected technology direction. It does not establish that the desktop client, updater, local AI bridge, APIs, CI workflow or any listed UI capability has been implemented or accepted.


## 10. Current Android pairing and synchronization behavior

This section is normative for the current two-app integration test and is detailed in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).

- Pair only with GLAFIRA Android on the phone; do not require a third GLAFIRA Server application.
- Mother Desktop contains its own small local Mother core and SQLite. Android retains its own mobile core and SQLite.
- Bridge connects the two applications using REST + WebSocket. Android remains locally usable while the laptop/Mother Desktop is unavailable.
- Synchronization resumes automatically after reconnection. There is no manual “Synchronize now” command.
- Mother Desktop is authoritative for conflicts on explicitly shared/synchronized records, regardless of timestamps. Android-only local records are not overwritten.
- Android retains pending outbound changes in its local queue. The initial queue cap is 1 MiB and the owner may increase it in settings. Warn as the limit approaches. At capacity, block only new changes that require synchronization; preserve pending items and allow unrelated local work.
- Display queue size and remaining capacity only in Mother Desktop.
- Store the full synchronization journal only on Mother Desktop. Retain it for 90 days, then delete automatically without archive. Android retains only operational outbox/retry/acknowledgement state.
- Notify the owner only about synchronization errors and conflicts. Successful sync is shown as ordinary interface status.
- A successful network send is not proof of a committed sync. Pending operations remain until durable acknowledgement; retries must be idempotent.
- Keep Bridge connectivity and local Mother core health as separate status signals. Do not report the entire system online solely because the desktop process is running.

These are owner-approved requirements, not evidence that the corresponding runtime functions exist. Their implementation and tests must update [the implementation register](../IMPLEMENTATION_REGISTER.md).

## Owner-approved scope and Tauri security clarification (ADR-0006)

- Tauri 2 + Rust is the accepted shell/host for Mother Desktop and future Desktop Node; keep the applications and their privilege boundaries separate.
- Use the official `tauri-plugin-updater` with Ed25519-signed artifacts. The private signing key is held only in protected GitHub Actions Secrets; the public verification key is embedded in trusted updater configuration, including `tauri.conf.json`.
- Publish a signed updater manifest only after every referenced release artifact is present and signature-verified. Define a signed rollback/recovery policy; unsigned downgrade is prohibited.
- Use capability-based permissions and narrowly scoped Rust commands. Desktop Node must not receive broad shell or arbitrary host-command execution.
- Remote connections require TLS/HTTPS, authentication, scoped authorization, replay protection, credential rotation and audit of dangerous Mother actions.
- RRS/WS13–WS16 features are frozen until v1.0 and must not be treated as Mother Desktop MVP requirements. See [Product Scope Freeze](PRODUCT_SCOPE_FREEZE.md).
\n\n## Server exposure and owner session controls (ADR-0008)\n\nThe local profile binds locally by default. LAN access requires explicit trusted-device configuration. Remote access is disabled by default and may be enabled only after the owner completes the TLS, strong-authentication, device-pairing, rate-limit, replay-protection and audit checklist. Port forwarding, reverse proxy and tunnel configuration require owner confirmation and visible audit records. Session idle lock defaults to 15 minutes (owner-configurable from 1–60 minutes); destructive/security-sensitive operations require step-up authentication. Device access revocation does not automatically wipe device-local data.\n