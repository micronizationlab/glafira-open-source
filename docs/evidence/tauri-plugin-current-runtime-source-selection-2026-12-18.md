# Tauri plugin source selection — current runtime only

**Date:** 2026-12-18  
**Decision:** acquire only three official Rust plugin crates and one declared JavaScript wrapper.

## Production evidence

The current Mother Desktop `Cargo.toml` declares and `main.rs` registers exactly these official plugins:

| Package | Pinned version | Current use |
|---|---:|---|
| `tauri-plugin-updater` | `2.14.1` | Desktop update flow |
| `tauri-plugin-store` | `2.5.1` | Persistent Desktop state |
| `tauri-plugin-window-state` | `2.5.1` | Persist window position, size and maximized state |

The production `package.json` declares only `@tauri-apps/plugin-updater@2.14.1` among official Tauri JavaScript plugin wrappers. The other two plugins are registered through Rust Builder APIs and have no direct JavaScript wrapper declared by the current application.

## Acquisition selection

The isolated source catalog is reduced to the exact direct set above. Cargo and npm resolve and acquire their transitive dependencies from the exact selected package graph. The acquisition workflow does not change production manifests or lockfiles.

The source-cache artifact will contain:
- the three selected Rust plugin source packages and their transitive Cargo source graph;
- the selected updater JavaScript wrapper and its transitive npm source graph;
- generated lockfiles, package inventory and license/provenance evidence.

All requests are routed through the owner-approved HTTPS proxy. Pull requests run tests only; actual source acquisition runs only after a trusted main push or manual dispatch on main.

## Explicitly deferred

The former broad catalogue contained 30 official Rust plugins and 27 JavaScript wrappers. That broad catalogue is superseded as an acquisition input. Plugins not referenced by the current production manifests and Builder are deferred, including biometric, geolocation, NFC, barcode scanner, notifications, filesystem, SQL, Stronghold, shell and other mobile/desktop candidates.

The following are also not selected by this task:
- Tauri community plugins from the 55-entry/49-repository research catalogue;
- Android BLE and USB-serial libraries, which are not current Android dependencies or runtime implementations;
- Windows App SDK and sample repositories;
- plugins or components for GLAFIRA subprojects, RRS, Voice, 042 or 047.

The prior broad source-cache artifact is historical evidence only; this change does not re-download its contents or treat all 30 plugins as selected for integration. The next integration audit starts from the three current direct plugins and may add a new source only when a concrete accepted GLAFIRA function and exact dependency are identified.

## Boundaries

No plugin is added to or removed from the production app. No Builder registration, capability, permission, API, runtime behavior, lockfile or dependency pin is changed. Source presence is not approval to integrate, and license metadata is not legal approval.
