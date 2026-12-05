# GLAFIRA Mother Desktop

Unified Windows desktop application shell for two modes:

- **GLAFIRA Desktop** — the owner-facing local workspace.
- **GLAFIRA Server** — the network administration workspace for a separately deployed Server profile.

Both modes live in one Tauri application and share one window, one frontend and the same Core architecture. The system-tray menu switches the active mode; it does not start a second application.

## Current implementation boundary

This milestone implements the Tauri 2 shell, React UI, Russian-first navigation, mode switching from both the UI and system tray, and explicit unavailable states.

It does **not** yet implement:
- local Python Core sidecar supervision;
- remote Server discovery, TLS transport, authentication or owner sessions;
- server configuration, health checks, logs, service controls or task administration;
- chat, model inference, agent execution, pairing, synchronization or updater.

No network request or credential prompt is made in Server mode yet. The interface must not display a healthy connection without a verified backend response.

## Requirements

- Node.js 22.12 or newer.
- Rust 1.90 or newer and the Windows MSVC build toolchain.
- WebView2 Runtime on the target Windows installation.

The supported Windows 10 build matrix is not established by this scaffold. Do not treat a successful frontend build as Windows installer compatibility evidence.

## Development

From this directory:

~~~powershell
npm install
npm run typecheck
npm test
npm run tauri dev
~~~

Production Windows bundles:

~~~powershell
npm install
npm run tauri build
~~~

Direct dependencies are pinned to exact versions in package.json. A generated npm lockfile is not yet included; lockfile generation and hash-verified dependency workflow are required before release qualification.

## Direct dependency review

| Package | Pinned version | License | Purpose |
|---|---:|---|---|
| @tauri-apps/api | 2.13.0 | Apache-2.0 OR MIT | Tauri frontend API |
| @tauri-apps/cli | 2.13.0 | Apache-2.0 OR MIT | Desktop build CLI |
| tauri (crate) | 2.13.0 | Apache-2.0 OR MIT | Native desktop host and tray |
| tauri-build (crate) | 2.8.0 | Apache-2.0 OR MIT | Native build integration |
| react, react-dom | 19.3.1 | MIT | UI |
| @types/react | 19.3.3 | MIT | React types |
| @types/react-dom | 19.3.0 | MIT | React DOM types |
| @vitejs/plugin-react | 6.3.1 | MIT | Vite React integration |
| typescript | 7.0.2 | Apache-2.0 | Static type checking |
| vite | 8.4.1 | MIT | Frontend build |

Versions were checked against upstream release/package metadata on 2026-12-05. This is a direct-dependency review only; transitive license and vulnerability review remains required before distribution.