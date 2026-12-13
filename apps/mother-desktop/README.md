# GLAFIRA Server Desktop

The Stage 1 Windows desktop application is **GLAFIRA Server Desktop**. In Stage 1, Windows Desktop is also the host for the only shared business Core: a separate Python Core Lite process with SQLite. Core Lite now provides the opt-in TLS Bridge and signed device-claim endpoint; Desktop can issue the owner-controlled pairing QR. The Android QR scanner, Keystore-backed pairing client and pinned-TLS Bridge flow are implemented in the repository. Runtime acceptance remains pending: the API 33 instrumentation lane and a physical-device pairing run must pass before end-to-end pairing is claimed.

The product name **Server Desktop** describes the Stage 1 host/admin build profile; it does not mean that a separate remote server is required. Stage 2 moves shared authority to the full Mother Core and PostgreSQL. Tauri remains a client/UI shell and does not become a second business Core.

## Shared product architecture

The typed product registry in `src/product.ts` separates modules into:

- **Common modules:** overview, dialogue, projects, memory, tasks, agents, AI models, devices and settings.
- **Server modules:** GLAFIRA Mother runtime, server models, bot containers, workspaces, storage/backup, monitoring/logs and security.

The current Stage 1 build defaults to the Server Desktop profile. A later ordinary GLAFIRA Desktop build can select the `desktop` profile, retaining every common module while excluding server-only administration modules. This avoids maintaining two copies of the desktop client.

## Current implementation boundary

The Stage 1 Windows Desktop bundle now contains two separate processes:

1. **Tauri 2 + React/TypeScript shell** — presentation, navigation, tray and narrow operating-system integration. It does not own domain/business rules.
2. **Python Core Lite** — packaged Windows executable built from the existing FastAPI Core. It owns the local SQLite store and is started by Tauri during application setup.

Tauri resolves the bundled resource at `resources/core-lite/GLAFIRA-Core-Lite.exe`, starts it with a minimal environment, requires an explicit loopback bind announcement, and verifies `/health/ready` before reporting `Core Lite ready`. The Core process reuses the existing `%LOCALAPPDATA%\\GLAFIRA\\Mother` data directory (and therefore does not hide an existing SQLite journal in a new app-specific folder). Its stderr log is size-bounded and rotated. Tauri joins the startup and status workers and stops/reaps the child on normal application exit. On Windows, immediately after process creation the supervisor assigns Core Lite to a kill-on-job-close Windows Job Object; assignment failures terminate and reap the child. Once assigned, forced Desktop termination closes the Core process. The small interval between process creation and job assignment remains a known Windows process-launch limitation of the current standard-library spawn path; eliminating it requires a dedicated `CreateProcessW` launcher with a job-list process attribute. A live process whose readiness probe fails is shown as degraded, not stopped; startup diagnostics are visible in the UI. The UI polls the process status; it does not infer readiness from the presence of the executable alone.

The supervisor now generates a fresh 256-bit setup token and a separate 256-bit Core-identity secret from the operating-system cryptographic RNG for each Core process start, delivering both through a one-shot stdin pipe; neither is placed in the child environment, command line, log files or frontend IPC. Core stores both in mutable byte buffers, zeroizes the setup token after successful setup or immediately at startup when an owner already exists, and zeroizes the identity secret on shutdown. Core exposes only `owner_initialized` from `GET /auth/setup/status`. Tauri's narrow local HTTP bridge provides `owner_setup_status`, `owner_setup`, `owner_login`, `owner_session_status`, `owner_logout`, `owner_start_device_pairing` and `owner_cancel_device_pairing` IPC commands. The pairing commands return only the short-lived pairing code, signing challenge, Bridge URL, TLS certificate pin and expiry; the bearer session token remains Rust-only and is never placed in the QR payload. The setup token and Core-identity secret are briefly held by the supervisor and Core in memory; the bearer session token remains Rust-only. Credential-bearing HTTP buffers are zeroized when released, and no secret is returned to the WebView. The session token is not persisted. On normal Desktop shutdown, the supervisor attempts to revoke the cached Core session on a best-effort basis; if Core is unavailable, the server-side session may remain active until expiry. Desktop login is two-phase: Core creates a 60-second pending session without revoking any previously committed session; Tauri protects the new bearer with CryptProtectMemory, then commits it and extends it to the normal lifetime. If DPAPI protection or commit fails, Tauri cancels only the pending session, leaving existing committed sessions valid. A fresh 256-bit request ID binds the commit/cancel handoff, while a persistent per-client generation prevents stale concurrent attempts from committing. Login is non-idempotent: if its response is lost, Desktop does not replay the password or attempt to recover a raw bearer token; the pending session expires automatically. The ten-session cap includes all active sessions, including the same Desktop installation, and login never evicts an existing session. The bridge verifies a fresh HMAC-SHA256 challenge on the same TCP connection before sending credentials, also checks that the supervised Core child is still alive, accepts only loopback addresses, uses bounded timeouts and response sizes, and rejects chunked or malformed HTTP responses.

