# Rust/Wasm plugin ecosystem source catalog

This is a source-only acquisition set for the isolated Rust/Wasm plugin host audit.

Candidates: Wasmtime, wasm-tools, wit-bindgen, Extism, Wasmer, wasmCloud and Tokio.

Manual acquisition records the exact default-branch commit SHA, source archive SHA-256/size, GitHub SPDX metadata, extracted license/notice files and build manifests. It requires the owner-approved GLAFIRA_APPROVED_HTTPS_PROXY secret and fails closed without it. Pull-request CI runs local tests only; only the small inventory artifact is published, while source archive bytes remain ephemeral pending license review.

No source is compiled, installed, executed or added to a GLAFIRA runtime. This does not connect plugins to Mother Core, Core Lite, Bridge, identity, sessions, permissions or user data. It does not approve a sandbox model or production plugin trust policy.

NOASSERTION and a present license file are unreviewed evidence, not license approval. Unknown, non-standard, GPL/AGPL and other restricted licenses require manual review. A source snapshot is not a dependency selection.


Acquisition is self-contained in `scripts/fetch_rust_wasm_source_catalog.py`; it does not depend on another unmerged PR.

Archive scanning enforces member-count, decompressed-byte and metadata-file limits, validates gzip integrity through EOF, and rejects duplicate canonical repositories. Authenticated API requests reject cross-origin redirects.
