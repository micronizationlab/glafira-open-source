# Security Policy

## Source and artifact verification

GLAFIRA Open Source applies a pinned-source, verify-before-use policy. The repository's current enforcement is specific to each acquisition path; do not infer that every downloaded file is covered by SHA-256 verification.

### Implemented verification

- **AndroidX source JARs:** `.github/workflows/androidx-source-jars.yml` acquires the pinned inputs. `scripts/fetch_androidx_source_jars.py` requires a committed Gradle verification SHA-256 for each source JAR and fails on a missing or mismatched digest before inspecting the JAR.
- **Windows native source archives:** direct HTTPS acquisition is supported. The four pinned `windows-sys` crate archives (0.52.0, 0.59.0, 0.61.2 and 0.101.0) are checked against committed expected SHA-256 values before extraction.
- **Tauri dependencies:** Cargo validates registry package checksums recorded in `Cargo.lock`; npm `ci` validates the `sha512` integrity values in `package-lock.json`. The npm mechanism is SHA-512 lockfile integrity verification, not SHA-256 verification.

### Not yet covered by expected SHA-256 verification

- **AndroidX companion POM files:** the acquisition script downloads and parses POM files for license metadata, but does not compare them with a committed expected digest. The source-JAR SHA-256 guarantee does not extend to these POM files.
- **Windows `win32metadata-v71.0.52-preview` archive:** its source revision is pinned to a Git commit, but no expected archive SHA-256 is committed. The script computes the downloaded archive's digest but skips the comparison when no expected digest is supplied. It is not SHA-256-verified before extraction.
- **Portfolio source archives:** the current acquisition script downloads and extracts GitHub tarballs without comparing them with a committed expected archive digest. Verify-before-extract SHA-256 enforcement for this path is **Planned**, not implemented.

Do not describe any item in the not-yet-covered list as digest-verified. Before an uncovered input is accepted for use, add and review an immutable expected digest and enforce comparison before parsing or extraction. A digest recorded from the same untrusted download is not an independent integrity check.

Direct HTTPS downloads are permitted for the workflows that explicitly support them. Transport choice does not replace source pinning or the integrity checks described above. A checksum establishes integrity relative to the trusted expected digest; it does not by itself prove that upstream source code is benign. Source selection, provenance, license review, and changes to trusted digests remain subject to review.

## Reporting a Vulnerability

Please do not disclose exploitable vulnerabilities in public issues or pull requests.

1. Open the repository's **Security** tab on GitHub.
2. Select **Advisories**, then **Report a vulnerability** (or **Report a vulnerability privately**, depending on GitHub's current interface).
3. Provide a clear description, affected versions/commits, impact, reproduction steps or proof of concept, and any suggested mitigation.
4. Avoid including live credentials, personal data, or unrelated sensitive information. If GitHub Private Vulnerability Reporting is unavailable, contact the repository maintainers through a private channel listed on the repository profile and request a secure reporting route.

The maintainers will acknowledge the report, assess severity and affected versions, coordinate remediation, and publish an advisory when disclosure is appropriate.

## Supported versions

Unless a release-specific security policy is published, security fixes are assessed against the current default branch. Older releases may not receive fixes; report the affected version or commit so maintainers can evaluate impact.
