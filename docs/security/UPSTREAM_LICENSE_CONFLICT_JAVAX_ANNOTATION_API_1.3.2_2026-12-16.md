# Version-pinned Maven license evidence — javax.annotation-api 1.3.2 conflict

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Artifact

`pkg:maven/javax.annotation/javax.annotation-api@1.3.2?type=jar`

- Exact upstream release tag: [javaee/javax.annotation 1.3.2](https://github.com/javaee/javax.annotation/tree/1.3.2), resolved to commit `5000694c178b93a952510dff6afcc2101e6e0490`.
- Exact source POM: [pom.xml](https://github.com/javaee/javax.annotation/blob/5000694c178b93a952510dff6afcc2101e6e0490/pom.xml) declares version `1.3.2` and license name `CDDL + GPLv2 with classpath exception`. The POM's license header states that the choice is CDDL 1.1 or GPL Version 2 only, with the GPL Classpath Exception.
- Complete upstream [LICENSE](https://github.com/javaee/javax.annotation/blob/5000694c178b93a952510dff6afcc2101e6e0490/LICENSE) contains CDDL 1.1 and GPLv2 license text and is archived byte-for-byte.

## SBOM mismatch

The existing SBOM row declares:

`CDDL-1.0 OR GPL-2.0-or-later OR Classpath-exception-2.0`

The upstream release instead describes:

`CDDL-1.1 OR GPL-2.0-only WITH Classpath-exception-2.0`

The SBOM expression differs in the CDDL version, the GPL version qualifier, and the SPDX structure for the classpath exception (`OR` versus `WITH`). The ledger therefore keeps this PURL **not confirmed** and records the exact upstream evidence. The SBOM expression is not silently rewritten in this PR.

## Scope boundary

Only the evidence status, source links and exact upstream LICENSE copy for this one Maven PURL are added. No SBOM component expression, dependency, lockfile, application code, workflow or CI policy is changed.
