# HISTORICAL SPECIFICATION — SUPERSEDED FOR STAGE 1

> **Status: superseded where it conflicts with the accepted Stage 1 architecture.**
>
> This document preserves the 2026-12-05 server-hosted Mother / Server Desktop proposal as historical design context. It is **not** the current Stage 1 implementation specification.
>
> The owner-accepted ADR-0010–ADR-0016 and the current `STATUS.md` define Stage 1 as:
> - Windows Desktop: Tauri 2 + React/TypeScript shell;
> - Windows Core Lite: separate Python 3.12 / FastAPI process and the sole Stage 1 shared-data authority;
> - SQLite: owned exclusively by Core Lite;
> - Android: authenticated client of Core Lite through the approved Bridge;
> - no rented server, PostgreSQL, Redis/Valkey, cloud Mother, or server-hosted LLM is required for Stage 1.
>
> Therefore, statements below that require a server-hosted Mother in Stage 1, prohibit a local Windows Core Lite, or describe Android and Desktop as clients of a remote Stage 1 Mother are obsolete and must not be used to guide Stage 1 implementation. Stage 2 server architecture remains deferred and must follow its own accepted ADRs and scope.
>
> For current implementation status, consult `STATUS.md` and `docs/IMPLEMENTATION_REGISTER.md`. For normative architecture, consult `docs/architecture/adr/0010-stage1-authority-model.md` through `0016-stage1-owner-authentication-cryptography.md`.
>
> This notice does not approve new infrastructure, dependencies, external data transfer, or changes to accepted identity/security decisions.

---

# GLAFIRA Server Desktop — product and engineering specification

> **OWNER-APPROVED TOPOLOGY — 2026-12-05.** Stage 1 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**. The **GLAFIRA Mother main Core runs on the server**, together with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces. These are server runtime infrastructure, not a third application and not a local sidecar hosted by this desktop client.
>
> **GLAFIRA Server Desktop** is a full desktop client. It includes ordinary GLAFIRA Desktop user-facing capabilities plus approved server-administration interfaces and modules. The later ordinary **GLAFIRA Desktop** is a profile/build of the same modular codebase that excludes server-administration modules; it is not a separate Stage 1 application.
>
> Android and Server Desktop are authenticated clients of the server-hosted Mother. Stage 1 has no local Mother Core sidecar in Server Desktop, no authoritative local Mother Core on Windows, and no automatic authority failover to a client. This is an architecture specification, not evidence of implementation.

**Date:** 2026-12-05  
**Status:** owner-approved architecture specification; implementation must be verified separately  
**Implementation status:** not implemented or verified by this document

## 1. Purpose and product boundary

This document specifies the Windows **GLAFIRA Server Desktop** client for the Stage 1 server-hosted topology.

- **GLAFIRA Server Desktop:** Windows client for ordinary GLAFIRA user capabilities and approved server-administration modules.
- **GLAFIRA Android:** authenticated Android client of the same server-hosted Mother Core.
- **GLAFIRA Mother main Core:** server-side authority for identity, policy, permissions, task orchestration and server-owned data, according to accepted Core specifications.
- **Server runtime infrastructure:** server-hosted Core, three owner-selected autonomous language models, persistent storage, bot containers and isolated workspaces. This is infrastructure, not another user-facing application.
- **GLAFIRA Desktop (ordinary profile):** later profile/build of the shared modular desktop codebase with server-administration modules excluded.
- **GLAFIRA Agent:** subordinate execution worker, not a user-facing Stage 1 application and not a second Mother.
- **Bridge:** authenticated transport and synchronization boundary. It is not an independent authority for identity, policy, permissions, tasks or ledger state.

The server may initially be implemented as a modular monolith. Logical planes and module boundaries do not require microservices.

## 2. Accepted desktop foundation

The accepted desktop shell is **Tauri 2 + Rust**. The accepted frontend direction is **React + TypeScript + Vite**. Preserve these decisions unless a later owner-approved ADR explicitly supersedes them.

The frontend contract requires Zod runtime validation for every server request and response before data enters application state, and TanStack Query for server-state lifecycle, cache, invalidation and reconciliation. Zustand or component state is limited to transient UI state; it is not a second source of truth. Exact versions and licenses remain subject to review.

Responsibilities:

1. **React presentation:** ordinary desktop features, server administration screens, dashboards, settings, connection status, operational logs and owner confirmation flows.
2. **Frontend state:** transient UI state only. Cached server data is a client-side projection, never an authority.
3. **Tauri/Rust host boundary:** narrowly scoped OS integration, secure local configuration access, notifications and approved local operations. It does not supervise or host the Mother Core.
4. **Service adapters:** typed clients for authenticated server API/Bridge contracts once those contracts are specified.
5. **Operating-system integration:** Windows credential protection, installer/update lifecycle and notifications.

