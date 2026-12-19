# Security Policy

## Source and artifact verification

GLAFIRA Open Source uses a pinned-source, verify-before-use policy for externally acquired source code and build artifacts.

- Every downloaded artifact in the AndroidX, Windows, Tauri, and Portfolio acquisition scope must have an approved upstream source and an exact version, revision, or immutable artifact identity.
- The expected SHA-256 digest must be recorded in reviewed verification metadata, a lock file, or an equivalent repository-controlled manifest.
- SHA-256 verification is mandatory and must complete successfully before an artifact is extracted, compiled, linked, executed, or otherwise used.
- Missing digests, digest mismatches, mutable/unpinned source references, and unverifiable downloads are hard failures. Do not bypass verification to recover a failed download.
- Direct HTTPS downloads are permitted when compatible proxy infrastructure is unavailable. Removing a proxy requirement does not weaken source pinning, TLS transport, or SHA-256 verification.
- Unverified external dependencies are prohibited. New dependencies and updates require review of provenance, exact version, license, maintenance status, and security impact.

The AndroidX source acquisition workflow (`.github/workflows/androidx-source-jars.yml`) uses Gradle dependency verification metadata for source JAR integrity. The Windows native source catalog workflow (`.github/workflows/windows-native-source-catalog.yml`) validates pinned source artifacts against recorded SHA-256 values. Tauri and Portfolio acquisition paths are governed by the same policy: an artifact is not approved for use until its expected SHA-256 digest is checked successfully.

A checksum establishes integrity relative to the trusted expected digest; it does not by itself prove that upstream source code is benign. Source selection, provenance, license review, and changes to trusted digests remain subject to review.

## Reporting a Vulnerability

Please do not disclose exploitable vulnerabilities in public issues or pull requests.

1. Open the repository's **Security** tab on GitHub.
2. Select **Advisories**, then **Report a vulnerability** (or **Report a vulnerability privately**, depending on GitHub's current interface).
3. Provide a clear description, affected versions/commits, impact, reproduction steps or proof of concept, and any suggested mitigation.
4. Avoid including live credentials, personal data, or unrelated sensitive information. If GitHub Private Vulnerability Reporting is unavailable, contact the repository maintainers through a private channel listed on the repository profile and request a secure reporting route.

The maintainers will acknowledge the report, assess severity and affected versions, coordinate remediation, and publish an advisory when disclosure is appropriate.

## Supported versions

Unless a release-specific security policy is published, security fixes are assessed against the current default branch. Older releases may not receive fixes; report the affected version or commit so maintainers can evaluate impact.
