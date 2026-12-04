# GLAFIRA design principles

## 1. Approved visual language

- Light-gray canvas, white cards and panels.
- ICQ 2003-inspired friendliness and compact visual rhythm.
- Restrained Apple/macOS gloss; gloss is subtle, not heavy glass blur.
- Green five-petal GLAFIRA flower is the canonical identity mark.
- Minimal, consistent iconography and clear grouping.
- Card/control shape roles follow the semantic token set.

Do not introduce Windows XP styling, blue-violet brand identity, heavy glassmorphism, ornamental gradients or decorative animation.

## 2. Hierarchy and density

- Information first; decoration second.
- Keep primary actions, current project/agent/module and operational state easy to scan.
- Use consistent spacing and semantic component roles rather than one-off pixel values.
- Support narrow mobile widths before expanding to multi-pane desktop layouts.
- Preserve content readability with long text, keyboard/insets, large text and localization.

## 3. State and status

Never communicate state by color alone. Every status must include a semantic icon, a readable text label and its semantic token; all three reinforce the same state, and neither color nor icon replaces the readable label. Keep brand identity colors separate from success, warning, danger, information and offline states. Distinguish action affordances from confirmed outcomes.

## 4. Owner authority and safety

- Sensitive operations show exact target, scope and consequence.
- Approval controls are explicit, accessible and bound to the action being approved.
- UI state is not a security boundary; Core policy remains authoritative.
- Local, remote, offline and synchronizing states remain visible.
- Diagnostics mask personal data and secrets by default.

## 5. Platform implementations

The semantic design language is shared across Android, iOS, Windows Desktop and Windows Agent. Each platform uses its native accessibility, navigation, focus, lifecycle and control conventions. Shared tokens do not require identical widgets or platform code. No production UI framework is selected for Android or iOS. Jetpack Compose appears only in the archived historical logo source and is not an approved production toolkit. Any framework choice requires the evaluation evidence and owner-approved ADR in the framework evaluation plan.

## 6. Accessibility

Target WCAG 2.2 AA for applicable user-facing experiences, with native platform accessibility tests. Verify contrast, focus visibility, screen-reader labels/order, keyboard and switch access, touch targets, large text and reduced motion. Do not claim compliance until the relevant platform-specific test evidence exists.

## 7. Validation still required

Dark-theme mappings, full component specifications, per-screen measurements, icon/font package versions, asset-level license review and screenshot-based platform review remain separate follow-up work. The initial approved direction does not imply that every screen has already been redesigned.