Do not put secrets, authorization decisions or unrestricted process execution in the UI. Native commands must validate inputs and enforce explicit allowlists. Avoid broad shell, filesystem or arbitrary URL capabilities.

## 3. Client/server authority and connectivity

### 3.1 Server-hosted Mother

The server-hosted Mother Core is the single Stage 1 authority for server-owned state. Server Desktop and Android authenticate to it through explicit service boundaries.

- The desktop client must not start, bundle, supervise or silently substitute a local authoritative Mother Core.
- Do not implement loopback-only Core communication as the desktop's primary Mother connection.
- Do not switch authority between local and remote Core based on connectivity.
- Do not represent a Windows-local database or cache as authoritative server persistence.
- Server API, Bridge protocol, endpoint paths, schemas and transport details must be specified in their owning contracts/ADRs. This document does not invent endpoints or message formats.
- The client must display selected server identity/environment, authenticated owner identity, permission scope, connection health and last successful synchronization when those values are available from the approved contract.
- Administrative operations must be authorized by the server and recorded in its audit trail. Hiding a UI control is not authorization.
- The client must fail closed when server identity, authentication, authorization or operation outcome is uncertain. A timeout is not proof of success. Every side-effecting write must carry a stable idempotency key; status reconciliation is an additional safeguard for uncertain outcomes, not a substitute for idempotency.

### 3.2 Outage and offline behavior

When the server is unavailable:

- The client may retain UI/navigation state, explicitly permitted read-only cache, local drafts and a bounded outbound queue only where the owning synchronization contract permits it.
- Any retained client-side SQLite database containing permitted cache, drafts or queued operations must use the accepted SQLCipher full-database encryption target, subject to the minimum-device acceptance gate. AES-GCM field-level encryption is only a partial interim fallback where full-database encryption cannot yet be delivered; it is not equivalent to full-database encryption.
- Server-owned tasks and administrative operations remain pending or unavailable; the client must not claim they completed.
- No client-side local Core takes over identity, policy, task or ledger authority.
- No silent local/server authority failover is allowed.
- On reconnection, the client reconciles pending operations using durable server acknowledgements and approved idempotency/conflict rules.
- Cached data must be visibly identified as cached and subject to its approved freshness/retention policy.

Exact offline queue limits, conflict policy, data classes and retention rules belong in canonical sync/API specifications, not in an independently invented desktop-only policy.

### 3.3 Local operating-system functions

Local desktop functions (window state, notifications, secure device-bound credentials and explicitly approved file selection) may run on Windows. They must not be confused with server-owned business logic or authoritative persistence.

The server-side model runtime is not a desktop-local model service. Any future local inference feature requires a separate owner-approved architecture decision, explicit data/policy boundaries and an update to the canonical topology.

## 4. Application profiles and module separation

The shared desktop codebase must define explicit capability profiles:

- **Server Desktop profile (Stage 1):** ordinary desktop capabilities plus approved server-administration modules.
- **Ordinary Desktop profile (later):** ordinary user-facing capabilities only; server-administration modules are excluded from its build and authorization surface.

Do not create a separate Stage 1 Server application or a third user-facing product. Do not assume hiding admin navigation is sufficient to remove privileged functionality: exclude server-only modules from the ordinary build and enforce authorization server-side.

A module's presence in a build does not grant permission to execute its operations. The server remains the authorization authority.

## 5. Server and model runtime boundary

The server hosts the Mother Core, the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.

Deployment details remain open until specified in their owning ADRs or deployment documents:

- server operating system, hardware and physical/cloud placement;
- process supervisor and service lifecycle;
- exact three model identities, versions, quantization and resource allocation;
- inference routing, concurrency and fallback policy;
- authoritative database schema and data ownership split;
- API/Bridge transport, authentication and versioning;
- task scheduler, worker isolation and resource limits;
- encryption, key custody and rotation;
- backup, restore, disaster recovery and retention;
- licensing and pinned dependency versions.

Do not infer or hardcode these details from the legacy local-sidecar design.

## 6. Security and permissions

