# Version-pinned upstream Cargo license evidence — soup3 batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Shared upstream source

Both packages are published from the same immutable GitLab source commit, `43121bc229b241b6338b62d56be1bdd164d60eea`. The docs.rs `.cargo_vcs_info.json` for `soup3` identifies the repository root; the record for `soup3-sys` identifies subdirectory `sys`.

The root published `Cargo.toml.orig` sets workspace package version `0.9.0` and license `MIT`. The `soup3-sys` manifest inherits both values from that workspace. The exact published `LICENSE` file is the same root MIT license for both packages and is archived once.

## Verified crate records

### 1. `pkg:cargo/soup3@0.9.0`

- Exact published source provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/soup3/0.9.0/source/.cargo_vcs_info.json).
- Exact workspace manifest: [Cargo.toml.orig](https://docs.rs/crate/soup3/0.9.0/source/Cargo.toml.orig) declares package version `0.9.0` and `MIT`.
- Complete upstream license: [LICENSE](https://docs.rs/crate/soup3/0.9.0/source/LICENSE).

### 2. `pkg:cargo/soup3-sys@0.9.0`

- Exact published source provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/soup3-sys/0.9.0/source/.cargo_vcs_info.json) identifies the same commit with `path_in_vcs: sys`.
- Exact package manifest: [Cargo.toml.orig](https://docs.rs/crate/soup3-sys/0.9.0/source/Cargo.toml.orig) inherits version and license from the root workspace manifest.
- The root workspace manifest and exact upstream [LICENSE](https://docs.rs/crate/soup3-sys/0.9.0/source/LICENSE) establish the MIT terms.

Archived exact text: [soup3-0.9.0-LICENSE-MIT.txt](../licenses/upstream/soup3-0.9.0-LICENSE-MIT.txt).

## Scope boundary

Only these two pending Cargo evidence rows and the one shared upstream license-text copy are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
