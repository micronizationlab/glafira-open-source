# GLF-BLK-079 — Isolated Rust/Wasm plugin host (candidate)

**Status:** Draft candidate, PR #1059. The filename is a task-local historical path; the block identifier is GLF-BLK-079. GLF-BLK-045 remains the separate observability block. This is not a production Desktop integration approval.

## Decision

Use Wasmtime 51.0.1 in a separately deployable Rust crate at `apps/plugin-host-rs` for runtime-loadable Rust-compiled WebAssembly extensions. Tauri native plugins remain compile-time linked Cargo crates and are used for trusted built-in Desktop capabilities only.

## Boundary

- No Mother Core, identity, session, permission, database, Bridge or server-authority connection.
- No native DLL/shared-library loading.
- No WASI imports in ABI v1; module imports are rejected.
- Ed25519 publisher signatures, SHA-256 module integrity, explicit per-plugin grant checks.
- Wasmtime fuel and linear-memory limits.
- ABI v1 is JSON over exported guest memory/functions; no host capability functions are exposed in v1.

## Rationale

Tauri's official plugin mechanism composes Rust crates with optional frontend APIs and command permission files; it is not a runtime binary package loader. Wasmtime provides a maintained WebAssembly embedding API and allows the host to control which imports exist. This is a narrower boundary than loading native Rust libraries into the Desktop process.

## Deferred

Desktop catalog/installation UI is tracked by #1061. Host OS deployment hardening and adversarial sandbox validation are separate work. Do not admit unknown publishers or connect the runtime to sensitive data until these controls are complete.
