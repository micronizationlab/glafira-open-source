# Rust/Wasm plugin ecosystem source acquisition

**Date:** 2026-12-17
**Issue:** #1092
**Candidate count:** 7 repositories

## Candidate scope

- Wasmtime — current runtime used by the isolated Rust host.
- wasm-tools — parser, validator and component tooling.
- wit-bindgen — component-model interface bindings.
- Extism — alternative WebAssembly plugin framework.
- Wasmer — alternative runtime and component tooling.
- wasmCloud — broader distributed Wasm platform candidate.
- Tokio — Rust async runtime comparison.

## Acquisition evidence

The manual acquisition workflow resolves each repository's current default branch to an exact commit SHA through the owner-approved HTTPS proxy, downloads and validates the codeload archive, computes SHA-256 and size, records GitHub SPDX metadata, and extracts bounded license/notice/build metadata. Pull-request CI runs local tests only. Only the inventory JSON is published; source archives remain ephemeral pending exact license and redistribution review.

## Audit boundary

This task does not build, execute, install or link any candidate. It does not select a runtime, component model, host ABI, capability scheme or production sandbox. It does not connect to Mother Core, Core Lite, Bridge, identity, sessions, permissions or user data.

The later audit must compare sandbox maturity, component-model support, capability isolation, host-call surface, maintenance/security history, Windows/Linux/Android support, memory/CPU costs, license compatibility and migration/exit path.

## Security and provenance corrections

- GitHub API and codeload URLs are restricted to their exact HTTPS origins; bearer credentials are attached only to api.github.com and cross-origin redirects are rejected.
- Manual acquisition requires the GLAFIRA_APPROVED_HTTPS_PROXY secret and fails closed without it.
- Canonical repository identities are case-normalized and duplicates are rejected before concurrent downloads.
- GitHub NOASSERTION and a mere license/NOTICE file path are not treated as license approval; inventory statuses remain explicitly unreviewed.
- Archive inspection has compressed-size, scanned-member, decompressed-byte and metadata-file bounds, and validates gzip integrity through EOF.
- Source archive bytes are not redistributed until the exact license and intended distribution review is recorded.

- Proxy transport is explicit: urllib accepts only an owner-approved http:// CONNECT proxy endpoint without embedded credentials. It rejects https:// proxy URLs because this standard-library transport does not provide TLS-to-proxy; NO_PROXY/no_proxy bypasses are cleared.
