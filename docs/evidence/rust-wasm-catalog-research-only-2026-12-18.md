# Rust/Wasm ecosystem catalogue — research only

**Date:** 2026-12-18  
**Disposition:** no acquisition from the broad seven-repository catalogue.

The current broad inventory lists:
- Wasmtime — one selected version is acquired separately through the immutable portfolio source allowlist;
- wasm-tools and wit-bindgen — tooling candidates, not separately selected archives;
- Extism — alternative plugin framework, not selected;
- Wasmer — alternative runtime, not selected;
- wasmCloud — broader distributed Wasm platform, not selected;
- Tokio — already appears as a transitive crate in the selected Tauri/Cargo dependency graph; no separate Git repository snapshot is required.

The broad catalogue is now explicitly marked `acquisition_authorized: false` and `selection_status: research_only`. Its workflow runs parser and safety tests only on pull requests. It has no post-merge trigger, main-push/manual acquisition, proxy secret, acquisition job or artifact publication.

The sole selected Wasmtime archive is `bytecodealliance/wasmtime@v51.0.1`, pinned to an immutable commit in `experiments/portfolio-source-catalog/acquisition-selection.json`. That single source is acquired through the separate four-repository allowlist and must be verified from its resulting inventory artifact.

No production Rust/Wasm host, plugin runtime, dependency, lockfile, capability or permission is changed. Extism, Wasmer, wasmCloud, wasm-tools and wit-bindgen remain candidates for later comparative analysis only.
