# Version-pinned Cargo license evidence — JSON pointer and patch batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified artifacts

1. `pkg:cargo/ident_case@1.0.1` — exact published crate manifest identifies `MIT/Apache-2.0`; exact crate source archive contains its MIT LICENSE text. The versioned manifest and license source are available at [Cargo.toml.orig](https://docs.rs/crate/ident_case/1.0.1/source/Cargo.toml.orig) and [LICENSE](https://docs.rs/crate/ident_case/1.0.1/source/LICENSE). The archived MIT text is stored at [ident_case-1.0.1-LICENSE-MIT.txt](../licenses/upstream/ident_case-1.0.1-LICENSE-MIT.txt); the canonical Apache-2.0 text is linked separately.

2. `pkg:cargo/json-patch@5.0.0` — exact 5.0.0 crate metadata identifies `MIT/Apache-2.0`; the version-matched docs.rs source listing includes both LICENSE files and the Cargo manifest. [Versioned Cargo.toml source](https://docs.rs/crate/json-patch/5.0.0/source/Cargo.toml) and [versioned MIT license source](https://docs.rs/crate/json-patch/5.0.0/source/LICENSE-MIT) establish the package version and MIT notice. The archived MIT text is stored at [json-patch-5.0.0-LICENSE-MIT.txt](../licenses/upstream/json-patch-5.0.0-LICENSE-MIT.txt); the canonical Apache-2.0 text is linked separately.

3. `pkg:cargo/jsonptr@0.8.2` — versioned docs.rs crate documentation identifies 0.8.2 and states that the crate is dual licensed under Apache-2.0 or MIT. The controlling license section explicitly links the upstream LICENSE-APACHE and LICENSE-MIT files: [jsonptr 0.8.2 documentation and license section](https://docs.rs/jsonptr/0.8.2/jsonptr/). Canonical full texts for both SPDX licenses are attached through the existing repository copies.

## Scope and limitations

These are three existing SBOM components, not new dependencies. Their existing SPDX expressions are preserved. No dependency manifest, lockfile, application code, workflow, CI policy, or SBOM license expression is changed. Evidence establishes the declared license identity and points to the version-matched upstream source; it is not a legal opinion on third-party patent or trademark issues.
