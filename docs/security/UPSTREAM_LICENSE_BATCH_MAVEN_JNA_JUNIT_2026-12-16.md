# Upstream license evidence batch — Maven JNA and JUnit (2026-12-16)

This batch stores exact-version upstream license texts for selected Maven artifacts. It does not make a distribution-clearance or legal-compatibility determination.

## JUnit 4.13.2

- PURL: `pkg:maven/junit/junit@4.13.2?type=jar`
- Declared SPDX expression in SBOM: `EPL-1.0`
- Exact upstream release: `r4.13.2`
- Text stored: `docs/licenses/upstream/junit-4.13.2-LICENSE-EPL-1.0.txt`
- Source: https://raw.githubusercontent.com/junit-team/junit4/r4.13.2/LICENSE-junit.txt
- Evidence result: the exact upstream release text identifies Eclipse Public License v1.0; the evidence row is marked verified.

## JNA 5.6.0 and JNA Platform 5.6.0

- PURLs: `pkg:maven/net.java.dev.jna/jna@5.6.0?type=jar`, `pkg:maven/net.java.dev.jna/jna-platform@5.6.0?type=jar`
- Declared SBOM expression: `LGPL-2.1-only AND Apache-2.0`
- Exact upstream release: `5.6.0`
- Texts stored: `docs/licenses/upstream/jna-5.6.0-LICENSE-LGPL-2.1.txt`, `docs/licenses/upstream/jna-5.6.0-LICENSE-APACHE-2.0.txt`
- Sources: https://raw.githubusercontent.com/java-native-access/jna/5.6.0/LGPL2.1 and https://raw.githubusercontent.com/java-native-access/jna/5.6.0/AL2.0
- Upstream `LICENSE` text describes the licenses as alternatives and says the user may choose which license to apply. This conflicts with the SBOM's `AND` expression.
- Evidence rows deliberately remain `not confirmed` with an explicit conflict note. No SPDX expression is changed and no license option is selected.

## Scope

Only upstream evidence files, the evidence CSV, and this manifest are changed. No dependencies, lockfiles, SBOMs, source code, NOTICE, workflow, or CI configuration are changed.
