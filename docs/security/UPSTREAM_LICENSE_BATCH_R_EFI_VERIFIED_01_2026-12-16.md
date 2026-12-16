# Version-pinned upstream Cargo license evidence — r-efi batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

For each version, the published crate's `.cargo_vcs_info.json` on docs.rs was inspected to recover the exact source commit. The `Cargo.toml` at that immutable commit confirms package name, version and license expression. The upstream repository has no separate LICENSE files at those commits; its `AUTHORS` file explicitly records the triple-license notice and attribution. Therefore the exact upstream AUTHORS file is archived per version, and the complete standardized legal texts are linked to the already archived SPDX canonical texts. This distinction is explicit; no project-specific LICENSE file is fabricated.

## Verified crate versions

### 1. `pkg:cargo/r-efi@5.3.0`

- Exact published-crate VCS source: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/r-efi/5.3.0/source/.cargo_vcs_info.json) identifies commit `97b55bed1c2c91dcbf787674849f05337ff80b33`.
- Exact source manifest: [Cargo.toml](https://github.com/r-efi/r-efi/blob/97b55bed1c2c91dcbf787674849f05337ff80b33/Cargo.toml) declares version `5.3.0` and `MIT OR Apache-2.0 OR LGPL-2.1-or-later`.
- Upstream attribution/license notice: [AUTHORS](https://github.com/r-efi/r-efi/blob/97b55bed1c2c91dcbf787674849f05337ff80b33/AUTHORS), archived as [r-efi-5.3.0-AUTHORS.txt](../licenses/upstream/r-efi-5.3.0-AUTHORS.txt).
- Complete standardized texts: [MIT](../licenses/upstream/MIT-LICENSE-SPDX.txt), [Apache-2.0](../licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt), [LGPL-2.1-or-later](../licenses/upstream/LGPL-2.1-or-later-LICENSE-SPDX-3.29.0.txt).

### 2. `pkg:cargo/r-efi@7.2.0`

- Exact published-crate VCS source: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/r-efi/7.2.0/source/.cargo_vcs_info.json) identifies commit `c0371abfefa6e779867c378f62f750747e320ca9`.
- Exact source manifest: [Cargo.toml](https://github.com/r-efi/r-efi/blob/c0371abfefa6e779867c378f62f750747e320ca9/Cargo.toml) declares version `7.2.0` and `MIT OR Apache-2.0 OR LGPL-2.1-or-later`.
- Upstream attribution/license notice: [AUTHORS](https://github.com/r-efi/r-efi/blob/c0371abfefa6e779867c378f62f750747e320ca9/AUTHORS), archived as [r-efi-7.2.0-AUTHORS.txt](../licenses/upstream/r-efi-7.2.0-AUTHORS.txt).
- Complete standardized texts: [MIT](../licenses/upstream/MIT-LICENSE-SPDX.txt), [Apache-2.0](../licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt), [LGPL-2.1-or-later](../licenses/upstream/LGPL-2.1-or-later-LICENSE-SPDX-3.29.0.txt).

## Scope boundary

Only the two `r-efi` evidence rows and their exact versioned upstream AUTHORS notices are added. Existing SPDX license expressions remain unchanged. No dependency, lockfile, SBOM input, application code, workflow or CI policy changes are made.
