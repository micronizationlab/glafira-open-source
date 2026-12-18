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

## Initial inventory license distribution (unreviewed)

The historical run acquired all 7 candidates with no download failures. GitHub SPDX metadata reported 4 Apache-2.0 (wasm-tools, wasmtime, wit-bindgen, wasmCloud), 2 MIT (Tokio, Wasmer) and 1 BSD-3-Clause (Extism). All seven had at least one license file path in the archive inventory. This is not an approval: Wasmtime, wasm-tools and wit-bindgen contain LLVM-exception license files and the large repositories include nested crates with their own license files; Wasmer also includes nested compiler/runtime components with separate license paths. Exact per-component license and NOTICE review remains required before bundling. The historical source archive artifact is `17178541394`; inventory-only artifact `17178476605` is retained for provenance. Future runs publish inventory only.

## Source integrity, nested licenses and transitive dependency screen (verified 2026-12-18)

Historical source artifact `17178541394` was downloaded and checked: outer ZIP size 53,788,758 bytes; SHA-256 `7a492e6a573dea0f0a8b554aba88ccbd3adcf6857048b8abb034b2bbe926c341` (see inventory for exact per-repository hashes). Outer ZIP CRC passed. All seven embedded TAR/TAR.GZ source archives matched their inventory byte sizes and SHA-256 values and were readable through their complete member tables. The artifact includes both source snapshots and extracted metadata; no code was executed.

The seven root repository licenses are four Apache-2.0, two MIT and one BSD-3-Clause. Nested Cargo manifests were scanned across all extracted source trees:
- 71 package manifests declare `Apache-2.0 WITH LLVM-exception`.
- 11 declare Apache-2.0.
- 10 declare MIT.
- 3 declare `MIT OR Apache-2.0 WITH LLVM-exception`.
- 64 inherit workspace license declarations.
- No GPL, AGPL, MPL, SSPL or source-available license expression was found in the scanned Cargo package manifests.
- Wasm-tools and Wasmtime source trees contain the explicit LLVM-exception license text; preserve it alongside Apache-2.0 and MIT notices. Root SPDX metadata alone is not sufficient.

Transitive lockfile coverage:
- 22 Cargo.lock files across the seven repositories.
- 3,622 locked package instances, 2,087 unique name/version pairs, with 570 name/version pairs shared across more than one lockfile.
- 366 manifest/build metadata files were scanned. wasmCloud alone contains 18 Cargo.lock files and 1,750 locked package instances because its repository includes many independent templates, test fixtures and runtime workspaces.

Component roles and non-duplication:
- Wasmtime: candidate execution runtime for a future isolated Wasm plugin host.
- wasm-tools and wit-bindgen: build-time validation and WIT binding generation, not runtime engines.
- Tokio: asynchronous runtime; already common in the Tauri Rust dependency graph and should not be added as a second runtime layer without need.
- Wasmer: alternative WebAssembly runtime to Wasmtime; do not install both by default.
- Extism: alternative plugin framework/host ABI; compare against the GLAFIRA permission and identity boundary before adoption.
- wasmCloud: distributed actor/platform stack; its large workspace is not a Stage 1 runtime dependency and remains deferred (no Kubernetes/microservices expansion).

This is a source/dependency/license screen, not runtime integration approval. Any selected runtime must be isolated behind the Owner → Device → Session → Permission → Operation chain, with bounded fuel/memory, no ambient filesystem/network authority, explicit capability grants, audit-before-success and kill/revocation semantics.


## Nested metadata and trusted post-merge acquisition

The acquisition script extracts up to 200 LICENSE/NOTICE files and 400 build/lock manifests/readmes per repository (individual metadata file limit 1 MiB; archive scan limit 10,000 members and 256 MiB uncompressed). Root and first-level manifests are prioritized before deep vendored notices. The inventory records candidate counts and explicit license/manifest/overall truncation flags. The workflow publishes inventory plus a metadata-only bundle; full source archives remain ephemeral pending exact license/NOTICE and redistribution review.

PR events run local regression tests only. A merged same-repository PR targeting main triggers the acquisition job via `pull_request_target: closed`; the job explicitly checks out `refs/heads/main`, requires `merged == true`, `base.ref == main` and same-repository head, and never checks out or executes PR-head code with the approved proxy secret.
