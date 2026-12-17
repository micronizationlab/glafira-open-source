# Official Tauri v2 plugin source catalog

This directory downloads upstream source packages for later audit. It is **not** a GLAFIRA application or runtime package.

- Upstream workspace: https://github.com/tauri-apps/plugins-workspace/tree/v2
- Pinned upstream workspace commit: `2f35a31883636d4522bb2e2f26d3389dd5cf0be4`
- Official release index: https://v2.tauri.app/release/
- Official plugin/platform index: https://v2.tauri.app/plugin/

## Acquisition

The PR workflow resolves exact Cargo and NPM versions, downloads the complete Cargo source graph into `vendor/cargo`, installs the complete NPM package graph with lifecycle scripts disabled, and publishes a source-cache artifact. Generated Cargo.lock, package-lock.json, the machine-readable license/provenance report and the source cache are retained together in that artifact.

Run from this directory:

```sh
cargo generate-lockfile
cargo fetch --locked
cargo vendor --locked vendor/cargo
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci --ignore-scripts --no-audit --no-fund
```

## Scope

All 30 official plugin crates are included. NPM wrappers are included wherever the official release catalog publishes them. Mobile-only plugins are acquired as source packages even though this Windows Desktop catalog does not compile them.

No package is added to `apps/mother-desktop`, `apps/mother-core`, `apps/android` or either plugin host. No Tauri Builder registration, capability grant, IPC exposure or runtime connection is made here. The later integration audit must compare API coverage, platform support, permissions, licenses, maintenance, security advisories, resource costs and replacement paths before selecting any package.

Existing overlap notes: Windows `rfd` already covers the current native file-dialog use, updater is already present, and Store and Window State are in the separate Desktop integration candidate PR #1072.
