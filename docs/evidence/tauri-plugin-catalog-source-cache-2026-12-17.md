# Official Tauri v2 plugin source-cache acquisition

**Date:** 2026-12-17  
**Issue:** #1077  
**Upstream:** https://github.com/tauri-apps/plugins-workspace/tree/v2  
**Pinned upstream revision:** `2f35a31883636d4522bb2e2f26d3389dd5cf0be4`

## Scope

The upstream official catalog contains 30 plugins. The isolated acquisition manifest pins all 30 Rust crates and all published NPM wrappers. This includes mobile-oriented packages (barcode scanner, biometric, geolocation, haptics and NFC) even though the current GLAFIRA Desktop build is Windows-only.

The official Tauri docs describe plugins as Rust crates with optional NPM API packages; plugins can hook into the application lifecycle and expose commands/events. Platform support differs by plugin. The catalog deliberately acquires sources without registering them in a GLAFIRA application.

## Acquisition output

The PR workflow generates:
- Cargo.lock and package-lock.json from exact direct version pins;
- the complete Cargo source graph under `vendor/cargo`;
- the full NPM package tree under `node_modules`, installed with lifecycle scripts disabled;
- `inventory.json` containing direct and transitive versions, source URLs, integrity values and license metadata;
- artifact `GLAFIRA-Tauri-Official-Plugin-Source-Cache` with the source cache and lockfiles.

Missing license metadata is listed as unknown. It is not inferred from repository defaults or a neighboring package.

## Platform and overlap notes

- Windows-only current application target: use platform support matrix before selecting a plugin.
- Mobile-only packages are acquired for Android review; no Kotlin/Android dependency is added.
- Existing native Windows `rfd` dialog use overlaps with Tauri Dialog.
- Tauri Updater already exists in the Desktop manifest.
- Store and Window State are in the separate Desktop candidate PR #1072; source cache includes them too for a full comparison.
- HTTP, Shell, FS, SQL, Stronghold, WebSocket, Localhost and Process have potentially privileged surfaces. Acquisition does not grant any WebView capability or native command.

## Explicit non-claims

- This does not integrate any new plugin into Mother Desktop.
- It does not approve any permission, capability, plugin publisher or runtime authority.
- It does not connect any plugin to Mother Core, Core Lite, Android identity, task execution or user data.
- It is not a claim that all community Tauri plugins have been acquired. This task covers the complete official workspace set; community candidates are a separate portfolio intake stream.


## Verified acquisition artifact

- Artifact: `GLAFIRA-Tauri-Official-Plugin-Source-Cache`
- Artifact ID: `17146911666`
- SHA-256: `sha256:a09b48864f1c3d7044091636e8246b5d404080295e18f1a2ebfc3c3e671b2b61`
- ZIP size: 142,958,508 bytes.
- Downloaded: 30 official Rust plugin crates, 27 published NPM wrappers, 720 transitive Cargo packages and 1 transitive NPM package.
- Direct Cargo plugin license metadata: `Apache-2.0 OR MIT`.
- Direct NPM wrapper license metadata: `MIT OR Apache-2.0`.
- License metadata audit: complete for the downloaded package graph; 0 package entries with missing license metadata.
- The inventory and generated Cargo.lock/package-lock.json are included in the artifact. No catalog package was compiled or added to a GLAFIRA runtime.
