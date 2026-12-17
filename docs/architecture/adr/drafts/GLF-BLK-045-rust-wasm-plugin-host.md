# GLF-BLK-045 — Isolated Rust/WebAssembly plugin host

**Status:** implementation candidate in PR #1059; not a production Desktop integration approval.

## Decision

Use Wasmtime 51.0.1 in a separately deployable Rust crate at `apps/plugin-host-rs` for runtime-loadable Rust-compiled WebAssembly extensions. Tauri native plugins remain compile-time linked Cargo crates for trusted built-in Desktop capabilities; they are not the dynamic package manager.

## Boundary

- No Mother Core, identity, session, permission, database, Bridge or server-authority connection.
- No native DLL/shared-library loading.
- No WASI imports in ABI v1; all module imports are rejected.
- Ed25519 publisher signatures and SHA-256 module integrity.
- Explicit per-plugin capability grant checks; no host capability functions are exposed in v1.
- Wasmtime fuel and linear-memory limits; bounded input and output.
- Install verifies the source and staged copy before atomic promotion, retaining a previous package for rollback.

## Runtime ABI v1

The guest exports `memory`, `alloc(i32) -> i32`, and `plugin_run(i32, i32) -> i64`. The returned i64 packs output pointer in the high 32 bits and output length in the low 32 bits. JSON is used for the request and response.

## Deferred controls

The host is a runtime candidate, not yet safe for arbitrary untrusted publishers or sensitive-data access. OS-level worker isolation, adversarial sandbox tests, reproducible Cargo lockfile, license/SBOM closure and Owner-controlled Desktop catalog remain open (#1060, #1061). Do not connect the host to Mother Core authority.
