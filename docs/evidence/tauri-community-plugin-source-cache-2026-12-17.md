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
