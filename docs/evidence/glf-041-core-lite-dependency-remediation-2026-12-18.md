# Core Lite dependency remediation evidence — 2026-12-18

## Scope

This change replaces only the vulnerable Core Lite package pins and their hash-locked installation inputs:

- `cryptography 46.0.5` → `51.0.1`
- `setuptools 80.9.0` → `84.2.1`

The same pins are updated in `pyproject.toml`, `requirements.lock`, and `packaging-requirements.lock`. No application source, API, schema, or other dependency version is changed.

## Upstream release and artifact evidence

### cryptography 51.0.1

PyPI release page: https://pypi.org/project/cryptography/51.0.1/

- Released 2026-12-04.
- PyPI reports full provenance for all 62 files in the release.
- The release supports Python >=3.9; CPython 3.11 ABI3 wheels are compatible with the project's CPython 3.12 target.
- SHA-256 values below are copied from the exact PyPI release-file records:

| Artifact | SHA-256 |
|---|---|
| `cryptography-51.0.1.tar.gz` | `1f763c5bcb70bd3edcf94ba085ea576de3e1f8ca77703b7c06838a67762d7483` |
| `cryptography-51.0.1-cp311-abi3-win_amd64.whl` | `4cff43c6fde29acf0466adca952a9be5832e08fc4486d2e2bc500578b15c4854` |
| `cryptography-51.0.1-cp311-abi3-manylinux_2_28_x86_64.whl` | `da039a0be9bf0d9f45d9993dc73335791f254049fb0acedf83b8af86d6dd99d4` |

### setuptools 84.2.1

PyPI release page: https://pypi.org/project/setuptools/84.2.1/

- Released 2026-10-20.
- PyPI reports **no provenance** for this release. The exact SHA-256 values are published by PyPI and are pinned below; this is checksum verification, not a claim of build provenance.

| Artifact | SHA-256 |
|---|---|
| `setuptools-84.2.1-py3-none-any.whl` | `ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2` |
| `setuptools-84.2.1.tar.gz` | `3ff8b3b5492a0aa66960f4419365a86b84e013070d4313e4d4a6894f5d64d6bc` |

## Validation required

- Hash-locked install of `requirements.lock`.
- `pip check`.
- Mother Core unit and regression tests.
- Core Lite wheel build and wheel verification.
- Windows Python 3.12 install and frozen executable packaging using `packaging-requirements.lock`.
- Fresh OSV scan against exact current lockfiles after merge.
- Regenerate `docs/sbom/core-lite.cdx.json` from the updated `requirements.lock`.

This PR itself does not claim OSV clean. Android findings and the stale Desktop Rust SBOM remain separate remediation streams.


## License and component ledger

The Core Lite component register and dependency ledger are updated in the same remediation task. Exact upstream license texts are stored at:
- `docs/licenses/upstream/cryptography-51.0.1-LICENSE-APACHE.txt`
- `docs/licenses/upstream/cryptography-51.0.1-LICENSE-BSD.txt`
- `docs/licenses/upstream/setuptools-84.2.1-LICENSE.txt`

The dependency ledger's SHA-256 sets match both lockfiles. PyPI provenance for cryptography is recorded; setuptools provenance is explicitly marked unavailable.
