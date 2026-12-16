# 50-record SBOM license evidence batch

**Scope:** 50 version-pinned PURLs in `docs/dependencies/sbom-notice-evidence.csv`.

| Ecosystem / group | Records |
|---|---:|
| Cargo | 17 |
| npm | 3 |
| Maven / AndroidX | 6 |
| Maven / Android Tools 31.7.3 | 24 |
| **Total** | **50** |

## Evidence

- Cargo records are tied to exact crate versions, release commits or published crate source pages; versioned upstream license texts are archived.
- npm records are tied to exact package versions and pinned upstream manifests/license sources.
- AndroidX records link the exact Google Maven POM URL and the matching version-specific metadata page. The Compose BOM PURL is corrected to `type=pom`; the five AndroidX library PURLs are corrected to `type=aar`.
- Android Tools records link exact Google Maven POM URLs. 21 have exact-version artifact pages showing Apache-2.0; three have exact 31.7.3 version-list entries plus Android Tools UTP group license metadata. The POMs are externally linked, not copied into the repository.
- Every row points to an archived license text in `docs/licenses/upstream/`.
- All 50 updated CSV rows are marked `verified`; the three UTP entries backed by version-list plus group metadata are identified separately as lower-confidence.

## SPDX and attribution corrections

- `minisign-verify@0.3.2`: corrected to `MIT AND ISC` because the exact upstream LICENSE preserves ISC terms for derived crypto code.
- `cesu8@1.1.0`: normalized legacy Cargo `Apache-2.0/MIT` to `Apache-2.0 OR MIT`.
- `brotli-decompressor@6.4.2`: normalized legacy Cargo `BSD-3-Clause/MIT` to `BSD-3-Clause OR MIT`.
- `glafira-mother-desktop@0.1.0`: bound to the pinned repository-level Apache-2.0 LICENSE because its package manifest has no license field.
- `ident_case@1.0.1` and `redox_syscall@0.5.18`: exact published-crate evidence links refreshed.
- Six AndroidX packaging PURLs corrected as noted above.

## Evidence files

- `license-batch-core-evidence-2026-12-16.md` — Cargo, npm, and AndroidX records (26 core PURLs).
- `androidx-pom-license-evidence-2026-12-16.md` — six exact AndroidX POM URLs and packaging corrections.
- `android-tools-31.7.3-pom-index-2026-12-16.md` — 24 Android Tools POM references and evidence levels.

The register records exact package coordinates and upstream evidence. External Maven POM URLs remain live references rather than vendored copies; the license texts themselves are archived in the repository.
