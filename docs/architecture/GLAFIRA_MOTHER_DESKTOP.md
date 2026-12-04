# GLAFIRA Mother Desktop — product and engineering specification

**Date:** 2026-12-04  
**Status:** owner-provided architecture direction; documentation only  
**Implementation status:** not implemented or verified by this document

## 1. Purpose and product boundary

GLAFIRA Mother Desktop is the Windows-first desktop administration and operations client for the owner-operated GLAFIRA-Mother control plane. It provides the owner's desktop interface to Mother services; it is not the Mother server itself and does not become an independent authority for identity, policy, provider routing, permissions, token issuance or ledger state.

Keep these products distinct:

- **GLAFIRA-Mother (server/control plane):** authoritative network services and APIs described in the project's accepted Mother/network specifications.
- **GLAFIRA Mother Desktop:** owner's desktop administration client for the Mother control plane, including operational views and owner-authorized administration.
- **GLAFIRA Desktop:** the separate user-facing desktop companion; it is not the Mother administration client.
- **GLAFIRA Agent:** a subordinate execution worker, not a second Mother or a replacement for the desktop client.
- **GLAFIRA Core:** policy and task authority according to the accepted Core and Bridge specifications. A desktop UI must not bypass Core/Mother authorization boundaries.

The desktop client may connect to the owner's remote Mother server and to explicitly configured local AI services on the same workstation. These are separate connection targets and trust boundaries.

## 2. Candidate desktop foundation — pending ADR acceptance

The following is the proposed implementation stack, not an approved dependency selection. Before adoption, create and obtain acceptance of the relevant ADR; compare viable alternatives and record exact supported versions, license obligations, maintenance status, Windows compatibility and security review. Until that decision is accepted, implementers must not treat this list as authorization to add dependencies. Candidate stack:

- Tauri 2 as the desktop shell and Rust host boundary;
- React 19 and TypeScript for the UI;
- Vite for development and production bundling;
- Tailwind CSS 4 and shadcn/ui for the component and styling foundation;
- Zustand for ephemeral client/UI state;
- TanStack Query for remote and local service data fetching, cache, invalidation and synchronization.

If the accepted ADR selects the Tauri 2 + React + TypeScript + Tailwind candidate, use a maintained starter for that exact stack rather than recreating standard frontend infrastructure. If the ADR selects another shell or UI stack, use a maintained starter for that approved stack and do not apply Tauri-specific setup. Review maintenance activity, dependency versions, license, security posture, Windows build support and unnecessary features before adoption. A starter is not an approved runtime dependency until that review is recorded.

Zustand must not become a second source of truth for server-owned state. TanStack Query caches data returned by Mother/FastAPI/Ollama; authoritative changes remain on the service that owns the data. UI-only transient state (open panels, selected tab, temporary filters) belongs in Zustand or component state.

## 3. Architecture and service boundaries

### 3.1 Desktop layers

1. **React presentation:** administration screens, dashboards, settings, connection status, operational logs and owner confirmation flows.
2. **Frontend application state:** Zustand for transient UI state; TanStack Query for request lifecycle and cache.
3. **Native host-command boundary:** narrowly scoped commands in the ADR-approved shell for OS integration, secure local configuration access, process lifecycle and approved local-service operations.
4. **Service adapters:** typed clients for Mother APIs, the existing FastAPI service and Ollama's local HTTP API.
5. **Operating-system integration:** Windows credential protection, installer/update lifecycle, notifications and controlled process management.

Do not put secrets, authorization decisions or unrestricted process execution in the UI layer. The selected shell's native commands must validate inputs and enforce explicit allowlists. Apply that shell's least-privilege capability model and avoid broad shell, filesystem or arbitrary URL capabilities.

### 3.2 Mother connection

Mother Desktop connects to the authoritative Mother control-plane endpoints over authenticated TLS. It must show the selected server identity/environment, connection health, authenticated owner identity, permission scope and last successful synchronization. Administrative operations must be authorized by Mother and recorded in its audit trail; hiding a UI control is not authorization.

The client must fail closed when server identity, authentication, authorization or operation outcome is uncertain. Retrying a write requires an idempotency key or an explicit status reconciliation. Do not infer success from a timeout.

### 3.3 Local AI connection

The preferred first integration is to reuse an existing FastAPI + Ollama stack where one is part of the accepted deployment, rather than embedding another model runtime or building a second orchestration backend.

