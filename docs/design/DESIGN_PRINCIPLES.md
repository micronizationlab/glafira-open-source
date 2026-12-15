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

The semantic design language is shared across Android, iOS, Windows Desktop and Windows Agent. Each platform uses its native accessibility, navigation, focus, lifecycle and control conventions. Shared tokens do not require identical widgets or platform code. **Android's UI foundation is selected by ADR-0022: Jetpack Compose UI with Material 3.** This is the approved Android foundation, not merely an archived logo-source reference. iOS framework selection remains undecided and subject to a separate evidence-backed owner decision. Windows Desktop continues on its separately selected Tauri/React foundation.

## 6. Accessibility

Target WCAG 2.2 AA for applicable user-facing experiences, with native platform accessibility tests. Verify contrast, focus visibility, screen-reader labels/order, keyboard and switch access, touch targets, large text and reduced motion. Do not claim compliance until the relevant platform-specific test evidence exists.

## 7. Validation still required

Dark-theme mappings, full component specifications, per-screen measurements, icon/font package versions, asset-level license review and screenshot-based platform review remain separate follow-up work. The initial approved direction does not imply that every screen has already been redesigned.


## 8. Personal/test semantic palette profile

The following profile is limited to the owner's personal/test interface. It does not replace the canonical light-theme starter palette for public-facing GLAFIRA products.

> Чёрный текст не используется. Текст — семантический: зелёный (успех), серый (нейтрально), алый (ошибка). Фон — стальной.

- `color.text.success` — `#2E7D32`: approved/success text.
- `color.text.muted` — `#9E9E9E`: inactive/neutral text.
- `color.text.error` — `#D32F2F`: error/alert text.
- `color.background.steel` — `#607D8B`: steel background.
- “Red Alert” may be cited as a palette mood/reference only; this is not a requirement to reproduce another product's interface, marks or assets.
- Do not use black text in this personal/test profile. Use semantic text roles rather than arbitrary color values. State must still be conveyed with readable labels and icons, not color alone.
- The specified foreground colors against the specified steel background do not meet WCAG AA contrast. This profile is recorded as a fixed visual direction only; it must not be represented as accessibility-validated or used as a public-facing accessible theme until contrast is separately resolved by the owner.

This profile is a design-token/documentation record only. It does not authorize runtime token emission, component styling, platform implementation or public rollout.

## 9. Accessibility and validation note

The canonical starter palette and its existing contrast fixtures remain unchanged. The personal/test profile's fixed color combinations are intentionally documented separately and are not included in the existing WCAG contrast-pair pass.


## 10. Platform decision traceability

- Android production UI foundation is selected by ADR-0022: Jetpack Compose UI and Material 3. This is an existing owner-approved decision and must not be described as undecided or merely historical.
- The archived Compose flower source is historical asset provenance; it does not downgrade or replace the separate ADR-0022 production UI foundation decision.
- iOS framework selection remains undecided. Windows Desktop retains its separately selected Tauri/React foundation.
- This documentation correction records existing decisions only; it does not authorize implementation, dependency changes or framework expansion.