- Use Windows-protected credential storage (DPAPI-backed or an appropriately reviewed OS credential store) for device-bound credentials. Do not store secrets in plaintext frontend storage, logs, crash reports or synchronized project memory.
- Use Tauri 2 least-privilege capabilities and narrowly scoped Rust commands. Review permission/capability changes with each feature.
- Restrict privileged local operations to fixed allowlists and validated arguments. Do not enable unrestricted shell execution or arbitrary filesystem access.
- Remote connections require TLS/HTTPS, authentication, scoped authorization, replay protection, credential rotation and audit of sensitive Mother actions, as defined by the accepted server security contract.
- Server remote access is disabled by default. Enabling access beyond the owner's trusted local network requires explicit owner opt-in after a clear exposure warning and checklist covering reachable interfaces, authentication, firewall/router rules, data exposure, revocation and how to disable access again. No workflow may silently expose the server to the internet.
- Ordinary user sessions and privileged administration sessions are distinct. Privileged controls require a separate administrator session; lock the session after the approved idle timeout and require fresh server-enforced step-up authentication for critical administrative actions. UI visibility is not an authorization boundary.
- Validate schemes, hosts and ports for privileged URL handling; prevent arbitrary URL/SSRF-style access through privileged commands.
- Do not enable silent startup persistence, microphone capture or screen capture.
- Financial, legal, publishing, credential, account, token-ledger and network-policy operations must follow existing Mother/Core approval and audit requirements.
- Do not log access tokens, signing material, prompts containing private data or full sensitive request/response bodies.
- Device revocation and device-local data handling must follow the approved identity and retention policy; do not invent automatic wipe behavior.

## 7. Secure updater and release distribution

A production Server Desktop build must use the official Tauri 2 updater plugin (tauri-plugin-updater) with GitHub Releases as the initial release channel, preserving these guarantees:

1. Establish an offline root signing key whose public key is embedded in installed clients as the trust anchor. Keep the root private key encrypted offline under owner control; it is never available to CI.
2. Create a separate release-signing key pair. Store the active release private key only in protected GitHub Actions Secrets (for example, TAURI_SIGNING_PRIVATE_KEY and its required password secret, if configured). Never commit it, include it in build artifacts or place it in the installed client. An encrypted offline recovery copy must be access-controlled under owner custody, unavailable to CI and routine operators, and periodically tested through a documented isolated recovery exercise; record the test result without exposing key material.
3. Publish versioned updater keyset metadata signed by the offline root key. Clients trust only valid keyset metadata whose version is newer than the locally accepted version. The keyset identifies the active release public key.
4. Put the root public verification key and initial signed keyset in Tauri updater bootstrap trust data. Generate updater artifacts and detached signatures with the active release key.
5. If a release key is compromised, the installed client verifies a higher-version keyset directly with the offline root public key already embedded as its trust anchor, rejects rollback, persists the accepted keyset version and activates the replacement release public key before verifying any artifact signed by that replacement key. The keyset signature must not depend on the compromised release key. The new artifact is installed only after its signature validates under the newly trusted release key.
6. If the root key is compromised or unavailable, do not self-update through the compromised trust chain. Use a clean reinstall from an independently trusted channel and verify the replacement root out of band.
7. Generate and sign all artifacts in CI. Upload them as an unpublished/draft release, verify every artifact's existence, digest and signature, then publish the updater manifest (commonly latest.json) last. On failure, keep the release unpublished and do not expose a partial manifest.
8. Clients must verify keyset, manifest and artifact signatures before installation, enforce monotonic keyset/version state and present update state clearly. Downloads may be automatic if the owner enables them, but installation and any restart require explicit owner confirmation; never silently install an update or interrupt owner work.
9. Test clean install, supported upgrade, release-key rollover, root-key recovery, invalid signature rejection, missing-artifact failure, interrupted installation and recovery before production rollout.

Exact configuration keys, CLI flags, action inputs and manifest behavior must be checked against pinned versions during implementation. These requirements are architectural guidance, not a tested workflow. Any alternative distribution channel must preserve signature verification and a trustworthy update origin.

## 8. User interface and operational behavior

Server Desktop should provide ordinary desktop capabilities plus approved owner-oriented administration. Candidate screen groups include ordinary GLAFIRA chat, server connectivity/environment identity, account/device administration where supported, task/network overview, worker status, model/provider health, approvals/audit history, read-only token ledger/billing views, release/update status and diagnostics.

These are target UI areas, not claims that corresponding APIs or production operations exist. Each screen must be backed by an accepted service contract. Unsupported operations must be clearly marked unavailable rather than simulated.

### 8.1 Tray icon and connectivity status

Server Desktop may use one persistent Windows notification-area entry with the GLAFIRA five-petal flower mark.

