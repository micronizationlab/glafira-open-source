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
- GLAFIRA Mother Console (separate privileged Windows administration application)
- GLAFIRA Agent (installable node runtime on approved targets; its existing configuration, health and task-status surfaces use the same readable status language whether exposed through a GUI, CLI or service interface)

The Agent design boundary covers only existing configuration and status surfaces. It does not require a graphical interface or approve additional deployment targets.

The visual language is shared; platform widgets and interaction patterns are not required to be identical. Use platform-appropriate accessibility, focus, navigation, lifecycle and control conventions. **Android production UI foundation is already selected by ADR-0022: Jetpack Compose UI and Material 3.** Do not reopen this accepted foundation through the generic framework evaluation language below. iOS remains undecided and requires its own evidence-backed owner decision. Windows Desktop and Mother Console retain their separately selected Tauri/React application foundation.

## 3. Semantic token source and current CI boundary

The canonical starter token file is [tokens.json](tokens.json), with its contract in [tokens.schema.json](tokens.schema.json). The PR Gate runs `scripts/validate_design_tokens.py`, which validates all required nested token groups and token shapes against the repository's explicitly supported JSON Schema draft 2020-12 subset. Unsupported schema keywords and schema-valued `additionalProperties` fail closed. The validator requires the exact eleven approved contrast-pair names, rejects missing, extra or duplicate names, and binds each foreground/background fixture to its source palette token. Text and status pairs require at least 4.5:1; non-text focus-indicator pairs against the panel and canvas require at least 3:1.

The PR Gate separately runs `scripts/verify_wcag_contrast.py --require-pairs` and directly invokes `python tests/test_design_token_validation.py -v`; the regression suite covers empty/incomplete/duplicate pairs, stale palette fixtures, malformed required tokens, non-finite thresholds, trailing-newline HEX values and unsupported/malformed schema constraints. These are data-contract checks, not proof of WCAG compliance in a rendered product UI or a full implementation of every JSON Schema draft keyword.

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

- Android: Jetpack Compose UI and Material 3 are the selected foundation under ADR-0022. This document records the decision; it does not authorize new implementation, dependencies or scope expansion.
- iOS: the UI framework remains deliberately undecided; evaluate shared and native approaches while preserving native accessibility and platform interaction behavior.
- Windows Desktop and Mother Console: platform-appropriate native controls and accessibility; keep end-user and administrative application identities separate.
- Shared design tokens may be compiled into platform-specific outputs only after the generator, version and reproducible invocation are approved.

## 9. Remaining work and non-claims

This decision approves the visual direction, flower identity and initial semantic token values. It does not claim that all screens are implemented, that a dark theme is complete, that a token compiler is selected, that fonts/icons have passed license review, that legal/trademark review is complete, or that the supported JSON Schema subset represents a complete implementation of every JSON Schema draft 2020-12 keyword. CI now enforces the declared token contract, exact palette-bound contrast fixtures, calculated contrast thresholds and regression tests. Detailed per-screen design, platform screenshots, dark-theme contrast, component QA, legal review and native accessibility evidence remain separately verifiable tasks.


## 10. Platform decision reconciliation

ADR-0022 selects Jetpack Compose UI and Material 3 as the Android production UI foundation. This decision is distinct from the archived historical Compose Canvas flower source described in §1. The historical source is asset provenance, not the basis for the framework decision. Android is therefore not an open framework-selection item in this proposal. iOS framework selection remains undecided and requires a separate evidence-backed owner decision. The Tauri/React Windows Desktop foundation remains unchanged.