- Connect to a remote configured FastAPI endpoint over TLS using its existing authenticated contract. Never send credentials over plain HTTP to a remote endpoint.
- Prefer routing local inference requests through Core so the same policy, project isolation, authorization and audit controls apply. A direct local Ollama connection is allowed only when a separately enforced local authorization boundary validates the user, project, data classification, model and exact request before any prompt or file is sent; client-side UI filtering alone is never sufficient.
- Treat remote Mother/FastAPI and local Ollama as different endpoints with independent health, credentials, trust and policy.
- Keep model/provider selection and task authorization under the existing Core/provider-routing policy. The UI may request a model or display configuration, but must not bypass policy or silently substitute providers. When direct local inference is enabled, the independent local authorization boundary must enforce the same applicable policy and produce an auditable decision.
- Local model availability does not imply permission to use private project data. Apply project isolation and data-sharing rules before sending prompts or files.
- Default local Ollama access to loopback only. Do not expose an unauthenticated Ollama endpoint to LAN/WAN. If remote access is deliberately enabled later, require an authenticated, encrypted and owner-approved gateway.
- Surface offline state, selected model, endpoint and actionable connection errors. Never report an inference as completed until the backend confirms its result.

Ollama's OpenAI compatibility is the minimal-integration path. A direct llama.cpp/llama-server adapter may be evaluated later behind the same provider-neutral interface; it is not a prerequisite for the first Mother Desktop milestone.

### 3.4 Reference projects, not embedded dependencies

- **Jan (Apache-2.0):** reference implementation for an offline-first desktop AI client, local server and MCP integration. It may inform UX and API integration. Embedding Jan's core or redistributing its components requires a separate dependency and license review.
- **NativeLab (AGPL-3.0):** reference only for llama.cpp process lifecycle and model acquisition ideas. Do not copy, link, embed or redistribute its code without an explicit AGPL compatibility and distribution review.
- Neither project is required at runtime in Mother Desktop.

## 4. Secure updater and release distribution

A production-distributed Mother Desktop build must have a secure update path. If the accepted ADR selects Tauri 2, use the official Tauri 2 updater plugin (tauri-plugin-updater) with GitHub Releases as the initial release channel. If the ADR selects another shell, use an updater supported by that shell and preserve the signing, trust-anchor, key-rotation, recovery and publication guarantees below; do not apply Tauri-specific configuration or commands to a non-Tauri build.

Expected release flow:

