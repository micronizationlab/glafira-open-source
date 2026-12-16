# Twenty-six core SBOM license evidence records

Date: 2026-12-16
Register: `docs/dependencies/sbom-notice-evidence.csv`

This evidence note covers 26 core PURLs across Cargo, npm, and AndroidX. The complete 50-record batch is summarized in `license-batch-50-2026-12-16.md`. Fifteen have positive release-level license evidence; `brotli-decompressor@6.4.2` remains explicitly unverified because its manifest's legacy `BSD-3-Clause/MIT` expression conflicts with the single BSD-3-Clause license file present in the pinned release tree. Three rows are newly verified here (`json-patch`, `jsonptr`, and `redox_users`); two (`ident_case` and `redox_syscall`) were already verified in the register and are included as evidence cross-checks. Three additional rows (`libappindicator`, `libappindicator-sys`, and `sync_wrapper`) are verified from exact release commits. The `selectors@0.41.0` row is verified against the exact published 0.41.0 manifest, which declares MPL-2.0; the canonical MPL-2.0 text is archived. The `osakit@0.3.1` exact manifest at pinned upstream commit `9f1dcf7d2a29524410da519adbb97513b713ab74` declares MIT OR Apache-2.0; both license files are archived. The `ico@0.6.0` exact manifest at pinned upstream commit `436291282e1a23954b69fcfe65d87c39928e76fa` declares MIT; its upstream LICENSE is archived. `ipnet@2.12.3` and `system-deps@9.0.1` are verified against exact versioned manifests at pinned upstream commits, with both MIT and Apache-2.0 texts archived for each. `minisign-verify@0.3.2` is recorded as `MIT AND ISC`: its exact manifest declares MIT, while its version-pinned LICENSE explicitly applies ISC terms to rust-crypto-derived source files. `cesu8@1.1.0` is normalized to `Apache-2.0 OR MIT`; its exact README and Rust-derived code notice confirm the same dual-license terms. The first-party `glafira-mother-desktop@0.1.0` package has no manifest license field; the pinned repository-level Apache-2.0 LICENSE is archived and explicitly bound to the package.

| PURL | Published license evidence | Archived license text |
|---|---|---|
| `pkg:cargo/ident_case@1.0.1` | Exact published `Cargo.toml.orig` declares MIT OR Apache-2.0; versioned crate LICENSE captured. | `ident_case-1.0.1-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/json-patch@5.0.0` | Exact published `Cargo.toml` and both versioned LICENSE files. | `json-patch-5.0.0-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/jsonptr@0.8.2` | Exact-version crate documentation states Apache-2.0 OR MIT and links both texts. | Canonical Apache-2.0 and MIT texts. |
| `pkg:cargo/redox_syscall@0.5.18` | Exact published `Cargo.toml.orig` and LICENSE. | `redox_syscall-0.5.18-LICENSE-MIT.txt`. |
| `pkg:cargo/redox_users@0.5.3` | Exact published 0.5.3 `Cargo.toml` and LICENSE. | `redox_users-0.5.3-LICENSE-MIT.txt`. |
| `pkg:cargo/selectors@0.41.0` | Exact published 0.41.0 manifest declares MPL-2.0. | `MPL-2.0-LICENSE.txt`. |
| `pkg:cargo/osakit@0.3.1` | Exact 0.3.1 manifest at pinned upstream commit declares MIT OR Apache-2.0. | `osakit-0.3.1-LICENSE-APACHE.txt` and `osakit-0.3.1-LICENSE-MIT.txt`. |
| `pkg:cargo/ico@0.6.0` | Exact 0.6.0 manifest at pinned upstream commit declares MIT. | `ico-0.6.0-LICENSE-MIT.txt`. |
| `pkg:cargo/ipnet@2.12.3` | Exact 2.12.3 manifest at pinned upstream commit declares MIT OR Apache-2.0. | `ipnet-2.12.3-LICENSE-APACHE.txt` and `ipnet-2.12.3-LICENSE-MIT.txt`. |
| `pkg:cargo/system-deps@9.0.1` | Exact 9.0.1 workspace manifest at pinned upstream release commit declares MIT OR Apache-2.0. | `system-deps-9.0.1-LICENSE-APACHE.txt` and `system-deps-9.0.1-LICENSE-MIT.txt`. |
| `pkg:cargo/minisign-verify@0.3.2` | Exact 0.3.2 manifest declares MIT; exact LICENSE also includes ISC terms for derived crypto source. | `minisign-verify-0.3.2-LICENSE-MIT-AND-ISC.txt`; SPDX expression corrected to `MIT AND ISC`. |
| `pkg:cargo/cesu8@1.1.0` | Exact 1.1.0 manifest, README, and Rust-derived code notice confirm Apache-2.0 OR MIT. | `cesu8-1.1.0-COPYRIGHT-RUST.txt` plus canonical Apache-2.0 and MIT texts. |
| `pkg:cargo/brotli-decompressor@6.4.2` | Exact manifest declares legacy `BSD-3-Clause/MIT`; pinned release contains only a BSD-3-Clause LICENSE. | `brotli-decompressor-6.4.2-LICENSE.txt`; unresolved, not promoted to verified. |
| `pkg:cargo/glafira-mother-desktop@0.1.0` | Pinned package manifest has no license field; pinned repository root LICENSE is Apache-2.0. | `glafira-mother-desktop-0.1.0-REPOSITORY-LICENSE-APACHE.txt`. |
| `pkg:npm/%40types/react@19.3.3` | Exact published npm package metadata declares MIT; DefinitelyTyped root license is archived. | `DefinitelyTyped-LICENSE-MIT.txt`. |
| `pkg:npm/%40types/react-dom@19.3.0` | Exact published npm package metadata declares MIT; DefinitelyTyped root license is archived. | `DefinitelyTyped-LICENSE-MIT.txt`. |
| `pkg:npm/napi-windows-process-start-time@0.1.0` | Exact 0.1.0 package manifest at pinned upstream commit declares MIT. | `napi-windows-process-start-time-0.1.0-LICENSE-MIT.txt`. |

No dependency, source code, lockfile, or SPDX expression is changed. The previous standalone draft PRs #849 and #850 are superseded by this consolidated update; no records are counted twice.

## Additional records added to this branch

| PURL | Release-pinned source evidence | Archived license texts |
|---|---|---|
| `pkg:cargo/libappindicator@0.10.0` | Exact release commit `d9cfa26a20f9f1f91869d0253acd7d5adeda9999`; Cargo.toml declares Apache-2.0 OR MIT. | Both upstream Apache-2.0 and MIT texts. |
| `pkg:cargo/libappindicator-sys@0.10.0` | Same release commit; `sys/Cargo.toml` declares Apache-2.0 OR MIT. | Same package release license texts. |
| `pkg:cargo/sync_wrapper@1.0.3` | Exact release commit `e6c43736820be4432ffcb54567cbfede44952245`; Cargo.toml declares Apache-2.0. | Versioned upstream LICENSE. |
