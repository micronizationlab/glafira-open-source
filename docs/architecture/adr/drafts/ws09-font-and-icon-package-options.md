# ADR draft — WS-09 font and icon package options

- **Status:** Proposed — owner selections recorded 2026-12-15; asset/license evidence remains
- **Date:** 2026-12-15
- **Related workstream:** WS-09 Client Applications & UI; WBS 09.05 Design system
- **Related candidates:** GLF-CAN-049 Lucide; GLF-CAN-050 Tabler Icons; GLF-CAN-051 Phosphor Icons; GLF-CAN-053 Inter; GLF-CAN-054 JetBrains Mono
- **Related artifacts:** GLF-UI-002, GLF-UI-007, GLF-UI-011

> This ADR presents options and evidence requirements only. It does not select an icon library, font family, font package, version or asset set.

## Context and scope

The design-system inventory identifies font and icon package selection as an unresolved coverage gap. The catalogue lists Lucide, Tabler Icons, Phosphor Icons, Inter and JetBrains Mono as CANDIDATE. None is selected by this ADR.

Font choice and icon choice are separate decisions: typography should be evaluated for readability, language coverage and platform rendering; iconography should be evaluated for semantic coverage, visual consistency, accessibility and asset provenance. The owner-approved GLAFIRA brand assets and asset ledger remain governed by their existing records; this ADR does not replace or relicense them.

## Decision

**Proposed; no font or icon package selected.** The owner will decide independently whether to select any candidate, retain platform system fonts/icons, or defer.

### Icon options

1. **Lucide (GLF-CAN-049)** — candidate outline icon family.
2. **Tabler Icons (GLF-CAN-050)** — candidate icon family with its own style and glyph coverage.
3. **Phosphor Icons (GLF-CAN-051)** — candidate icon family with multiple visual weights/styles.
4. **Platform-native / project-owned limited icon set** — compare native platform symbols or a small original set for the required semantic inventory.
5. **Defer / use existing approved assets only** — no new icon package selected.

### Typography options

1. **Inter (GLF-CAN-053)** — candidate primary UI sans-serif family.
2. **JetBrains Mono (GLF-CAN-054)** — candidate monospaced family for code, identifiers or diagnostic values.
3. **Platform system fonts** — retain native system typography and avoid bundling additional font files.
4. **Defer / use current platform defaults** — no new font package selected.

The option lists are not rankings. Inter and JetBrains Mono serve different potential roles and should not be treated as interchangeable alternatives.

## Comparison framework

| Criterion | Lucide | Tabler | Phosphor | Platform/project icons |
|---|---|---|---|---|
| Required glyph coverage | Inventory and verify | Inventory and verify | Inventory and verify | Create/maintain only required set |
| Visual consistency | Verify stroke and sizing | Verify stroke and sizing | Verify weight/style variants | Define local visual rules |
| Tree-shaking / packaging | Verify exact package and build behavior | Verify exact package and build behavior | Verify exact package and build behavior | Verify asset packaging |
| Accessibility | Semantic labels and non-color meaning required | Same | Same | Same |
| License / provenance | Exact release and asset license required | Exact release and asset license required | Exact release and asset license required | Project ownership/provenance required |
| Platform fit | Verify Compose and web/Desktop use | Verify Compose and web/Desktop use | Verify Compose and web/Desktop use | Native symbol availability differs |

| Criterion | Inter | JetBrains Mono | Platform system fonts |
|---|---|---|---|
| Intended role | General UI typography candidate | Monospaced/code/diagnostics candidate | Native platform UI typography |
| Language coverage | Verify required scripts and glyphs | Verify required scripts and glyphs | Depends on OS and installed fonts |
| Readability | Test sizes, weights and density | Test numerals, punctuation and small sizes | Test platform defaults and consistency |
| Packaging | Bundled font files and notices | Bundled font files and notices | Usually avoids bundled font payload |
| Rendering | Verify Android/Desktop rendering and fallback | Verify Android/Desktop rendering and fallback | Native rendering; cross-platform variance |
| License/provenance | Exact font release/license required | Exact font release/license required | Platform terms and redistribution boundaries |

No package is rated or selected by these comparison tables.

## Required evidence

Before owner selection:

- Pin exact upstream repositories, releases/commits and artifact names for every considered package.
- Verify direct and bundled asset licenses, attribution/NOTICE requirements, redistribution permissions and modifications.
- Record font file hashes, glyph coverage, supported scripts, variable/static font variants and fallback behavior.
- Build a required icon inventory from existing component contracts; identify missing, ambiguous or semantically duplicated glyphs.
- Compare visual consistency at target sizes, stroke weights, optical alignment, RTL behavior and high-density rendering.
- Verify that icons used as controls have accessible names and that meaning is not conveyed by color or shape alone.
- Test typography at accessibility text scales, minimum supported sizes, long localized strings and code/diagnostic content.
- Measure bundled asset size and verify unused glyphs/assets can be excluded where supported.
- Add every selected asset and its provenance to the existing design asset ledger before distribution.

## Consequences

### Positive

- Separates typography and iconography decisions and avoids accidental package selection by catalogue presence.
- Makes license, provenance, accessibility and platform-rendering evidence explicit.

### Negative / trade-offs

- A shared icon/font package can improve consistency but introduces bundled assets and license/maintenance obligations.
- Platform-native assets reduce bundled payload but may create cross-platform visual differences.
- Deferring avoids premature selection but leaves the design-system package gap open.

### Security and privacy

Fonts and icons are static assets, but their upstream supply chain and build-time packages still require provenance and integrity review. No remote asset fetching at runtime is proposed.

### Accessibility and platform behavior

Icons require semantic labels when meaningful and must not replace text for critical actions without an accessible name. Typography must remain legible under text scaling, localization and contrast requirements.

### Performance, resource use and cost

Measure font and icon payload size, startup/rendering impact and build-time tree-shaking. Do not bundle complete families by default without evidence of need.

## Validation and acceptance criteria

A future owner decision must record separate icon and font choices (or explicit deferral), exact artifact/version/license evidence, asset-ledger entries, glyph/script coverage, accessibility results, platform rendering checks and payload measurements.

## Migration and exit strategy

Keep semantic icon names and typography roles separate from package-specific identifiers. Selected assets must be replaceable without changing component contracts. Preserve provenance and license notices when assets are updated or removed.

## Approval

- Owner decision: **Outstanding — no icon or font package selected.**
- Decision date: Pending.
- Conditions: GLF-CAN-049–051 and GLF-CAN-053–054 remain CANDIDATE. No package, font asset, dependency, manifest, lockfile, code or UI implementation is authorized by this Proposed ADR.

## Owner decision addendum — 2026-12-15

The owner selected **Inter** and **JetBrains Mono** for typography, and **Lucide** for the icon family. **Tabler** and **Phosphor** are not selected and must remain unselected candidates. This supersedes earlier statements that no font or icon package had been selected. Exact font files, package releases, glyph/asset provenance, direct/bundled licenses, notices, redistribution terms and platform rendering evidence remain open. No asset integration, code or dependency change is authorized.
