# Version-pinned Maven license evidence — Hamcrest 1.3 batch

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Shared upstream release evidence

The Debian Sources copy of upstream Hamcrest 1.3 release source (`libhamcrest-java 1.3-5`) contains the three module POMs and the shared `hamcrest-parent-1.3.pom`. The parent POM identifies the license as `New BSD License` and lists the three modules. The exact upstream `LICENSE.txt` from the same source package is archived.

## Verified artifacts

### 1. `pkg:maven/org.hamcrest/hamcrest-core@1.3?type=jar`

- Exact artifact POM: [hamcrest-core-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-core-1.3.pom).
- Parent POM: [hamcrest-parent-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-parent-1.3.pom) declares New BSD License.

### 2. `pkg:maven/org.hamcrest/hamcrest-integration@1.3?type=jar`

- Exact artifact POM: [hamcrest-integration-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-integration-1.3.pom).
- Parent POM: [hamcrest-parent-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-parent-1.3.pom) declares New BSD License.

### 3. `pkg:maven/org.hamcrest/hamcrest-library@1.3?type=jar`

- Exact artifact POM: [hamcrest-library-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-library-1.3.pom).
- Parent POM: [hamcrest-parent-1.3.pom](https://sources.debian.org/src/libhamcrest-java/1.3-5/hamcrest-parent-1.3.pom) declares New BSD License.

Shared complete upstream license: [LICENSE.txt](https://sources.debian.org/src/libhamcrest-java/1.3-5/LICENSE.txt), archived as [hamcrest-1.3-LICENSE-BSD-3-Clause.txt](../licenses/upstream/hamcrest-1.3-LICENSE-BSD-3-Clause.txt). The notice, conditions and disclaimer are preserved exactly.

## Scope boundary

Only these three Maven evidence rows and the one shared upstream license-text copy are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