The local Core API remains bound to `127.0.0.1`. A separate opt-in TLS Bridge listener exposes only the device-session read and signed pairing-claim routes; owner administration and all other local APIs remain loopback-only. Desktop can create and cancel an owner-approved pairing challenge and render its QR locally. The Android scanner, device-approval screen and authenticated client transport are not yet implemented. Remaining work includes:
- Android QR scanning, device/session authorization and Bridge client integration;
- offline operation sync, durable ACK reconciliation or conflict handling;
- chat, project/memory domain persistence, task execution or agent orchestration;
- Model Router adapters or local/server model execution;
- Stage 2 Mother Core, PostgreSQL, Redis/Valkey, central identity or server operations;
- updater, backup/restore or data-recovery workflows. Password-authenticated owner-session recovery is available in the login gate; it revokes all active owner sessions across devices and requires the owner to sign in again. If its response is lost, Desktop checks the local session before returning to sign-in; it does not automatically repeat recovery, and a later explicit recovery revokes sessions active at that later time.

A missing or unhealthy Core does not prevent the shell from opening; the UI displays an unavailable state. No arbitrary desktop environment variables are passed to the child process; the two short-lived bootstrap secrets are delivered only through the one-shot stdin pipe described above.

## Requirements

- Node.js 22.12.0 for building the frontend.
- Rust 1.92.0 and the Windows MSVC build toolchain for building Tauri.
- WebView2 Runtime on the target Windows installation.
- The target PC does **not** need a separate Python installation: the Core Lite Python runtime is bundled in the Windows artifact.

The supported Windows 10 build matrix is not yet established. The Windows CI installer build is the compatibility evidence for the tested runner, not a blanket guarantee for every Windows 10 configuration.

## Development

From this directory, with a tested Core Lite artifact copied into `src-tauri/resources/core-lite/`:

~~~powershell
.\scripts\generate_windows_icon.ps1
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci
npm run typecheck
npm test
npm run tauri dev
~~~

Production Windows bundles:

~~~powershell
.\scripts\generate_windows_icon.ps1
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci
npm run tauri build
~~~

The Windows workflow builds Core Lite first, places that exact artifact in the Tauri resource directory, generates the Windows application icon from the owner-supplied transparent PNG at `docs/design/assets/glafira-logo.png` using `scripts/generate_windows_icon.ps1`, tests the Rust supervisor against the packaged executable, and then builds the NSIS/MSI installers. It also uploads generated lockfiles during initial lockfile bootstrapping; those lockfiles are committed before release qualification.

The future ordinary Desktop profile is selected at build time with `VITE_GLAFIRA_PRODUCT_VARIANT=desktop`; omit it (or use `server`) for the Stage 1 Server Desktop. No runtime UI toggle is provided.

## Direct dependency review

| Package | Pinned version | License | Purpose |
|---|---:|---|---|
| @tauri-apps/api | 2.13.0 | Apache-2.0 OR MIT | Tauri frontend API |
| @tauri-apps/cli | 2.13.0 | Apache-2.0 OR MIT | Desktop build CLI |
| tauri (crate) | 2.13.0 | Apache-2.0 OR MIT | Native desktop host and tray |
| serde_json (crate) | 1.0 (Cargo.lock generated by CI) | MIT OR Apache-2.0 | Parse Core Lite startup and readiness JSON records |
| hmac (crate) | 0.12.1 | MIT OR Apache-2.0 | Verify the Core-process identity challenge before sending credentials |
| sha2 (crate) | 0.10.9 | MIT OR Apache-2.0 | HMAC-SHA256 digest used by the local Core identity proof |
| tauri-build (crate) | 2.8.0 | Apache-2.0 OR MIT | Native build integration |
| windows-sys (crate) | 0.61.2 | MIT OR Apache-2.0 | Windows Job Object ownership and BCryptGenRandom setup-token generation |
| react, react-dom | 19.3.1 | MIT | UI |
| Nayuki QR Code generator (vendored TypeScript) | upstream commit 9a217d443937f60cc56c1458c39a211d7f2d3af5 | MIT | Local QR matrix encoding; no external service or network request |
| @types/react | 19.3.3 | MIT | React types |
| @types/react-dom | 19.3.0 | MIT | React DOM types |
| @vitejs/plugin-react | 6.3.1 | MIT | Vite React integration |
| typescript | 7.0.2 | Apache-2.0 | Static type checking |
| vite | 8.4.1 | MIT | Frontend build |

Versions were checked against upstream release/package metadata on 2026-12-05. This is a direct-dependency review only; transitive license and vulnerability review remains required before distribution.
