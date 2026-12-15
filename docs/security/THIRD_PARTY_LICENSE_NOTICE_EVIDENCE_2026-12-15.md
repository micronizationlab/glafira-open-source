# Third-party License and NOTICE Evidence Snapshot — 2026-12-15

**Repository baseline:** `main` at `0805a77fb370335cf782db6c265a8083ca4f6739` (after PR #798).
**Purpose:** record the current machine-readable license evidence and the remaining review gaps. This is not a legal opinion, license-compatibility approval, or production/distribution clearance.

## 1. Evidence inspected

- `LICENSE_POLICY.md` — Apache-2.0 is the selected project license; the dependency compatibility and notices audit is explicitly still in progress.
- Root `LICENSE` — Apache License 2.0 text is present.
- Root `NOTICE` — no file exists at the repository root at this snapshot.
- `docs/dependencies/dependency-ledger.csv` — 35 records: 25 marked direct and 10 marked transitive. Every row has a license identifier and an HTTPS license-evidence URL. Every row's review status still says legal review pending.
- Four checked-in CycloneDX 1.7 documents — 777 component records in total. Every component record currently has a license declaration:
  - Core Lite: 24/24.
  - Desktop Node: 84/84.
  - Desktop Rust: 444/444.
  - Android Gradle: 225/225.

The 777 figure is a sum of SBOM component records, not a deduplicated count of unique packages. Desktop platform-specific packages can appear as separate components.

## 2. What the existing check proves — and does not prove

`scripts/check_licenses.py --strict`, invoked by the existing License and Provenance Check, validates structural evidence: required ledger fields, non-empty license identifiers, selected Python lock/ledger version and hash alignment, SBOM component license declarations and model-manifest evidence. The workflow is triggered for pull requests changing SBOM files or by manual dispatch.

It does **not**:
- determine legal compatibility or select an SPDX alternative on behalf of the project;
- inspect every upstream LICENSE, COPYING, NOTICE, exception or trademark term;
- verify that all 777 SBOM components have corresponding human-reviewed ledger entries;
- generate or validate a root NOTICE file;
- establish which Android Gradle-locked components are actually included in a shipped runtime bundle;
- perform vulnerability/advisory matching.

A green License and Provenance Check therefore means the tested structural checks passed, not that the third-party license and NOTICE audit is complete.

## 3. License evidence requiring focused review

The following are review flags from the current SBOM metadata, not findings of incompatibility:

| Area | Evidence in current SBOM | Required follow-up |
|---|---|---|
| Core Lite | `certifi` 2026.11.20 declares MPL-2.0; BSD-family declarations also occur. | Confirm exact upstream notices and any source-disclosure/attribution obligations for the intended distribution form. |
| Desktop Node | 12 `lightningcss` platform/package components declare MPL-2.0. | Confirm whether these platform variants are shipped, and collect the exact upstream notice/license materials for the shipped set. |
| Desktop Rust | MPL-2.0 components; ICU components declare Unicode-3.0; `r-efi` declares `MIT OR Apache-2.0 OR LGPL-2.1-or-later`; `unicode-ident` includes a conjunctive Unicode-3.0 expression. | Preserve SPDX expression semantics; verify exact release metadata and required notices for the selected distribution. Do not treat OR expressions as simultaneous obligations. |
| Android Gradle | `jna` and `jna-platform` list LGPL-2.1-only and Apache-2.0 license entries; `trove4j` lists LGPL-2.1-only; `javax.annotation-api` lists CDDL/GPL-with-classpath-exception alternatives; JUnit lists EPL-1.0; `kxml2` has non-canonical `BSD style` / `Public Domain` metadata. | Resolve exact upstream license expressions and artifact scopes from POMs and license texts. The current lock/SBOM does not by itself prove runtime bundling. |
| Windows packaging | The dependency ledger records PyInstaller 6.22.3 as `GPL-2.0-or-later WITH Bootloader-exception`, build-time only. | Verify the exact PyInstaller exception text and resulting executable distribution obligations; retain evidence for bundled runtime packages separately. |

Non-canonical metadata strings such as `BSD License`, `BSD style` and `Public Domain` need mapping to exact upstream license texts before treating them as normalized SPDX evidence. A metadata label is not a substitute for the license file.

## 4. NOTICE status

There is no root `NOTICE` file in the inspected `main` tree. This fact alone does not establish a violation: Apache-2.0 does not require every project to create a NOTICE file. However, the project has not yet completed the per-component audit needed to determine which third-party components carry attribution/NOTICE obligations and how those notices must be presented in source or binary distributions.

Do not create a synthetic NOTICE from SPDX identifiers alone. Before creating one, collect exact upstream notice texts and version/revision provenance, deduplicate notices without changing their meaning, and determine the distribution locations required by the applicable licenses. Keep source, build-only, test-only and shipped-runtime components distinguishable.

## 5. Coverage gap

The dependency ledger has 35 entries while the four SBOMs contain 777 component records. The ledger is therefore a partial evidence register, not a complete per-component transitive license review. The current evidence does not establish that all SBOM components have exact upstream license-text, copyright and NOTICE review.

The separate Windows packaging lock has 13 entries and is checked against the ledger by the existing script, but it is not emitted as a fifth SBOM. The Core Lite lock contains 25 entries, with the SBOM generator omitting the pinned build backend `setuptools==80.9.0`. These coverage boundaries must remain explicit.

## 6. Vulnerability scanning boundary

No full-graph vulnerability scanner result is available in this evidence pass. The existing cdxgen workflow creates SBOM inventories; it does not run OSV-Scanner, pip-audit, Trivy, Grype or an equivalent advisory matcher. The current GitHub connector rejected the repository Dependabot/Security alert API endpoints as unsupported, so no Dependabot alert count can be reported.

The separate `docs/security/DEPENDENCY_VULNERABILITY_REPORT_2026-12-15.md` records known advisory findings and explicitly says the npm, Cargo and Gradle graphs have not received a comprehensive scan. Until an actual scanner runs against all locked inputs, report those graphs as **not assessed**, not clean. The owner-directed `cryptography==46.0.5` pin remains unchanged.

## 7. Required evidence to close this audit

1. Reconcile all SBOM component records to exact upstream package releases and license texts, including direct/transitive and build/test/runtime scope.
2. Resolve ambiguous or non-canonical license metadata without changing dependency selections.
3. Review upstream NOTICE and copyright files for each shipped component; prepare a root or distribution-specific NOTICE only where supported by exact source evidence.
4. Determine the actual shipped artifact contents and the notice delivery locations required for each distribution mode.
5. Run a full vulnerability scan over all active lockfiles, including the Windows packaging lock and the verified Desktop lock baseline; preserve scanner/version, timestamp, input hashes, findings and exceptions.
6. Reconcile the known Desktop Cargo lock-baseline difference and missing dependency edges before claiming complete graph coverage.

No code, runtime dependency, lockfile, provider, workflow, priority, candidate status, GAP_CODE, RRS or Voice item is changed by this evidence snapshot. No production-readiness claim is made.
