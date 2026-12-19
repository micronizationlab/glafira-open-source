# Current official Tauri v2 plugin source catalog

This isolated catalog contains **only official Tauri plugin packages already used by the current GLAFIRA Mother Desktop runtime**. It is not an application package and does not add dependencies to production manifests.

## Exact direct selections

| Package | Version | Current production evidence |
|---|---:|---|
| `tauri-plugin-updater` | `2.14.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; JS wrapper declared in `apps/mother-desktop/package.json` |
| `tauri-plugin-store` | `2.5.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-window-state` | `2.5.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-notification` | `2.8.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no WebView capability granted |
| `tauri-plugin-dialog` | `2.9.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-opener` | `2.7.3` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-single-instance` | `2.5.5` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; callback intentionally ignores argv/cwd; no WebView capability granted |
| `tauri-plugin-os` | `2.4.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no WebView OS-information capability granted |
| `tauri-plugin-positioner` | `2.4.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-global-shortcut` | `2.4.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no hotkeys registered |
| `tauri-plugin-clipboard-manager` | `2.5.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no additional WebView capability granted |
| `tauri-plugin-autostart` | `2.7.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; autostart remains disabled |

The Cargo catalog resolves each selected Rust crate's exact transitive dependency graph. The npm catalog resolves the updater JavaScript wrapper's exact transitive package graph. Source archives are audit evidence only; they are not installed into the production application by this workflow.

## Acquisition

The trusted-main workflow:
1. checks out `refs/heads/main`;
2. generates a Cargo lockfile and vendors the selected Rust plugin dependency graph;
3. generates an npm lockfile and installs only the selected wrapper graph with lifecycle scripts disabled;
4. audits exact package versions and license/provenance metadata;
5. publishes the selected source cache and inventory as a bounded-retention artifact.

Pull requests run local selection tests only and never receive the approved proxy secret. Actual acquisition runs only on a main push or manual dispatch on main through `GLAFIRA_APPROVED_HTTPS_PROXY`.

## Explicit exclusions

The previous 30-plugin catalogue is superseded as an acquisition input. Unused official plugins—including biometric, geolocation, NFC, barcode scanner, SQL, Stronghold, shell, filesystem and other packages—remain research-only. Community Tauri plugins, BLE/USB serial integrations, Windows App SDK and mobile-only plugins are not acquired by this task.

No production manifest, lockfile, Builder registration, capability, permission, application code or runtime dependency is changed. The inventory is evidence, not license approval or authorization to integrate further plugins.

## Production integration

The source catalog mirrors the exact official plugins selected by the production Mother Desktop manifest. The evidence artifact is not a build input; production builds resolve the committed exact-version dependencies.
