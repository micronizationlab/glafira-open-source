# Android peripheral integration source acquisition

**Issue:** #1131
**Status:** SOURCE ACQUISITION ONLY — NO RUNTIME ADOPTION
**Snapshot date:** 2026-12-18

## Candidates

| Repository | Purpose | Root license evidence | Adoption status |
|---|---|---|---|
| nordicsemi/Android-BLE-Library | BLE GATT client integration | Root `LICENSE` contains the three-clause BSD terms; GitHub SPDX candidate is BSD-3-Clause | Deferred; not installed |
| mik3y/usb-serial-for-android | USB host serial integration | Root `LICENSE.txt` declares MIT | Deferred; not installed |

## Acquisition contract

The workflow resolves the exact default branch and commit SHA at acquisition time through the owner-approved HTTPS proxy, downloads a bounded codeload archive, records archive size and SHA-256, and inventories license/notice file paths and GitHub SPDX metadata. Pull-request CI runs local tests only; manual acquisition requires the GLAFIRA_APPROVED_HTTPS_PROXY secret. Only the inventory is published; source archives remain ephemeral pending exact license and redistribution review.

- Maximum source archive size: 50 MiB per repository.
- API metadata response limit: 2 MiB.
- Network timeout: 30 seconds.
- No archive extraction, build, Gradle execution, install script, binary execution or runtime linking.
- License identifiers are candidates only; exact license text and NOTICE obligations still require review. Source archive bytes are not published before that review.
- The acquisition manifest does not authorize Android permissions, BLE scanning, USB host access, or Mother Core data access.

## Relationship to the broader portfolio

These are peripheral-specific Android candidates beyond the general 54-repository cross-stage portfolio. They do not replace AndroidX APIs for CameraX, Biometric, Room, WorkManager or DataStore, and do not imply that GLAFIRA needs BLE or USB serial support.

## Required follow-up before adoption

1. Verify exact source commit and archive digest from the artifact inventory.
2. Review the complete license and notices, including any bundled or transitive code.
3. Audit maintenance cadence, security advisories, Android API/minSdk compatibility and hardware support.
4. Define the least-privilege runtime feature and user-consent model before any integration.
5. Keep deferred if the product does not require peripheral connectivity.

## Successful source acquisition evidence

- Workflow run: `50189436753`.
- Historical source archive artifact: `17178148077`, 1,938,621 bytes, SHA-256 `94c5722e6bac6562f30ef1eb1b3b75163c14d56ada90bb024e7b5877bcb99343`. This predates the proxy/redistribution gate and is not treated as license-cleared publication evidence.
- Separate inventory artifact: `17177754007`, 877 bytes, SHA-256 `df65088203b70eb14fcdf625c50f1e7c5c1397b22b8a684d12af371de5133e29`.
- The inventory artifact contains the exact default branches, commit SHAs, archive names, sizes, digests and license/notice paths for both repositories.
- The archive and inventory were produced by the source-only workflow; no source was built, extracted or executed.

## Security corrections

- GitHub API URLs are validated against the exact HTTPS origin before a request is sent.
- The bearer token is attached only to api.github.com; redirects to another origin are rejected.
- Archive path checks are platform-independent and reject POSIX traversal, Windows traversal, backslashes and drive-qualified paths.
- New manual acquisition requires the owner-approved proxy secret and fails closed without it. Pull-request CI does not perform external acquisition.
- Future workflow runs publish the inventory only; source archive bytes are not redistributed until the exact license and intended distribution review is recorded.

- Proxy transport is explicit: urllib accepts only an owner-approved http:// CONNECT proxy endpoint without embedded credentials. It rejects https:// proxy URLs because this standard-library transport does not provide TLS-to-proxy, and workflow/runtime NO_PROXY bypasses are cleared.

## Exact license pre-screen (source-only)

The historical source archive artifact is `17179206025` (1,938,621 bytes; SHA-256 `090608af480867b39705e26a697155cc521f52b6e4b55966c4dd8463f811aafa`); inventory artifact `17178926377` (877 bytes). The inventory pins two repositories:

- `nordicsemi/Android-BLE-Library`, commit `da698f297c75784ca3932bc19777cde93ec7c975`, archive SHA-256 `c1e126eb37f029f30e16c3bdd80bd173493b294f817068762b58eca1d9b76ab2`. The exact root LICENSE is BSD-3-Clause. Obligations include retaining the copyright, conditions and disclaimer in source distributions; reproducing them in binary distribution documentation/materials; and no endorsement using the Nordic name without permission.
- `mik3y/usb-serial-for-android`, commit `18be5076eac9609e05fc6f8eb8364c4c97a34695`, archive SHA-256 `3a7466cb9473f8b5c4ccee8f1704caa525d2d37e2dba998b3ab6147933617b29`. The exact root LICENSE.txt is MIT. Obligations include retaining the copyright and permission notice in copies or substantial portions; the standard warranty/liability disclaimer applies.

