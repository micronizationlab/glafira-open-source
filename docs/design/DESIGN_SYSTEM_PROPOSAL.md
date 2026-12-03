# GLAFIRA Visual Design System & UI Architecture Strategy

**Workstreams:** WS09 — Client Applications & UI  
**Packages:** 09.05 Design System; 09.06 Shared Client Logic  
**Date:** 2026-12-04  
**Status:** Research-stage proposal for independent audit. NOT accepted. NOT an implementation baseline.

This document records a proposed visual language and validation strategy. It does not approve a brand identity, color palette, framework, asset, dependency, or project license.

## 1. Design philosophy: Quiet Owner Console

GLAFIRA is proposed as an owner-operated command console for autonomous agents, rather than a generic consumer chatbot.

- Information first; decoration second.
- Avoid heavy glassmorphism and ornamental gradients where they reduce readability or increase rendering cost.
- Use a high-contrast text hierarchy and a consistent 4px spacing base as a hypothesis to validate.
- Use dense but breathable layouts and support approximately 360dp mobile widths before scaling to multi-pane desktop.
- Preserve clear owner authority and visible consequences for sensitive operations.

### Status and semantic language

Never communicate state by color alone. Use icon + text label + semantic token. Proposed state families:

- Active/Ready — positive operational state.
- Waiting/Attention — warning state.
- Error/Danger — failure state.
- Offline/Neutral — unavailable/disconnected state.
- Recovery Required — persistent, distinct recovery state, not a transient network error.
- Quota Exhausted — distinct limit state; show reset timing only when known.

Brand identity colors and operational status colors must be separate. The proposal suggests brand green `#78B83A` for identity/navigation accents and success green `#238343` for positive operational states. These exact values are unapproved and require contrast testing in light/dark themes. A Save button is an action affordance; a Saved confirmation is an outcome status. They must not be visually conflated.

Persistent locality indicators should distinguish Local Model, Cloud Provider, Offline Mode and Syncing. Sensitive operations (file access, external API calls, sending messages, destructive changes) require explicit owner approval with clear target, scope and consequence.

## 2. UI architecture candidates — no selection

| Priority | Candidate | Proposed role | Open questions |
|---|---|---|---|
| Primary hypothesis | Kotlin Multiplatform + Compose Multiplatform | Shared domain/client logic and potentially shared UI | iOS VoiceOver, Dynamic Type, semantics, focus behavior, packaging and performance |
| Alternative | Flutter | Cross-platform UI | Native integration, accessibility, binary size, plugin license fragmentation |
| Desktop/admin alternative | Tauri v2 + React/Radix | Windows desktop or web/admin surface | Separate web UI stack, integration boundary with KMP, exact plugin and dependency licenses |

CMP is only a baseline hypothesis, conditional on passing the iOS accessibility spike. If it fails the required bar, evaluate native SwiftUI for iOS while sharing domain logic through KMP. Tauri is not presumed to be the mobile strategy.

## 3. Component, icon, typography and token candidates

- Base components: Material 3 for CMP; native SwiftUI/Cupertino patterns if iOS UI is native.
- Charts: Vico (Kotlin), fl_chart (Flutter), Recharts or Chart.js (web).
- Tables: TanStack Table for web; native lazy lists/grids where appropriate.
- Icons: choose one consistent family; Lucide is the primary candidate, Tabler and Phosphor are alternatives. Apple SF Symbols are platform-native and must not be treated as a cross-platform bundled asset.
- UI font: Inter; diagnostics/monospace: JetBrains Mono; Roboto is a possible Android fallback.
- Token compilation: Style Dictionary with a platform-neutral JSON source producing Kotlin, Swift and CSS outputs.

Every exact upstream repository, version, transitive dependency and license must be verified. The stated MIT/Apache/ISC/BSD/OFL labels are research claims, not a completed license audit. Font and icon licensing does not automatically grant rights to a derived logo or flower mark.

## 4. Required design artifacts (proposed)

Before production UI implementation, create and review:

- `docs/design/BRAND.md`: identity, logo/flower usage, palette and prohibited patterns.
- `docs/design/DESIGN_PRINCIPLES.md`: information hierarchy, status clarity, owner authority and locality transparency.
- `docs/design/tokens/*.json`: source tokens for color, typography, spacing, radius and motion.
- `docs/design/components/*.md`: component contracts for StatusChip, ApprovalCard, AgentCard, ModelBadge and DiagnosticsPanel; extend with TaskCard, QuotaMeter, MemorySnippet, TraceRow, ErrorBanner and RecoveryBanner.
- `docs/design/accessibility/WCAG_CONTRACT.md`: WCAG 2.2 AA target, contrast, focus, screen-reader labels and platform-specific criteria.
- `docs/design/ASSET_LEDGER.csv`: source URL, exact version, license, attribution, permitted use and target platforms for each asset.
- `docs/design/qa/`: design review checklist, test plan and evidence.

