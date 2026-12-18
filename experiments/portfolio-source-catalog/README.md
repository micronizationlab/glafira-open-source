# Portfolio reusable-block source catalog

This file is a **research inventory**, not an acquisition queue or an approved dependency list. The broad `catalog.json` is retained for traceability only. The only source-acquisition input is `acquisition-selection.json`, which currently pins exactly four source archives that correspond to dependencies already present in GLAFIRA manifests:

- `tauri-apps/tauri` — tag `tauri-v2.13.1`, commit `e8a798648533627cda58889c09ec970a47e56dc8` (Desktop Tauri 2.13.1).
- `bytecodealliance/wasmtime` — tag `v51.0.1`, commit `af889753ac9218cb98eb0ed3ffd5e26ee8650c3e` (Rust plugin host 51.0.1).
- `modelcontextprotocol/python-sdk` — tag `v2.3.0`, commit `2118f14f8a19bc158d8a1cf90af58d85d187f849` (MCP Python SDK 2.3.0).
- `journeyapps/zxing-android-embedded` — tag `v4.3.0`, commit `961d6c696eb1f63c5d3e96a93fb9875c266dbb69` (Android QR scanner 4.3.0).

The acquisition script refuses research catalogues and refuses any source without an exact ref and immutable commit SHA. It verifies that the selected tag still resolves to the recorded SHA before downloading.

## Already acquired separately

The official Tauri v2 plugin workspace source cache was already acquired at commit `2f35a31883636d4522bb2e2f26d3389dd5cf0be4` in artifact `17146911666`. It is not downloaded again.

Windows API references are selected separately as exactly `microsoft/windows-rs` and `microsoft/win32metadata` in PR #1217. AndroidX source JARs are selected separately as the 15 exact pinned AndroidX coordinates in PR #1177. These are not duplicated in the four-repository GitHub codeload selection.

## Deferred candidates

All remaining entries in the 54-repository and 111-repository catalogues remain research-only. No broad automatic archive download is permitted. Reopen a candidate only when a concrete current GLAFIRA function or an accepted block identifies an exact missing capability and the selected upstream revision.

## Acquisition boundary

The workflow:
1. Uses only `acquisition-selection.json`.
2. Requires `GLAFIRA_APPROVED_HTTPS_PROXY` for every GitHub API and codeload request and clears `NO_PROXY` bypasses.
3. Downloads each selected immutable source snapshot to the ephemeral runner and validates the complete gzip stream.
4. Extracts bounded LICENSE/NOTICE and dependency manifests for audit.
5. Publishes the four selected immutable source archives together with the inventory and bounded LICENSE/NOTICE/build metadata as one 90-day GitHub Actions artifact. The archive bundle preserves upstream license and notice files; publishing it does not approve runtime integration or replace the per-component license and transitive-dependency review.

Pull requests run local tests only. Acquisition runs on trusted main, manual dispatch or a merged same-repository PR targeting main; PR-head code never receives the proxy secret. No source is built, installed, executed or added to a runtime manifest.
