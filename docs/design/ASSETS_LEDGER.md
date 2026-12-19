# ASSETS_LEDGER — Asset provenance and licensing

**Policy:** see [ADR-0008 decision 51](../architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md) and [LICENSE_POLICY.md](../../LICENSE_POLICY.md).

This document is the human-readable index and minimum record template. The machine-readable asset inventory is [asset-ledger.csv](asset-ledger.csv). Every non-system, non-generated asset distributed with GLAFIRA must have a corresponding record before merge.

## Required fields

| File / path | Source | License / SPDX | Original source URL | Author / rights holder | Attribution | Download date | SHA-256 | Permitted use | Platforms | Review status |
|---|---|---|---|---|---|---|---|---|---|---|
| `path/to/asset` | upstream / project-owned / generated | exact license identifier | canonical URL | name or organization | required / not required + text | YYYY-MM-DD | digest | explicit allowed use | Android / Windows / iOS | pending / approved / rejected |

For each asset, retain the exact upstream revision where available, license text or source link, modification history and any redistribution/attribution obligations. Unknown provenance or unclear rights means the asset is not approved for distribution.

## Review and CI requirements

- System fonts and platform-provided icons need no vendored binary asset entry.
- Original project-owned assets still require a provenance record and confirmation of the owner's rights.
- Third-party fonts, icons, images, illustrations, sounds, model weights and other binaries require exact source, license, attribution, download date and checksum.
- CI must check newly added distributable binary assets against the ledger. A missing record, missing checksum, unknown license or license incompatibility fails the asset audit.
- Required notices and attribution must be included in the corresponding release package.
- Model weights are also governed by [MODEL_LICENSE_LEDGER.md](../architecture/MODEL_LICENSE_LEDGER.md); the asset ledger does not replace model-specific license review.

## Current inventory

See [docs/design/asset-ledger.csv](asset-ledger.csv) for the existing machine-readable GLAFIRA flower source records. Existing records marked pending legal/trademark review are not automatically cleared for every third-party mark or brand use.

## Verified dependency source delivery — owner decision 2026-12-19

- **Decision:** Cargo.lock, package-lock.json, Gradle verification-metadata.xml, dependency inventories and license metadata are committed to the repository as the auditable dependency pins and evidence.
- **Build consumption:** builds resolve dependencies from their official registries using `cargo fetch --locked`, `cargo vendor --locked` where source inspection is needed, `npm ci`, and Gradle dependency verification against committed SHA-256 metadata.
- **Ephemeral artifacts:** full source archives on CI runners are verification evidence only. They are not a distribution channel or build input. Vendor trees and node_modules are not committed.
- **Network/licensing boundary:** this records no new egress origin or permission. It does not expand third-party license obligations; existing licenses, notices and attribution duties remain subject to normal review before redistribution.
- **Status:** accepted delivery model; each source acquisition remains subject to immutable pins, checksum verification and license review.
