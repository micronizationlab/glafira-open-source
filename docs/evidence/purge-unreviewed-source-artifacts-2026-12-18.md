# Purge historical unreviewed source archive artifacts

**Date:** 2026-12-18
**Issue:** #1134
**Status:** owner approval required for the narrowly scoped actions:write workflow.

## Exact targets

The following artifacts contain complete third-party source archives and were created before the source-license publication gate was corrected:

| PR | Artifact ID | Contents |
|---|---:|---|
| #1119 | 17178541394 | Seven Rust/Wasm source archives (53,788,758 bytes) |
| #1120 | 17179105466 | Tauri community plugin source cache (106,782,541 bytes) |
| #1121 | 17176185511 | Earlier 54-repository portfolio source cache (SHA-256 `aa1cc4944446c164d553ae8537413aba01b3194bd30f4f8105b637d9a3c46058`; size not reverified) |
| #1121 | 17177963184 | Later 54-repository portfolio source cache (1,794,523,510 bytes; run `50187547824`) |
| #1131 | 17178148077 | Earlier Android BLE and USB serial source archives (2,207,005 bytes; SHA-256 `94c5722e6bac6562f30ef1eb1b3b75163c14d56ada90bb024e7b5877bcb99343`) |
| #1131 | 17179206025 | Later Android BLE and USB serial source archives (2,207,005 bytes; SHA-256 `090608af480867b39705e26a697155cc521f52b6e4b55966c4dd8463f811aafa`) |

## Cleanup behavior

- The workflow deletes only the six hard-coded artifact IDs above.
- It preserves the corresponding inventory-only artifacts and all other workflow artifacts.
- It uses the repository-scoped GITHUB_TOKEN with actions:write only for the cleanup job.
- A 404 is treated as already absent; any other API error fails the job.
- The automatic trigger runs only on the push to main that introduces this workflow; workflow_dispatch is available for a controlled retry.

## Why this is required

The historical source artifacts were uploaded before exact license/NOTICE review. They include candidates with UNKNOWN/NOASSERTION, AGPL, GPL, MPL, CC-BY and custom source-available terms. The source workflows have since been changed to publish inventory metadata only. The old archive artifacts should not remain in Actions retention.

No inventory-only artifact is deleted. No source code, application runtime, dependency manifest, permission, capability, Mother Core authority or user data is modified.
