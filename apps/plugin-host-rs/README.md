# GLAFIRA Rust/Wasm plugin host v1

**Status:** isolated runtime candidate. It is not linked into Mother Core or the Tauri Desktop application.

This host loads Rust-compiled WebAssembly packages. It does not load DLLs, shared libraries or arbitrary native executables.

## Package format

Each package directory contains `manifest.json` and `plugin.wasm`. The manifest uses version 1 and contains a plugin ID, publisher ID, version, SHA-256 digest, requested capabilities and an Ed25519 signature encoded as lowercase hex. The signature covers the version-1 canonical payload emitted by `canonical_manifest_payload`: a fixed-order JSON object containing the manifest version, plugin ID, publisher ID, package version, Wasm SHA-256 and requested capabilities (the signature itself is excluded). The helper is exported for publisher tooling. The trust store maps publisher IDs to 32-byte Ed25519 public keys (lowercase hex); the grants file maps plugin IDs to explicitly granted capability names.

## Runtime ABI v1

The guest exports:
- `memory`
- `alloc(i32) -> i32`
- `plugin_run(i32, i32) -> i64`

The host writes a JSON request into guest memory. The returned i64 packs output pointer in the high 32 bits and output length in the low 32 bits. The guest returns JSON. The host validates the output and bounds input/output, fuel and linear memory.

**No imports are allowed in v1.** There is no WASI, filesystem, network, process, clock or Mother Core API. Capability names are included as declared metadata in the request, but do not grant OS access or hidden host functions. Adding a capability-backed host function requires a separate versioned API and review.

## Commands

`plugin-host list <root>`
`plugin-host enable|disable <root> <plugin-id>`
`plugin-host install <source-package> <root> <trust.json> <grants.json>`
`plugin-host inspect|run <package> <trust.json> <grants.json>`

The installer validates the signed source, compiles and instantiates the Wasm module under the configured fuel/memory limits, checks the required ABI exports, copies into a staging directory, and validates the staged copy before promotion. Publisher-supplied `.enabled` files are discarded; enablement is operator-controlled and preserved across package updates. A cross-process registry lock serializes install, enable/disable, list and run operations; a crash leaves a stale lock and fails closed for operator recovery. Replacements retain a rollback directory until promotion succeeds. The v1 runtime is a separate process and is not yet wired to the Desktop UI; issue #1061 tracks that UI integration.

## Security boundary

Wasmtime executes WebAssembly, not native Rust machine code. The runtime denies all module imports and does not enable WASI. Fuel and memory limits are finite. This is a narrow first-stage runtime, not an assertion that arbitrary plugins have access to GLAFIRA services. The host process itself still needs OS-level deployment hardening, package directory ACLs and signed distribution. The registry lock is a fail-closed single-host serialization guard, not a distributed lock or multi-instance guarantee.
