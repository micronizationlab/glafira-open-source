# GLAFIRA brand identity

**Status:** Owner-approved visual direction; implementation and legal review are separate gates.  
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

Do not use the bright brand green as small text on white without a passing contrast pair. Use the dark action green for text/actions where the token contrast pair applies. Never communicate operational state by color alone.

## Usage

- Use the flower as the GLAFIRA identity mark in application launch, navigation and brand locations.
- Use the simplified StatusFlower only as a small operational indicator; pair it with a readable status label.
- Preserve aspect ratio and clear space; do not stretch, rotate, recolor arbitrarily, outline, flatten gradients or add decorative animation.
- Use the vector asset where a scalable image is required; use the original Compose implementation for native Android rendering.
- Platform implementations may use native drawing/rendering, but must preserve the canonical silhouette, colors and semantics.

## Legal and provenance boundary

The source provenance is established by the historical merged PR and source commit. The exact license grant and any trademark/derivative-work permissions have not been independently established by this PR. The asset ledger marks legal/trademark review as pending. Do not represent this PR as resolving those rights or as granting third-party ICQ rights.
