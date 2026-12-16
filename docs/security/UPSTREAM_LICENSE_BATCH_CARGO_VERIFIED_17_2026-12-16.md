# Version-pinned upstream Cargo license evidence — batch 17

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified crates

### 1. `pkg:cargo/parking@2.2.1`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/parking/2.2.1/source/.cargo_vcs_info.json) identifies source commit `0ece32dbfd6cd1bc1510ede6ed56acb772edf83f`.
- Exact source manifest: [Cargo.toml](https://github.com/smol-rs/parking/blob/0ece32dbfd6cd1bc1510ede6ed56acb772edf83f/Cargo.toml) declares version `2.2.1` and `Apache-2.0 OR MIT`.
- Complete license alternatives from the same commit: [LICENSE-APACHE](https://github.com/smol-rs/parking/blob/0ece32dbfd6cd1bc1510ede6ed56acb772edf83f/LICENSE-APACHE) and [LICENSE-MIT](https://github.com/smol-rs/parking/blob/0ece32dbfd6cd1bc1510ede6ed56acb772edf83f/LICENSE-MIT).
- Archived exact texts:
  - [parking-2.2.1-LICENSE-APACHE-2.0.txt](../licenses/upstream/parking-2.2.1-LICENSE-APACHE-2.0.txt)
  - [parking-2.2.1-LICENSE-MIT.txt](../licenses/upstream/parking-2.2.1-LICENSE-MIT.txt)

### 2. `pkg:cargo/version-compare@0.2.1`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/version-compare/0.2.1/source/.cargo_vcs_info.json) identifies source commit `0c261ec99783236a5acfc511f62253ba2d3f21b8`.
- Exact package manifest: [Cargo.toml.orig](https://docs.rs/crate/version-compare/0.2.1/source/Cargo.toml.orig) declares version `0.2.1`, repository `gitlab.com/timvisee/version-compare`, and license `MIT`.
- Complete published-crate license: [LICENSE](https://docs.rs/crate/version-compare/0.2.1/source/LICENSE), archived as [version-compare-0.2.1-LICENSE-MIT.txt](../licenses/upstream/version-compare-0.2.1-LICENSE-MIT.txt).

## Scope boundary

Only these two pending Cargo evidence rows and their three exact upstream license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