1. Establish an offline root signing key whose public key is embedded in installed clients as the trust anchor. Keep the root private key encrypted offline under owner control; it is never available to CI.
2. Create a separate release-signing key pair. Store the active release private key only in protected GitHub Actions Secrets (for Tauri, for example, TAURI_SIGNING_PRIVATE_KEY and its required password secret; for another shell, use that updater's equivalent secret inputs). Never commit it, include it in build artifacts or place it in the installed client. An encrypted offline recovery copy of this release key may be held under owner control; this is the only permitted private-key copy outside CI and must be access-controlled and periodically recovery-tested.
3. Publish versioned updater keyset metadata that is signed by the offline root key. Installed clients trust only keyset metadata whose root signature verifies and whose version is newer than the locally accepted version. The keyset identifies the active release public key; the release private key is not embedded in clients.
4. Put the root public verification key and initial signed keyset in the selected updater's protected bootstrap trust data (for Tauri, its updater configuration). Generate updater artifacts and detached signatures with the active release key.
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
- If Tauri is selected, use least-privilege Tauri capabilities and narrowly scoped commands, and review the Tauri permission/capability manifest as part of each feature. Any alternative shell must enforce equivalent least-privilege host permissions and command allowlists.
- Restrict local AI connections to explicitly configured endpoints; validate schemes, hosts and ports and prevent arbitrary URL or SSRF-style access through privileged commands.
- Do not enable unrestricted shell execution, arbitrary filesystem access, silent startup persistence, microphone capture or screen capture.
- Any process start/stop feature must use a fixed executable allowlist, validated arguments, bounded output capture and explicit owner-visible controls.
- Destructive, financial, publishing, credential, account, token-ledger and network-policy operations must follow the existing Mother/Core approval and audit requirements.
- Do not log access tokens, signing material, prompts containing private data or full sensitive request/response bodies.

## 6. UI and operational behavior

Mother Desktop should provide an owner-oriented administration interface rather than duplicating the consumer chat client. Initial screen groups may include:

- Mother server connection and environment identity;
- service health and operational status;
- account/device administration and revocation;
- task/network overview and bounded worker status;
- model/provider configuration visibility and local Ollama health;
- token ledger and billing views with read-only-by-default presentation;
- approvals and audit history;
- release/update status and diagnostics.

These are target UI areas, not claims that corresponding backend APIs or production operations already exist. Each screen must be backed by an accepted service contract. Unsupported operations must be clearly marked unavailable rather than simulated.

## 6.1 Single tray flower and two interface modes

Mother Desktop has one persistent Windows notification-area (system tray) entry. Its tray icon is the GLAFIRA five-petal flower mark. The application can remain minimized to this icon without keeping a full window open.

### Authenticated health source and local status channel

- A dedicated **Mother Connectivity Monitor** component is responsible for authenticated Mother health checks while the tray launcher is running, including when both Desktop and Server windows are closed. The monitor is a distinct, least-privilege component; it is not the Server administration console and cannot perform administrative operations.
- The monitor uses a dedicated read-only health credential/scope stored with Windows-protected credential storage. It must not receive, cache or share Mother administrator credentials, signing keys or general-purpose API tokens.
- The monitor calls only the configured Mother health endpoint over authenticated TLS, validates the configured server identity, and emits a minimal status record: environment/server identifier, online/offline/error state, request generation, check timestamp and expiry. It must not forward prompts, user data or administrative payloads.
- The monitor publishes status to the tray launcher through a local Windows named pipe (or an equivalently ACL-protected local IPC mechanism). Restrict access to the current owner account and the exact launcher identity; validate message schema and freshness. Do not expose a local unauthenticated HTTP status endpoint.
- The launcher consumes status only; it cannot request elevated operations through the monitor channel. If the monitor is unavailable, its credential is invalid, the IPC channel is untrusted or the status expires, the flower must show gray (or red when a verified error is reported), never green.
- The monitor and launcher lifecycle must be visible in the app's diagnostics. Startup-at-login remains opt-in; no hidden background service is installed without owner consent.

### Tray icon and connection status

- The flower is the persistent entry point to the application; do not create separate tray icons for Desktop and Server.
- The flower changes color according to the actual connection state:
  - **Green:** the configured Mother/server connection is online and has passed its health check.
  - **Gray:** offline, disconnected or not currently verified as online.
  - **Red:** an explicit connection or service error has been detected.
- Do not show green merely because the local desktop process is running. The color reflects verified service connectivity, not application process state.
- If Mother and a separately configured local AI backend have different health states, the tray's primary color reflects Mother connectivity; the opened switcher or interface must show the local AI status separately.
- Provide an accessible tooltip/status description so color is not the only means of communicating state.

### Two-position interface switcher

Clicking the flower opens a compact switcher with exactly two destinations:

1. **Desktop** — opens the regular user-facing Windows GLAFIRA Desktop interface.
2. **Server** — opens the GLAFIRA server/Mother administration interface.

Selecting a destination launches or activates a separately identified application. GLAFIRA Desktop and the Server/Mother administration console must have distinct executable/package identities, application IDs, signing identities, credential stores, permission/capability scopes and update channels. The switcher must not host them as two views inside one shared application/runtime identity. A dedicated tray launcher may own the single flower icon and activate the appropriate separately identified application; the child applications must not create duplicate tray icons. The launcher is navigation only and does not share privileged credentials or elevate the Desktop process.

The switcher is a launcher/navigation surface, not a third full application mode. The flower remains available in the dedicated tray launcher so the owner can switch between Desktop and Server again.

### Lifecycle and behavior

- Closing or minimizing the active interface window returns the application to the tray; it does not silently stop Mother services or background connectivity monitoring.
- An explicit **Exit** command is exposed by the single tray launcher and is separate from closing/minimizing. The tray launcher is the lifecycle coordinator: Exit must stop the Mother Connectivity Monitor, cancel and await any in-flight health request, expire the last published status, close the local IPC channel, remove the flower icon and terminate the launcher. It must not leave authenticated health polling or a stale green status running in the background. Separately launched GLAFIRA Desktop and Server/Mother Console child applications remain open; Exit stops only the launcher and monitor. Any other launcher-owned local process must be stopped or safely handed off according to its process lifecycle contract.
- If the Mother server is offline, the flower shows gray (or red for a detected error); the switcher remains available so the owner can still open the Desktop interface and inspect the Server interface's offline/diagnostic state.
- Switching between Desktop and Server must preserve each interface's session/navigation state where practical and must not duplicate messages, commands, background jobs or service processes.
- Enforce a Windows single-instance lock for the tray launcher (for example, a named mutex). A second launch must signal and activate the existing launcher, never create a second flower/tray process or duplicate connectivity monitoring. Each separately identified child application must also enforce single-instance activation for its own app identity.
- Tray health checks must carry a monotonically increasing request sequence/generation. Apply a response only if it belongs to the newest outstanding check; discard late responses from older checks. A verified-online state expires after a defined freshness TTL and returns to gray until a newer successful check arrives.
- The two destinations must retain their own authorization and data boundaries. Showing the Server interface does not grant administrative rights by itself; Mother still authenticates and authorizes every administrative operation.
- Startup-at-login remains opt-in and reversible. The tray icon must not imply hidden microphone capture, screen capture or unrestricted background activity.

### Acceptance criteria for the tray experience

- A single GLAFIRA flower icon is visible in the Windows notification area while the client is running in tray mode.
- Green/gray/red status reflects verified online/offline/error state and is also available as accessible text.
- Clicking the flower presents exactly two destinations: Desktop and Server.
- Desktop opens the regular Windows GLAFIRA Desktop interface; Server opens the GLAFIRA server/Mother administration interface.
- Closing either child interface returns control to the tray launcher without terminating it; explicit Exit on the tray launcher stops and awaits the monitor, expires status, closes IPC, removes the flower icon and terminates the launcher. Separately launched Desktop and Server/Mother Console child applications remain open.
- Switching destinations does not create duplicate service processes or bypass authorization.

## 7. Delivery sequence

1. **Specification and contract alignment:** reconcile Mother Desktop with Mother server, Core, Bridge, identity, audit and existing GLAFIRA Desktop boundaries.
2. **Scaffold after ADR acceptance:** implement the desktop shell and frontend using the exact stack and versions approved in the accepted architecture decision record. The candidate list in section 2 is not a mandatory acceptance target; if the ADR selects an alternative, scaffold and test that approved alternative.
3. **Read-only connectivity:** implement authenticated Mother health/status and local Ollama/FastAPI health checks with explicit endpoint identity.
4. **Owner UI foundation:** navigation, environment indicator, connection state, accessible layout and diagnostics.
5. **Authorized operations:** add one service contract at a time, with permission checks, confirmation, idempotency and audit evidence.
6. **Release pipeline:** signed Windows artifacts, updater manifest, key custody and signature-failure tests.
7. **Acceptance:** clean Windows installation, upgrade, signature rejection, offline behavior, revoked-session behavior, local backend unavailable/restart, credential protection and audit verification.

No phase is complete merely because its design is documented.

## 8. Acceptance criteria

- Mother Desktop is clearly separated from the Mother server, GLAFIRA Desktop and GLAFIRA Agent.
- The application uses the exact desktop stack and versions approved by the accepted architecture decision record and passes reproducible CI checks for that chosen stack. No candidate stack is mandatory before the ADR is accepted.
- Mother API requests use authenticated TLS and server-side authorization; sensitive actions are audited.
- Local Ollama access is explicitly configured and does not expose an unauthenticated service beyond loopback by default.
- FastAPI and Ollama connection failures are distinguishable from Mother server failures.
- Provider routing, project isolation and owner approval cannot be bypassed through the desktop UI.
- Secrets are protected by the OS and never appear in frontend storage or logs.
- Release artifacts are signed; invalid or missing signatures are rejected.
- An installed supported version can update from a trusted release, and interrupted/failed updates have a documented recovery path.
- Unsupported or unimplemented service operations are not represented as working features.

## 9. Explicit non-goals

- Replacing GLAFIRA-Mother server services with a desktop process.
- Replacing the separate user-facing GLAFIRA Desktop client.
- Turning Mother Desktop into a second Core or an independent policy authority.
- Embedding Jan or NativeLab as mandatory runtime dependencies.
- Bundling or downloading large language models as part of the initial desktop installer.
- Exposing Ollama directly to the public internet.
- Implementing new token, wallet, VPN, identity or scheduler services solely in the desktop UI.

---

This document records an intended architecture and selected technology direction. It does not establish that the desktop client, updater, local AI bridge, APIs, CI workflow or any listed UI capability has been implemented or accepted.
