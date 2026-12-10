# GLAFIRA brand identity

**Status:** Owner-approved visual direction; implementation remains a staged follow-up.  
**Source of truth:** this document, the semantic tokens in tokens.json and the original source snapshot in source/android/GlafiraFlowerLogo.kt.

## Identity

GLAFIRA uses the recognizable green glossy five-petal flower as its brand mark. Preserve the original five-petal geometry, radial green shading, subtle white petal highlights and warm pale center. Do not replace it with a generic flower, emoji, flat five-dot symbol or newly invented logo.

The approved visual direction combines:
- the light-gray canvas and white surfaces from the earlier GLAFIRA design language;
- the compact, friendly character associated with the ICQ 2003 era;
- restrained Apple/macOS-style gloss and finish;
- the original green five-petal GLAFIRA flower.

This is a GLAFIRA identity direction, not a license to copy unrelated ICQ artwork, wordmarks or proprietary assets.

## Canonical flower source

The original Compose drawing was found in the merged owner-approved change in the historical repository:

- Repository: micronizationlab/glafira-ai-hub
- PR: [#860 — combined GLAFIRA visual direction](https://github.com/micronizationlab/glafira-ai-hub/pull/860)
- Merge commit: 5985933b078fa665372d51cd5441871a0efaba5a
- Original source file: app/src/main/java/com/micronizationlab/glafira/MainActivity.kt
- Original functions: GlafiraFlowerLogo() and StatusFlower()

The historical source implemented the flower as a Jetpack Compose Canvas drawing, not as a standalone PNG/SVG file. The original source snapshot is preserved in this repository at source/android/GlafiraFlowerLogo.kt. The scalable SVG in assets/glafira-flower.svg is a derived vector reconstruction of that source, not a claim that the historical repository contained that SVG.

## Color identity

The original Android design system defines brand green #78B83A, action green #3E6F20, and a green gradient. The flower uses #DDF5AC, #83BF46 and #3E6F20 with a #FFF3C6 center. Semantic status colors are separate from brand identity.

Do not use the bright brand green as small text on white without a passing contrast pair. Use the dark action green for text/actions where the token contrast pair applies. Never communicate operational state by color alone; every state requires a readable text label, with an icon as supplementary reinforcement.

## Usage

- Use the flower as the GLAFIRA identity mark in application launch, navigation and brand locations.
- Use the simplified StatusFlower only as a small operational indicator; pair it with a readable status label.
- Preserve aspect ratio and clear space; do not stretch, rotate, recolor arbitrarily, outline, flatten gradients or add decorative animation.
- Use the derived SVG where a scalable image asset is required, subject to the asset-ledger review status.
- The archived Compose file is a provenance snapshot only, not an approved Android implementation. Do not copy, port, wrap or compile it into the application until the source/provenance and license audit, architecture/security review, dependency review and isolated proof-of-concept in [FRAMEWORK_EVALUATION_PLAN.md](../architecture/FRAMEWORK_EVALUATION_PLAN.md) are complete and an evidence-backed owner ADR explicitly approves reuse.
- A new platform-native rendering may be evaluated independently; it must preserve the canonical silhouette, colors and semantics and must not inherit unreviewed AI HUB implementation assumptions.

## Ownership and provenance

The project owner has confirmed that the original GLAFIRA flower source is their property and has authorized its preservation, modification and use in the GLAFIRA project. The historical merged PR and source commit provide traceable provenance. This permission concerns the GLAFIRA flower/source only; it does not grant rights to third-party ICQ wordmarks, artwork or other proprietary materials.
