# OSV-Scanner findings report — 2026-12-15

**Repository:** `micronizationlab/glafira-open-source`  
**Workflow run:** [49633733009](https://github.com/micronizationlab/glafira-open-source/actions/runs/49633733009)  
**Machine-readable artifact:** [OSV-Scanner results, artifact 16924208058](https://github.com/micronizationlab/glafira-open-source/actions/runs/49633733009/artifacts/16924208058)  
**Scanned revision:** `c64122248b3eb8776f8dd1f4950c1e73278ed5ae` (PR #800 candidate)  
**Scanner:** OSV-Scanner v2.7.1, pinned by immutable OCI digest in the workflow.

## Executive result

The scanner completed with **failure because vulnerability findings were present**. This is the intended diagnostic outcome, not a scanner setup failure. The workflow preserved its JSON results as an artifact.

After deduplicating repeated findings across SBOMs/lockfiles and advisory aliases:

- **75 distinct vulnerability groups**
- **18 package-version combinations**
- Maven: **61 groups** across **15** package-version combinations
- PyPI: **8 groups** across **2** package-version combinations
- crates.io: **6 groups** across **1** package-version combination

The raw workflow annotations contained 197 warning records. These are not 197 independent vulnerabilities: repeated package/advisory observations across inventory inputs and advisory aliases were deduplicated for the counts above.

## Selected package observations

These examples are evidence from the scan output, not an exhaustive per-advisory inventory:

| Ecosystem | Package/version | Distinct groups | Interpretation |
|---|---|---:|---|
| PyPI | `cryptography==46.0.5` | 6 | One scanner advisory requires version-range reconciliation; see below. |
| PyPI | `setuptools==80.9.0` | 2 | Build/packaging context; do not describe this as runtime exposure. |
| crates.io | `zip==4.6.1` | 6 | Reported from the Desktop Rust SBOM. |
| Maven | Android Netty and Bouncy Castle components | Included in Maven total | Verify exact resolved Gradle lock scope before asserting shipped/runtime reachability. |

The OSV-Scanner also recognized `apps/android/gradle/verification-metadata.xml` as an inventory source. Its presence in scanner input does not by itself prove that every reported component is part of the resolved application runtime graph.

## cryptography 46.0.5 reconciliation

The scanner emitted six groups for `cryptography==46.0.5`. The advisory `GHSA-m2h6-j472-rp4c` / CVE-2026-69248 is a version-range discrepancy: the upstream assessment recorded in the repository's cryptography residual-CVE report states that the vulnerable code was introduced in **46.0.6**, so **46.0.5 is outside that specific affected range**.

Accordingly:
- Keep the owner-directed pin at `cryptography==46.0.5`.
- Retain the five other residual cryptography advisories in the owner-facing CVE assessment.
- Do not count CVE-2026-69248 as a confirmed affected-version exposure for 46.0.5 solely because the scanner emitted it.
- Do not change to 50.x or alter any dependency as part of this report.

## Interpretation and limitations

- The 75 groups are deduplicated advisory groups, not a count of unique CVEs, exploitable code paths, or confirmed runtime exposures.
- Scanner output alone does not establish whether a vulnerable API is reachable, whether an affected feature is enabled, or whether a package is shipped in a production artifact.
- Repeated SBOM/lockfile sources and aliases inflate raw record counts; the group count above removes those duplicates.
- Build-only and packaging-only components must not be represented as runtime exposure without evidence.
- Android Gradle findings need reconciliation against the exact resolved lock scope; verification metadata is not itself proof of runtime inclusion.
- No automatic remediation or dependency update was performed.

## Owner constraints preserved

- No dependencies, application code, providers, priorities (P0/P1/P2), CANDIDATE/GAP_CODE classifications, RRS, Voice, branch protection, or `required-ci` settings were changed by this report.
- `cryptography==46.0.5` remains unchanged; no move to 50.x.
- Taskito and `tauri-plugin-secure-store` remain **not confirmed**.
- Sourcery and CodeRabbit are not treated as authoritative reviews or blockers.
- This report makes no production-readiness claim.

## Evidence

- Workflow run: https://github.com/micronizationlab/glafira-open-source/actions/runs/49633733009
- Machine-readable result artifact: https://github.com/micronizationlab/glafira-open-source/actions/runs/49633733009/artifacts/16924208058
- Scanner version: https://github.com/google/osv-scanner/releases/tag/v2.7.1
- cryptography advisory range reconciliation: https://github.com/advisories/GHSA-m2h6-j472-rp4c