The initial token appendix below is illustrative only. It is not yet the source of truth and must not be shipped without contrast, dark-theme and semantic-state review.

## 5. Accessibility Spike — proposed validation gate

The proposal estimates a two-day spike; that duration is an estimate, not a committed schedule or evidence of feasibility.

Implement one representative Agent Task Approval screen in CMP on iOS, with:
- nested scrollable content;
- dynamic status chips;
- an approval modal with logical focus entry/exit and dismissal;
- light/dark mode;
- VoiceOver enabled;
- large Dynamic Type sizes.

Compare CMP behavior with a native SwiftUI reference where practical.

Record reproducible evidence for:
1. VoiceOver order, labels, roles, actions and focus behavior.
2. Dynamic Type at XXL/accessibility sizes without clipped or inaccessible content.
3. Keyboard/switch/focus navigation where applicable.
4. Reduced motion and animation stability.
5. Contrast, touch target size and non-color state identification.
6. Frame stability, startup/performance and final IPA/APK size.

WCAG 2.2 AA is a target contract, but native iOS/Android accessibility APIs and assistive-technology behavior require platform-specific tests; do not claim WCAG compliance from a single screen spike alone.

Decision proposal: if CMP meets the agreed accessibility and usability acceptance criteria, retain it as a candidate shared UI. If it fails, use KMP for shared domain/client logic and evaluate native SwiftUI for iOS. No outcome is presumed.

## 6. Security and privacy requirements in the UI

- Diagnostic panels mask PII and secrets by default. Debug mode may expose additional permitted diagnostics only after explicit owner unlock, but must never disable secret redaction or reveal credentials.
- Approval prompts bind to the exact action, arguments, target resources and consequences; generic “allow agent” approvals are insufficient for sensitive operations.
- Irreversible actions require deliberate confirmation. Hold-to-confirm may be considered, but must never be the only accessible confirmation method; provide screen-reader, keyboard and motor-accessible alternatives.
- Recovery Required remains persistently visible until the recovery condition is resolved and verified.
- Local/cloud/offline/sync state must remain explicit during model routing and data transfer.

## 7. Shared client logic (09.06)

The shared layer should be defined by contracts, not by assuming one UI toolkit. Candidate responsibilities:
- platform-neutral domain models and use cases;
- typed API/network client and serialization contracts;
- state and event models with predictable lifecycle;
- provider/session and locality metadata surfaced to UI;
- permission/approval request models (policy enforcement remains in the authoritative core, not in presentation code);
- platform interfaces for secure storage, notifications, files, background execution and accessibility-specific presentation;
- generated design-token bindings for Kotlin/Swift/CSS, if Style Dictionary is selected.

Do not put platform-specific UI widgets, OS permissions, secret material or authoritative security decisions into the shared presentation state. UI state is not a security boundary. Shared code must not silently downgrade native accessibility or platform security capabilities.

## 8. Asset provenance and license policy

Maintain a provenance ledger for every font, icon, illustration and identity asset. Record source, exact version, license text, attribution requirements, allowed use, modifications and platforms. Candidate license families (MIT, Apache-2.0, ISC, BSD-3-Clause, SIL OFL and CC0) are initial screening categories only. Confirm the exact package and asset-level terms, and review logo/flower mark provenance and trademark/derivative-work issues independently.

## Appendix A. Illustrative starter token fragment

```json
{
  "color": {
    "brand": {
      "primary": { "value": "#78B83A", "type": "color" },
      "action": { "value": "#3E6F20", "type": "color" }
    },
    "status": {
      "success": { "value": "#238343", "type": "color" },
      "warning": { "value": "#A96708", "type": "color" },
      "danger": { "value": "#B4232C", "type": "color" },
      "neutral": { "value": "#66736A", "type": "color" }
    },
    "surface": {
      "canvas": { "value": "#F3F6F0", "type": "color" },
      "panel": { "value": "#FFFFFF", "type": "color" }
    }
  },
  "typography": {
    "ui-font": { "value": "Inter", "type": "fontFamily" },
    "mono-font": { "value": "JetBrains Mono", "type": "fontFamily" }
  },
  "spacing": {
    "unit": { "value": "4px", "type": "dimension" }
  }
}
```

This fragment is incomplete by design: dark-theme values, contrast pairs, semantic state metadata, typography scales, radius, motion, component tokens and platform mappings still require review. It must not be treated as a complete token system.

## 9. Decision status

This proposal refines WBS 09.05 and 09.06. It does not approve Quiet Owner Console as the final brand direction, the palette, CMP, Flutter, Tauri, any asset, or any dependency. Owner decisions remain pending.
