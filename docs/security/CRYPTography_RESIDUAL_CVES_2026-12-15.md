# Residual cryptography security advisory assessment

**Assessment date:** 2026-12-15  
**Repository baseline:** `main` after SBOM refresh PR #797  
**Package:** PyPI `cryptography==46.0.5`  
**Evidence:** `apps/mother-core/requirements.lock` and `docs/sbom/core-lite.cdx.json` both identify version `46.0.5`.  
**Disposition:** Record residual exposure; do not change the pin in this report.

## Executive summary

The current Core Lite lockfile pins `cryptography==46.0.5`. Comparing that exact version with the published affected ranges shows that **five of the six requested advisories include 46.0.5**. CVE-2026-69248 does **not** include 46.0.5: its vulnerable code was introduced in 46.0.6.

This is a version-range assessment, not proof that every vulnerable code path is reachable in GLAFIRA. Reachability depends on application use, input control, certificate-chain topology, build provenance (wheel versus source distribution), and the linked crypto library. No runtime behavior or dependency was changed as part of this report.

The owner has explicitly directed that the pin remain at 46.0.5 and that 50.x not be adopted now. This report preserves that decision and records the residual risk rather than silently changing the dependency.

## Finding matrix

| Advisory | Affected range / condition | Fixed version stated by advisory | 46.0.5 assessment |
|---|---|---|---|
| CVE-2026-34073 / GHSA-m959-cc7f-wv43 | `cryptography < 46.0.6`; DNS name constraints were not applied to the peer name in the described validation case | 46.0.6 | **In affected range** |
| CVE-2026-39892 / GHSA-p423-j2cm-9vmq | `>=45.0.0, <46.0.7`; non-contiguous Python buffers passed to buffer-accepting APIs could cause a buffer overflow | 46.0.7 | **In affected range** |
| GHSA-537c-gmf6-5ccf | `>=0.5.0, <48.0.1`; PyPI wheels bundled a vulnerable OpenSSL copy | 48.0.1 | **In affected range if using upstream PyPI wheels**; source builds have a separate linked-OpenSSL responsibility |
| CVE-2026-69248 / GHSA-m2h6-j472-rp4c | `>=46.0.6, <49.0.0`; wildcard DNS SAN handling could escape a narrower permitted name constraint | 49.0.0 | **Not affected by this specific version range**; introduced in 46.0.6 |
| CVE-2026-69249 / GHSA-jwv3-5hgf-82ww | `>=42.0.0, <49.0.0`; duplicate self-signed intermediates can cause exponential certificate path-building work | 49.0.0 | **In affected range** |
| CVE-2026-69247 / GHSA-g6cj-pr64-35w5 | `>=44.0.0, <50.0.0`; PKCS#7 EnvelopedData decryption can expose distinguishable error/timing behavior (Bleichenbacher oracle) | 50.0.0 | **In affected range**; upstream fix is 50.0.0 |

## Risk and applicability notes

1. **CVE-2026-34073:** the issue concerns uncommon X.509 name-constraint/certificate topologies. The version is in range. Confirm whether GLAFIRA performs peer-name verification with attacker-influenced certificate chains and whether the relevant verifier path is used.
2. **CVE-2026-39892:** the issue is a memory-safety defect for non-contiguous buffers passed to affected buffer-accepting APIs. The version is in range. Confirm whether application-controlled non-contiguous buffers can reach affected cryptography APIs; do not infer reachability from package presence alone.
3. **GHSA-537c-gmf6-5ccf:** applicability depends on installation provenance. The advisory specifically concerns wheels distributed by the cryptography project with statically linked OpenSSL. Establish whether the deployed artifact uses that wheel or a source build and identify the actual linked OpenSSL build before assigning exploitability.
4. **CVE-2026-69248:** exclude from the 46.0.5 affected-version count. The vulnerable wildcard matching code was introduced in 46.0.6. Do not mark it as a confirmed exposure for the current pin.
5. **CVE-2026-69249:** version range includes 46.0.5. The described impact requires processing attacker-supplied certificate chains through the affected PolicyBuilder path. Verify whether that API and trust-boundary scenario exist in the application.
6. **CVE-2026-69247:** version range includes 46.0.5. Exploitation requires an application to decrypt attacker-supplied PKCS#7 EnvelopedData and expose distinguishable outcomes/timing. Confirm whether any such decrypt path exists; ordinary cryptography package presence is not sufficient.

## Decision record and constraints

- Keep `cryptography==46.0.5` as explicitly directed; this report does not modify the lockfile.
- Do not move to 50.x now.
- Do not select or replace cryptographic providers.
- Do not change priority labels, task status, CANDIDATE/GAP_CODE classifications, or implementation scope.
- Do not claim that the six advisories are all exploitable in GLAFIRA.
- Treat the five in-range findings as **residual version exposure pending call-path and build-provenance analysis**. CVE-2026-69248 is outside the current version's affected range.
- Any future dependency change requires its own narrowly scoped decision and PR; this report itself is documentation-only.

## References

- CVE-2026-34073: https://github.com/advisories/GHSA-m959-cc7f-wv43
- CVE-2026-39892: https://nvd.nist.gov/vuln/detail/CVE-2026-39892 and https://github.com/advisories/GHSA-p423-j2cm-9vmq
- GHSA-537c-gmf6-5ccf: https://github.com/advisories/GHSA-537c-gmf6-5ccf
- CVE-2026-69248: https://access.redhat.com/security/cve/cve-2026-69248 and https://github.com/advisories/GHSA-m2h6-j472-rp4c
- CVE-2026-69249: https://access.redhat.com/security/cve/cve-2026-69249 and https://github.com/advisories/GHSA-jwv3-5hgf-82ww
- CVE-2026-69247: https://access.redhat.com/security/cve/cve-2026-69247 and https://github.com/advisories/GHSA-g6cj-pr64-35w5
