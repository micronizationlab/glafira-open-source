# Version-pinned upstream Cargo license evidence — batch 20

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified crates

### 1. `pkg:cargo/siphasher@1.0.5`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/siphasher/1.0.5/source/.cargo_vcs_info.json) identifies source commit `83bbc84706053027065cc464de8fd4e17d20637a`.
- Exact source manifest: [Cargo.toml](https://github.com/jedisct1/rust-siphash/blob/83bbc84706053027065cc464de8fd4e17d20637a/Cargo.toml) declares version `1.0.5` and `MIT OR Apache-2.0`.
- Complete license alternatives from the same commit: [LICENSE-MIT](https://github.com/jedisct1/rust-siphash/blob/83bbc84706053027065cc464de8fd4e17d20637a/LICENSE-MIT) and [LICENSE-APACHE](https://github.com/jedisct1/rust-siphash/blob/83bbc84706053027065cc464de8fd4e17d20637a/LICENSE-APACHE).
- Both exact upstream texts are archived in `docs/licenses/upstream/`.

### 2. `pkg:cargo/dirs@7.0.0`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/dirs/7.0.0/source/.cargo_vcs_info.json) identifies source commit `793c8a97bea55669a806499839abd7b1d844279f`.
- Exact package manifest: [Cargo.toml.orig](https://docs.rs/crate/dirs/7.0.0/source/Cargo.toml.orig) declares version `7.0.0`, `MIT OR Apache-2.0`, and the Codeberg upstream repository.
- Complete published MIT license: [LICENSE-MIT](https://docs.rs/crate/dirs/7.0.0/source/LICENSE-MIT), archived with the original copyright notice as [dirs-7.0.0-LICENSE-MIT.txt](../licenses/upstream/dirs-7.0.0-LICENSE-MIT.txt).
- The published archive also contains [LICENSE-APACHE](https://docs.rs/crate/dirs/7.0.0/source/LICENSE-APACHE). Its complete standardized text is linked to the already archived SPDX canonical Apache-2.0 text at [Apache-2.0-LICENSE-SPDX-3.29.0.txt](../licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); no project-specific Apache notice is invented.

## Scope boundary

Only these two pending Cargo evidence rows and their exact or canonical full license-text references are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
