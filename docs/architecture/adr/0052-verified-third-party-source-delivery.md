# ADR-0052: Verified third-party source delivery

- **Status:** Accepted by owner
- **Date:** 2026-12-19
- **Decision owner:** Корчагин Валерий Вячеславович

## Context

Ephemeral CI source-cache artifacts are useful evidence that selected upstream archives were fetched and inspected, but they are not a durable or reproducible input to application builds. Making release builds consume those artifacts would create an undocumented dependency on CI retention.

## Decision

1. Commit the authoritative dependency pins and verification evidence: Cargo.lock, package-lock.json, Gradle verification-metadata.xml, inventory.json and bounded license metadata.
2. Build jobs resolve dependencies from the existing official public Cargo/npm/Maven registries over direct HTTPS and verify them against committed lockfiles and checksum metadata. This is the owner-approved pinned-public-source exception; no new registry origin, permission, token or secret is introduced. Cargo uses `cargo fetch --locked` and `cargo vendor --locked` where source inspection is needed; Node uses `npm ci --ignore-scripts --no-audit --no-fund`; Gradle uses dependency verification with committed SHA-256 metadata.
3. Full source archives on ephemeral CI runners are evidence of acquisition and inspection only. They are not the delivery channel or build input. Vendored trees and node_modules are not committed.
4. This decision introduces no new egress origin or permission. It does not expand third-party license obligations; redistribution remains governed by each upstream license and the existing notice/attribution review process.

## Consequences

- Lockfile and verification-metadata changes are reviewed in the repository and remain stable across subsequent CI runs.
- A mismatch against a committed lock or checksum fails closed.
- Source-cache artifacts may expire without affecting reproducible builds.
- Source inspection and license review remain evidence tasks; the presence of an archive or metadata does not constitute license approval.

## Alternatives considered

- **Build from ephemeral source-cache artifacts:** rejected because artifacts expire and would become an implicit release input.
- **Commit vendor trees and node_modules:** rejected because they increase repository size and may create additional redistribution obligations.
- **Regenerate dependency pins in every CI run:** rejected because it makes the dependency graph mutable and defeats reviewable pinning.
