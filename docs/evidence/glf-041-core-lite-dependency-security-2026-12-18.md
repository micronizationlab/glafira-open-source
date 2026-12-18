# GLAFIRA 041 — Core Lite dependency security remediation

**Date:** 2026-12-18  
**Status:** Evidence-backed remediation plan; no dependency change in this PR  
**Source:** OSV scan artifact `17184675377` from PR #1140

## 1. Scan accounting

The OSV artifact contains **197 raw result records**. Deduplicating by package/version/advisory yields **84 unique package-version-advisory triples** across **83 unique advisory IDs**. The raw total repeats some packages across lockfiles, verification metadata and SBOMs; it must not be described as 197 distinct vulnerabilities.

This note isolates the two current Core Lite package pins. Android Gradle findings and the stale Desktop Rust SBOM are separate workstreams.

## 2. Current Core Lite pins

| Package | Current pin | Evidence source | Unique advisory IDs |
|---|---:|---|---:|
| `cryptography` | 46.0.5 | `pyproject.toml`, `requirements.lock`, `packaging-requirements.lock`, `docs/sbom/core-lite.cdx.json` | 11 |
| `setuptools` | 80.9.0 | `pyproject.toml` build-system, both requirements lockfiles | 3 |

### cryptography 46.0.5

Observed IDs:

- `GHSA-537c-gmf6-5ccf`
- `GHSA-g6cj-pr64-35w5`
- `GHSA-jwv3-5hgf-82ww`
- `GHSA-m2h6-j472-rp4c`
- `GHSA-m959-cc7f-wv43`
- `GHSA-p423-j2cm-9vmq`
- `PYSEC-2026-35`
- `PYSEC-2026-3552`
- `PYSEC-2026-3553`
- `PYSEC-2026-3554`
- `PYSEC-2026-36`

The observed OSV fixed-version metadata includes 46.0.6, 46.0.7, 49.0.0 and 50.0.0 thresholds across this advisory set. Version **51.0.1** is later than those thresholds. PyPI lists 51.0.1 as released on 2026-12-04, supports Python 3.12, and reports full provenance for all 62 release files:

- [PyPI cryptography 51.0.1](https://pypi.org/project/cryptography/51.0.1/)
- [PYSEC-2026-35](https://osv.dev/vulnerability/PYSEC-2026-35)
- [PYSEC-2026-36](https://osv.dev/vulnerability/PYSEC-2026-36)
- [PYSEC-2026-3552](https://osv.dev/vulnerability/PYSEC-2026-3552)
- [PYSEC-2026-3553](https://osv.dev/vulnerability/PYSEC-2026-3553)
- [PYSEC-2026-3554](https://osv.dev/vulnerability/PYSEC-2026-3554)

**Recommended exact target for the follow-up implementation PR:** `cryptography==51.0.1`. This is a version recommendation based on the observed advisory fix thresholds, not a claim that the new pin has already passed GLAFIRA tests or a fresh OSV scan.

### setuptools 80.9.0

Observed IDs:

- `GHSA-h35f-9h28-mq5c`
- `GHSA-xmj3-9gf7-h52w`
- `PYSEC-2026-3447`

The observed fix thresholds are 83.0.0 and 84.1.0. PyPI lists **84.2.1** as the latest release on 2026-12-18; it is above both thresholds:

- [PyPI setuptools 84.2.1](https://pypi.org/project/setuptools/84.2.1/)
- [PYSEC-2026-3447](https://osv.dev/vulnerability/PYSEC-2026-3447)
- [GHSA-xmj3-9gf7-h52w](https://osv.dev/vulnerability/GHSA-xmj3-9gf7-h52w)

PyPI reports **no provenance metadata** for setuptools 84.2.1. The release files do have published SHA-256 checksums:
- sdist `setuptools-84.2.1.tar.gz`: `3ff8b3b5492a0aa66960f4419365a86b84e013070d4313e4d4a6894f5d64d6bc`
- wheel `setuptools-84.2.1-py3-none-any.whl`: `ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2`

**Recommended exact target for the follow-up implementation PR:** `setuptools==84.2.1`, with those hashes independently verified against the downloaded artifacts before promotion.

## 3. Required implementation sequence

The follow-up must be one independent dependency-remediation PR. It must update these files as one consistent set:

1. `apps/mother-core/pyproject.toml`
   - build backend pin: `setuptools==84.2.1`
   - direct runtime pin: `cryptography==51.0.1`
2. `apps/mother-core/requirements.lock`
3. `apps/mother-core/packaging-requirements.lock`
4. `docs/sbom/core-lite.cdx.json`

Do not hand-edit only one lockfile or leave the SBOM describing the old package versions. Regenerate exact hash entries for the actual supported Linux and Windows Python 3.12 runners. Verify the selected PyPI artifacts and checksums before committing them.

## 4. Required verification on the exact implementation head

- Install runtime dependencies with `pip install --require-hashes -r requirements.lock`.
- Install packaging dependencies with `pip install --require-hashes -r packaging-requirements.lock`.
- Run `pip check`.
- Run `python -m compileall -q src tests`.
- Run the complete Mother Core unit/API test suite.
- Build the Core Lite wheel with the locked build backend.
- Run the Windows packaging job with the updated packaging lock.
- Regenerate and inspect the Core Lite SBOM.
- Run OSV against the exact updated lockfiles and SBOM; record any residual findings rather than suppressing them.

No version bump is complete until the exact-head lock/hash checks, build, tests, SBOM and OSV rescan pass.

## 5. Separate findings not closed by this note

- **Android:** the OSV artifact also reports current Gradle-lock findings in Guava, protobuf-java, Commons IO, Netty, Commons Compress, jose4j, Bouncy Castle, JDOM and Kotlin Gradle Plugin. These require a separate Android dependency remediation task and updated Gradle verification metadata/SBOM.
- **Desktop Rust SBOM:** `docs/sbom/desktop-rust.cdx.json` reports `zip==4.6.1`, while the exact PR #1140 `Cargo.lock` contains `zip==9.4.1`. Regenerate the Desktop SBOM from the current lockfile before treating those stale 4.6.1 advisories as current runtime exposure.
- This note does not resolve the repository-wide OSV failure and does not make any production-readiness claim.

## 6. Scope and non-changes

Documentation only. No dependency pin, lockfile, SBOM, runtime source, API, schema, workflow, production persistence or authority change is made here.
