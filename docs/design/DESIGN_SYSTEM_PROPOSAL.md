# GLAFIRA Visual Design System

**Workstream:** WS09 — Client Applications & UI  
**Packages:** 09.05 Design System; 09.06 Shared Client Logic  
**Date:** 2026-12-04  
**Status:** Owner-approved visual direction; platform implementation and accessibility evidence remain staged follow-up work.

## 1. Approved identity and visual direction

The approved GLAFIRA visual direction combines:

1. Light-gray canvas, white cards/surfaces, clear grouping and readable hierarchy.
2. ICQ 2003-inspired friendly character and compact visual rhythm.
3. Restrained Apple/macOS-style gloss, without heavy glass blur.
4. The original green glossy five-petal GLAFIRA flower as the canonical brand mark.

The flower is not to be replaced by a generic icon or a newly invented logo. Its historical source was found in the merged owner-approved change in micronizationlab/glafira-ai-hub PR #860 (merge commit 5985933b078fa665372d51cd5441871a0efaba5a). The original implementation was a Jetpack Compose Canvas drawing in MainActivity.kt, not a standalone image file. This repository preserves that source in source/android/GlafiraFlowerLogo.kt and provides a derived scalable SVG at assets/glafira-flower.svg. The SVG is a reconstruction from the source geometry, not an original historical binary asset.

See [BRAND.md](BRAND.md), [DESIGN_PRINCIPLES.md](DESIGN_PRINCIPLES.md) and [asset-ledger.csv](asset-ledger.csv).

## 2. Cross-platform application

The visual language and semantic tokens apply to:
- GLAFIRA Android
- GLAFIRA iOS
- GLAFIRA Desktop (Windows user application)
- GLAFIRA Mother Console / Windows Agent surfaces where GLAFIRA identity is presented

The visual language is shared; platform widgets and interaction patterns are not required to be identical. Use platform-appropriate accessibility, focus, navigation, lifecycle and control conventions. Android's selected UI baseline is Kotlin + Jetpack Compose. The iOS UI implementation strategy remains open: shared UI and native UI approaches may be evaluated against the repository layout, accessibility, performance and maintainability requirements before an owner decision. This document does not preselect either approach.

## 3. Semantic token source and current CI boundary

The canonical starter token file is [tokens.json](tokens.json). [tokens.schema.json](tokens.schema.json) documents the intended token structure, but the current CI does **not** validate tokens.json against that JSON Schema. The current structural validator checks valid JSON, required top-level sections and that accessibility.contrastPairs is an array. The contrast checker evaluates the literal foreground/background hex values for each pair that is present. It does not require the complete approved pair set, reject an empty pair list in the current workflow invocation, or bind fixture colors dynamically to palette token values.

Accordingly, these checks are limited validation, not full schema enforcement or proof that palette changes remain synchronized with contrast fixtures. Schema enforcement, required-pair enforcement, palette-to-fixture binding and regression tests for removed/changed pairs remain follow-up CI work and must be delivered in a separately scoped, owner-approved PR because they are outside this design task's allowed paths.

Key historical values:
- Brand green: #78B83A
- Action green: #3E6F20
- Canvas: #F3F6F0
- Panel: #FFFFFF
- Group header: #E8F1E4
- Flower highlights/mid/shadow: #DDF5AC / #83BF46 / #3E6F20
- Flower center: #FFF3C6

Brand identity colors and operational status colors are separate. The bright brand green is not an approved small-text foreground on white. Never communicate state by color alone. Dark-theme mappings, token compilation and platform-specific output bindings remain follow-up tasks.

## 4. Component contracts

The following component contracts are required before broad production UI rollout:
- StatusChip: semantic icon + label + state, never color alone.
- ApprovalCard: exact action, target, arguments, consequence and accessible confirmation.
- AgentCard: identity, role, provider/locality, readiness and current task.
- ModelBadge: local/cloud/offline provenance and model identity without exposing secrets.
- DiagnosticsPanel: privacy-safe health and resource signals with secrets/PII masked.
- TaskCard: durable task state, owner, progress and cancellation.
- QuotaMeter: measured usage and reset time only when authoritative.
- MemorySnippet: source, scope and privacy visibility.
- TraceRow: bounded, redacted event metadata.
- ErrorBanner and RecoveryBanner: distinct transient failure and persistent recovery-required states.

## 5. Status and locality semantics

Operational state families:
- Active / Ready
- Waiting / Attention
- Error / Danger
- Offline / Neutral
- Recovery Required
- Quota Exhausted

Locality must distinguish Local Model, Cloud Provider, Offline Mode and Syncing. A save/action control must not be visually conflated with a saved/completed outcome. Recovery Required remains visible until recovery is verified.

## 6. Accessibility and validation

Target WCAG 2.2 AA for applicable user-facing experiences, with native platform accessibility tests. Verify:
1. Contrast for text, controls, focus and semantic states in light and dark themes.
2. Screen-reader names, roles, order, actions and focus behavior.
3. Keyboard, switch and other assistive navigation.
4. Large text without clipping or loss of functionality.
5. Touch targets and reduced-motion behavior.
6. Narrow mobile widths, keyboard/insets, long text and localization.
7. Startup, frame stability, rendering performance and package size on target devices.

Do not claim WCAG compliance or full redesign completion without platform-specific evidence. The current PR establishes identity and tokens, not a completed redesign of every screen.

## 7. Asset provenance and ownership

Every asset must be recorded in asset-ledger.csv with source, exact revision, ownership/permission basis, attribution, modifications, permitted use and target platforms. The project owner has confirmed ownership of the original GLAFIRA flower source and authorized its preservation, modification and use across GLAFIRA platforms. The historical source commit and derived SVG are recorded separately. This owner authorization concerns the GLAFIRA source and does not grant rights to third-party ICQ wordmarks, artwork or other proprietary materials. Separate legal and trademark review remains pending; owner authorization is not a substitute for that review.

Fonts and icon packages remain candidates until exact upstream package, version, asset-level terms and transitive licenses are verified. Do not add dependencies solely because they appear in this design document.

## 8. Implementation boundaries

- Android: Kotlin + Jetpack Compose, with native Android lifecycle and accessibility.
- iOS: the UI framework is deliberately undecided; evaluate shared and native approaches while preserving native accessibility and platform interaction behavior.
- Windows Desktop and Mother Console: platform-appropriate native controls and accessibility; keep end-user and administrative application identities separate.
- Shared design tokens may be compiled into platform-specific outputs only after the generator, version and reproducible invocation are approved.

## 9. Remaining work and non-claims

This decision approves the visual direction, flower identity and initial semantic token values. It does not claim that all screens are implemented, that a dark theme is complete, that a token compiler is selected, that fonts/icons have passed license review, that legal/trademark review is complete, or that CI fully validates the token schema and palette-bound contrast pairs. Detailed per-screen design, platform screenshots, dark-theme contrast, component QA, legal review and the CI hardening described above remain separately verifiable tasks.