**Review status:** assistant technical pre-screen of the exact license files completed on 2026-12-18; this is not legal advice or owner acceptance. Both candidates remain deferred. No runtime bundling or redistribution is approved until the owner records the intended use/distribution mode and acceptance under LICENSE_POLICY.md.

## Archive integrity verification (2026-12-18)

Both retained historical source-cache artifacts were downloaded and checked:
- Artifact `17178148077`: outer ZIP SHA-256 `94c5722e6bac6562f30ef1eb1b3b75163c14d56ada90bb024e7b5877bcb99343`; outer ZIP CRC passed.
- Artifact `17179206025`: outer ZIP SHA-256 `090608af480867b39705e26a697155cc521f52b6e4b55966c4dd8463f811aafa`; outer ZIP CRC passed.

Both artifacts contain the same two nested source ZIPs. Their exact nested SHA-256 values match the inventory above: Nordic BLE `c1e126eb37f029f30e16c3bdd80bd173493b294f817068762b58eca1d9b76ab2` and USB serial `3a7466cb9473f8b5c4ccee8f1704caa525d2d37e2dba998b3ab6147933617b29`. The nested ZIP CRC checks pass; they contain 726 and 157 entries respectively. The second artifact is a duplicate source snapshot, not a new library revision. Both are targeted by cleanup PR #1134; the small inventory artifacts remain preserved.

This verifies archive integrity and identical snapshot content, not legal approval or runtime suitability.

## Android host compatibility and adoption decision (2026-12-18)

Current GLAFIRA Android baseline: AGP 8.7.3, Kotlin 2.0.21, compile/target SDK 35, minSdk 26, Java 17. The current manifest has no Bluetooth or USB-host permissions and the app has no peripheral-I/O service yet.

| Candidate | Exact source version marker | License evidence | Build/platform fit | Disposition |
|---|---|---|---|---|
| Nordic Semiconductor Android BLE Library | Source commit `da698f297c75784ca3932bc19777cde93ec7c975`; root Gradle uses AGP 8.13.2, Kotlin 2.2.20, compile/target SDK 36; Java 17; BLE core minSdk 18 | BSD-3-Clause | The current GLAFIRA toolchain is behind the source tree's compileSdk/Kotlin/AGP baseline. The Java `ble` module itself has a small dependency surface, but the AAR/toolchain compatibility must be proven before adoption. | DEFER until a separately tested Android toolchain upgrade or a pinned older compatible Nordic release is selected. |
| usb-serial-for-android | Source commit `18be5076eac9609e05fc6f8eb8364c4c97a34695`; module version marker `3.12.0beta`; module compileSdk 35, minSdk 17, Java 8 | MIT | Compatible with current SDK/minSdk/Java baseline at source level. The upstream root build uses AGP 9.2.1, so build-from-source in GLAFIRA would require isolation; consuming the published AAR still needs exact artifact provenance and reproducible checksum. | CANDIDATE for an Android Peripheral I/O block; not yet a runtime dependency because the current app has no USB-host feature or user-consent/Device-operation flow. |

Neither library is added to the Android manifest or Gradle dependency graph in this source-acquisition PR. BLE/USB permissions must be granted only after explicit user action and remain subordinate to Owner → Device → Session → Permission → Operation; discovery must not silently authorize a device or create a server-authoritative Device identity.

## Nested metadata and trusted post-merge acquisition

The acquisition script extracts up to 200 LICENSE/NOTICE files and 400 build/lock manifests/readmes per repository (individual metadata file limit 1 MiB; ZIP entry cap 100,000; uncompressed-size cap 256 MiB). Root and first-level manifests are prioritized before deep vendored notices. Inventory records candidate counts, per-file SHA-256 digests and truncation flags. The workflow publishes inventory plus metadata-only files; full source ZIPs remain ephemeral pending exact license/NOTICE and redistribution review.

PR events run local tests only. A merged same-repository PR targeting main triggers acquisition via `pull_request_target: closed`; the job checks merged/base/head repository and explicitly checks out `refs/heads/main`, never executing PR-head code with the approved proxy secret.


## Current artifact and egress boundary (2026-12-18)

The current workflow publishes **only** `inventory.json`. Extracted LICENSE/NOTICE, README and build/lock metadata are retained only in the ephemeral runner workspace; full source archives are also ephemeral. Acquisition always requires `GLAFIRA_APPROVED_HTTPS_PROXY`, clears `NO_PROXY` and `no_proxy` inside the process, and rejects proxy URLs without an explicit port. Manual acquisition is restricted to `main`; post-merge acquisition checks out the immutable PR merge commit SHA rather than a moving branch tip. Metadata extraction rejects Windows drive-qualified path components and verifies resolved output paths remain within the destination directory.