- **Green:** the configured server target passed an authenticated health check and the result is still fresh.
- **Gray:** offline, disconnected, not configured or not currently verified online.
- **Red:** a verified connection/service error has been detected.
- Do not show green merely because the desktop process is running.
- Show server connectivity separately from local desktop/OS status.
- Provide accessible text/tooltip; color must not be the only status signal.
- Health checks must use a read-only, narrowly scoped credential and must not expose administrator credentials or general-purpose tokens.
- Any local IPC between a tray launcher and monitor must be protected with Windows ACLs, validate message schema/freshness and permit status reporting only; it must not become a privileged command channel.
- Startup-at-login remains opt-in and reversible.
- Closing/minimizing and explicit Exit must have distinct documented behavior. The client must not silently terminate or manage server processes.

### 8.2 Lifecycle

- Enforce a Windows single-instance lock for the Server Desktop application identity.
- A second launch should activate the existing process rather than create duplicate client instances.
- A verified-online state expires after a defined freshness TTL and returns to gray until refreshed.
- Late health-check responses must not overwrite newer status.
- Tray mode must not imply hidden microphone capture, screen capture or unrestricted background activity.

## 9. Delivery sequence

1. Align desktop client modules with the canonical topology and approved API/Bridge contracts.
2. Scaffold the Tauri 2 + React + TypeScript + Vite client using pinned, reviewed dependencies.
3. Implement authenticated server identity, connectivity and session handling.
4. Implement ordinary user-facing desktop modules and the explicit Server Desktop profile.
5. Add one authorized server-administration contract at a time, with permission checks, confirmation, idempotency and audit evidence.
6. Implement signed Windows artifacts and updater verification/recovery tests.
7. Verify outage behavior, cached-data labeling, reconnection, revoked-session behavior, credential protection and audit evidence.

No phase is complete merely because its design is documented.

## 10. Acceptance criteria

- Stage 1 contains exactly two user-facing applications: GLAFIRA Android and GLAFIRA Server Desktop.
- The Mother main Core and its selected model/runtime/storage/worker infrastructure are server-hosted.
- Server Desktop is an authenticated client; it does not host or supervise a local authoritative Mother Core.
- The client never silently fails over to local authority.
- Outage behavior is limited to permitted UI state, cache, drafts and contract-defined pending operations.
- Ordinary Desktop and Server Desktop are profiles of the same modular desktop codebase; the ordinary profile excludes server-administration modules.
- The desktop shell and frontend follow the accepted Tauri 2 + Rust and React + TypeScript + Vite decisions.
- Server API/Bridge contracts, authorization and audit boundaries are explicit; the desktop UI cannot bypass them.
- Secrets are protected and never appear in frontend storage or logs.
- Release artifacts are signed; invalid or missing signatures are rejected.
- Unsupported or unimplemented operations are not represented as working features.
- CI and tests verify the selected stack and documented client/server boundary.

## 11. Explicit non-goals

- A local Mother Core sidecar inside Server Desktop in Stage 1.
- An authoritative Windows-local Mother Core or two independently authoritative Stage 1 cores.
- Automatic local/server authority switching or laptop-offline authoritative operation.
- A third user-facing GLAFIRA Server application.
- A separate Stage 1 ordinary GLAFIRA Desktop application.
- Treating Bridge as an identity, policy, task or ledger authority.
- Selecting unspecified server hardware, operating system, deployment provider, supervisor, model identities or API endpoints in this document.
- Implementing new token, wallet, VPN, identity or scheduler services solely in the desktop UI.

## 12. Related decisions and supersession

- ADR-0001: Core stack and runtime.
- ADR-0002: Android runtime boundary.
- ADR-0003: first-release platform scope.
- ADR-0004: account and tenant isolation.
- ADR-0005: retain only requirements compatible with the server-authoritative Stage 1 topology; legacy local-core/local-sync assumptions are superseded where conflicting.
- ADR-0006: Tauri 2 + Rust desktop shell/host.
- ADR-0007: server-hosted Mother topology and authority; earlier local-sidecar lifecycle assumptions are superseded by the owner-approved Stage 1 topology.
- ADR-0008: retain compatible privacy, retention, backup and remote-access controls; re-map local-hosting assumptions to the server deployment.
- ADR-0009: retain compatible client-shell, updater, operation-log, ACK, encryption and worker-isolation requirements only after mapping each to the server/client boundary. Local sidecar supervision, loopback-only Mother communication and Windows-local Core lifecycle assumptions are superseded for Stage 1.

The owner-approved canonical topology and P0.1 canonical ADR/topology baseline govern interpretation when legacy prose conflicts. Any unresolved technical detail must remain explicitly open until decided in its owning specification.

---
This document records intended architecture and selected technology direction. It does not establish that the desktop client, server runtime, updater, APIs, models, storage, containers, CI workflow or listed UI capabilities have been implemented or accepted.
