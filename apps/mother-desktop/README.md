# GLAFIRA Server Desktop

The Stage 1 Windows desktop application is **GLAFIRA Server Desktop**: one complete desktop client with all common GLAFIRA user-facing functions plus additional server-administration modules.

It is not a pair of Desktop/Server modes and does not launch a second application. The server is a separate execution environment hosting GLAFIRA Mother, its selected language models, persistent storage, bot containers and isolated workspaces. Server Desktop is the user and administration interface for that infrastructure.

## Shared product architecture

The typed product registry in `src/product.ts` separates modules into:

- **Common modules:** overview, dialogue, projects, memory, tasks, agents, AI models, devices and settings.
- **Server modules:** GLAFIRA Mother runtime, server models, bot containers, workspaces, storage/backup, monitoring/logs and security.

The current Stage 1 build defaults to the Server Desktop profile. A later ordinary GLAFIRA Desktop build can select the `desktop` profile, retaining every common module while excluding server-only administration modules. This avoids maintaining two copies of the desktop client.

## Current implementation boundary

This milestone implements the Tauri 2 shell, Russian-first navigation, the shared/server module registry, the Server Desktop product identity, the simplified tray menu and explicit unavailable states.

It does **not** yet implement:
- server discovery, TLS transport, authentication or owner sessions;
- live Mother health, model status, container/workspace status or storage metrics;
- chat, project/memory persistence, task execution or agent orchestration;
- model management, container lifecycle, backup/restore or server security operations;
- Android pairing, synchronization or updater.

No server request or credential prompt is made in this milestone. The UI must not display a healthy connection or operational state without a verified backend response.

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

The future ordinary Desktop profile is selected at build time with `VITE_GLAFIRA_PRODUCT_VARIANT=desktop`; omit it (or use `server`) for the Stage 1 Server Desktop. No runtime UI toggle is provided.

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
