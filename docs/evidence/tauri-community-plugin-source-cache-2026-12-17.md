# Tauri community plugin source-cache acquisition

**Snapshot:** 2026-12-17
**Issue:** #1093
**Source list:** https://v2.tauri.app/plugin/
**Scope:** 51 Community Plugin entries; 48 unique source repositories after monorepo deduplication.

## Acquisition contract

- Every official-listed Community Plugin entry is represented in the manifest, including multiple packages from the same repository.
- Monorepos are cloned once; declared package subpaths are verified against the fetched commit.
- Each repository archive is generated from the exact fetched Git commit and recorded with commit SHA, source URL, branch, SHA-256, byte size, license/notice file paths and build-manifest paths.
- Git clone and archive operations only. No install scripts, builds, containers, binaries, models or plugin code are executed.
- Missing license files are recorded as UNKNOWN. A README badge, repository topic or neighboring package does not establish a license.
- The cache is for legal, security, compatibility and maturity review only. It does not authorize dependency adoption, Tauri registration, capabilities or runtime permissions.

## Intake flags

- The catalog includes mobile-only and macOS-only projects, and at least one repository explicitly describes a Tauri v1 plugin. Acquisition does not imply Tauri v2 compatibility.
- Python-backend, remote-UI, network-scanning, libSQL/Turso, serial-port, printer, BLE and system-information plugins have sensitive execution, data or device surfaces; keep them untrusted and unregistered.
- The source list includes GitHub and GitLab public Git remotes.

## Result

The workflow uploads GLAFIRA-Tauri-Community-Plugin-Source-Cache with source archives, manifest and inventory. Actual fetched commit SHAs and archive digests are generated at workflow time and are not guessed in this document.


## Verified acquisition result

- GitHub Actions run: 50181720066
- Artifact: GLAFIRA-Tauri-Community-Plugin-Source-Cache (ID 17174344356)
- Artifact SHA-256: sha256:72c0a6af09ac0ec4643e51c61badabc42e2ca7f651e198509b9128cb8285bf14
- Artifact ZIP size: 304,112,409 bytes
- Inventory confirms 51 plugin entries and 48 unique repositories.
- All five declared monorepo package subpaths were verified at their fetched commits.
- 39 repositories contain a license-file candidate; 9 have no license file and remain UNKNOWN: getsentry/sentry-tauri, smokingplaya/tauri-plugin-drpc, HuakunShen/tauri-plugin-js, cristofa/tauri-plugin-keep-screen-on, HuakunShen/tauri-plugin-libsql, kuyoonjo/tauri-plugin-mqtt, kuyoonjo/tauri-plugin-tcp, fltsci/tauri-plugin-tracing and kuyoonjo/tauri-plugin-udp.
- The ferreira-tb/tauri-store repository is archived upstream but remains included because it is still present in the official community list. This is a maintenance warning, not a compatibility or adoption approval.
- Exact per-repository commit SHAs, source archive SHA-256 values, sizes and file inventories are in the artifact's inventory.json.

- PR branch was reconciled with main commit `478d0ba53f244d74d6d900903ee9153277cca560` after the artifact run; manifest and acquisition script are unchanged from run 50181720066.
