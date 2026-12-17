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

The CI workflow resolves each repository's current default branch to an exact commit SHA, downloads the codeload archive, computes SHA-256 and size, records GitHub SPDX metadata, and extracts license/notice/build manifests. The complete source cache and the small inventory JSON are published as separate 90-day artifacts.

## Audit boundary

This task does not build, execute, install or link any candidate. It does not select a runtime, component model, host ABI, capability scheme or production sandbox. It does not connect to Mother Core, Core Lite, Bridge, identity, sessions, permissions or user data.

The later audit must compare sandbox maturity, component-model support, capability isolation, host-call surface, maintenance/security history, Windows/Linux/Android support, memory/CPU costs, license compatibility and migration/exit path.
