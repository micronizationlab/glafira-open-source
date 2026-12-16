# Ten version-pinned Cargo license records

Date: 2026-12-16
Register: `docs/dependencies/sbom-notice-evidence.csv`

This PR covers ten version-pinned Cargo PURLs. Three rows are newly verified here (`json-patch`, `jsonptr`, and `redox_users`); two (`ident_case` and `redox_syscall`) were already verified in the register and are included as evidence cross-checks. Three additional rows (`libappindicator`, `libappindicator-sys`, and `sync_wrapper`) are verified from exact release commits. The `selectors@0.41.0` row is verified against the exact published 0.41.0 manifest, which declares MPL-2.0; the canonical MPL-2.0 text is archived. The `osakit@0.3.1` published README declares Apache-2.0 OR MIT, and both canonical texts are archived.

| PURL | Published license evidence | Archived license text |
|---|---|---|
| `pkg:cargo/ident_case@1.0.1` | Exact published `Cargo.toml.orig` declares MIT OR Apache-2.0; versioned crate LICENSE captured. | `ident_case-1.0.1-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/json-patch@5.0.0` | Exact published `Cargo.toml` and both versioned LICENSE files. | `json-patch-5.0.0-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/jsonptr@0.8.2` | Exact-version crate documentation states Apache-2.0 OR MIT and links both texts. | Canonical Apache-2.0 and MIT texts. |
| `pkg:cargo/redox_syscall@0.5.18` | Exact published `Cargo.toml.orig` and LICENSE. | `redox_syscall-0.5.18-LICENSE-MIT.txt`. |
| `pkg:cargo/redox_users@0.5.3` | Exact published 0.5.3 `Cargo.toml` and LICENSE. | `redox_users-0.5.3-LICENSE-MIT.txt`. |
| `pkg:cargo/selectors@0.41.0` | Exact published 0.41.0 manifest declares MPL-2.0. | `MPL-2.0-LICENSE.txt`. |
| `pkg:cargo/osakit@0.3.1` | Exact published 0.3.1 crate README declares Apache-2.0 OR MIT. | Canonical Apache-2.0 and MIT texts. |

No dependency, source code, lockfile, or SPDX expression is changed. The previous standalone draft PRs #849 and #850 are superseded by this consolidated update; no records are counted twice.

## Additional records added to this branch

| PURL | Release-pinned source evidence | Archived license texts |
|---|---|---|
| `pkg:cargo/libappindicator@0.10.0` | Exact release commit `d9cfa26a20f9f1f91869d0253acd7d5adeda9999`; Cargo.toml declares Apache-2.0 OR MIT. | Both upstream Apache-2.0 and MIT texts. |
| `pkg:cargo/libappindicator-sys@0.10.0` | Same release commit; `sys/Cargo.toml` declares Apache-2.0 OR MIT. | Same package release license texts. |
| `pkg:cargo/sync_wrapper@1.0.3` | Exact release commit `e6c43736820be4432ffcb54567cbfede44952245`; Cargo.toml declares Apache-2.0. | Versioned upstream LICENSE. |
