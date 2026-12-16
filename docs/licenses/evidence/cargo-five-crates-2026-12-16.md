# Five version-pinned Cargo license records

Date: 2026-12-16
Register: `docs/dependencies/sbom-notice-evidence.csv`

This change resolves five existing Cargo SBOM records using version-specific published crate metadata and license evidence.

| PURL | Published license evidence | Archived license text |
|---|---|---|
| `pkg:cargo/ident_case@1.0.1` | Exact published `Cargo.toml.orig` declares MIT OR Apache-2.0; versioned crate LICENSE captured. | `ident_case-1.0.1-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/json-patch@5.0.0` | Exact published `Cargo.toml` and both versioned LICENSE files. | `json-patch-5.0.0-LICENSE-MIT.txt` plus canonical Apache-2.0 text. |
| `pkg:cargo/jsonptr@0.8.2` | Exact-version crate documentation states Apache-2.0 OR MIT and links both texts. | Canonical Apache-2.0 and MIT texts. |
| `pkg:cargo/redox_syscall@0.5.18` | Exact published `Cargo.toml.orig` and LICENSE. | `redox_syscall-0.5.18-LICENSE-MIT.txt`. |
| `pkg:cargo/redox_users@0.5.3` | Exact published 0.5.3 `Cargo.toml` and LICENSE. | `redox_users-0.5.3-LICENSE-MIT.txt`. |

No dependency, source code, lockfile, or SPDX expression is changed. The previous standalone draft PRs #849 and #850 are superseded by this consolidated update; no records are counted twice.
