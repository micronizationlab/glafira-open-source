# CI Automation Plan

**Status:** staged automation contract. Workflows must reflect capabilities that exist in the repository; do not add placeholder checks that claim to test nonexistent applications.

## Active foundation checks

### License/provenance audit

The license workflow runs on pull requests. It invokes scripts/check_licenses.py --strict.

The checker validates the software dependency ledger and asset ledger, and consumes CycloneDX JSON SBOM files when present. It fails on incomplete ledger rows, unknown licenses, unreviewed entries marked for distribution, duplicate/conflicting component identities, or a declared build manifest with no corresponding SBOM when strict mode requires one. It does not infer legal compatibility or replace human review.

### Accessibility token contrast

The accessibility workflow runs on pull requests that change design tokens, design accessibility specifications, or the checker itself. It invokes scripts/verify_wcag_contrast.py docs/design/tokens.json.

The checker validates declared foreground/background pairs using the WCAG relative-luminance formula. It reports the number of tested pairs and does not claim accessibility compliance when no pairs are defined. Once the owner approves the token set, the workflow must require the agreed minimum set of pairs and enforce AA thresholds. Native assistive-technology tests remain separate.

## Token generation workflow — staged, not yet enabled

The proposed token generation workflow must not be enabled as a production code generator until:
- the token schema and values are approved;
- Style Dictionary version and lockfile are pinned;
- Kotlin/Swift/CSS output formats and destination modules exist;
- generated files are deterministic and marked generated;
- a clean regeneration produces no diff.

The workflow must run on pull requests and publish generated outputs as artifacts or create a reviewable PR. It must never push directly to main, bypass branch protection, or commit with an unrestricted token. Changes to the token schema, Style Dictionary config, generator scripts and output format must all trigger validation.

## Future build/test workflows

After platform applications and build manifests exist, add separate workflows for Android/KMP, iOS, Windows, native engines, unit/integration/system tests, SBOM generation, vulnerability scanning, signing and release packaging. Use least-privilege permissions, pinned actions, explicit concurrency, artifact retention and reproducible toolchains.

## Required CI invariants

- Pull requests are the change boundary; no workflow writes directly to main.
- No secrets in logs, artifacts or generated files.
- Fail closed on unknown license/provenance data in release-bound components.
- Generated code is reproducible and never hand-edited.
- A skipped/not-yet-applicable test is reported as such, not as a passed product test.
- Pin third-party Actions to reviewed immutable commit SHAs before production enforcement.
