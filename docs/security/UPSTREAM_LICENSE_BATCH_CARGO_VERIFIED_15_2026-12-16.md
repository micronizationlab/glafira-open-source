# Version-pinned upstream Cargo license evidence — batch 15

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified crates

### 1. `pkg:cargo/stable_deref_trait@1.2.1`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/stable_deref_trait/1.2.1/source/.cargo_vcs_info.json) identifies source commit `30002b4228f7cdee309217b6bf6eee099dda0b00`.
- Exact source manifest: [Cargo.toml](https://github.com/storyyeller/stable_deref_trait/blob/30002b4228f7cdee309217b6bf6eee099dda0b00/Cargo.toml) and the published package's [Cargo.toml.orig](https://docs.rs/crate/stable_deref_trait/1.2.1/source/Cargo.toml.orig) declare version `1.2.1` and `MIT OR Apache-2.0`.
- Complete license alternatives from the same immutable commit: [LICENSE-MIT](https://github.com/storyyeller/stable_deref_trait/blob/30002b4228f7cdee309217b6bf6eee099dda0b00/LICENSE-MIT) and [LICENSE-APACHE](https://github.com/storyyeller/stable_deref_trait/blob/30002b4228f7cdee309217b6bf6eee099dda0b00/LICENSE-APACHE).
- Archived exact texts:
  - [stable_deref_trait-1.2.1-LICENSE-MIT.txt](../licenses/upstream/stable_deref_trait-1.2.1-LICENSE-MIT.txt)
  - [stable_deref_trait-1.2.1-LICENSE-APACHE-2.0.txt](../licenses/upstream/stable_deref_trait-1.2.1-LICENSE-APACHE-2.0.txt)

### 2. `pkg:cargo/precomputed-hash@0.1.1`

- Published crate source: [docs.rs source tree](https://docs.rs/crate/precomputed-hash/0.1.1/source/) identifies the exact `0.1.1` crate archive.
- Exact package manifest: [Cargo.toml.orig](https://docs.rs/crate/precomputed-hash/0.1.1/source/Cargo.toml.orig) declares `precomputed-hash`, version `0.1.1`, license `MIT`, and repository `https://github.com/emilio/precomputed-hash`.
- The published archive contains [LICENSE](https://docs.rs/crate/precomputed-hash/0.1.1/source/LICENSE); its complete text, including copyright attribution, is archived as [precomputed-hash-0.1.1-LICENSE-MIT.txt](../licenses/upstream/precomputed-hash-0.1.1-LICENSE-MIT.txt).
- No Git VCS metadata was included in this published archive; no upstream commit is claimed.

## Scope boundary

Only these two Cargo evidence rows and their three exact published-source license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
