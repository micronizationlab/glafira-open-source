# Desktop owner console — Porcelain specification v0.1

**Status:** documentation/design specification only. Not a production UI implementation or architecture approval.

## Visual language

- Dense, tactile porcelain: cool white ceramic, subtle glaze, restrained shadows and fine seams.
- One consistent light source from the upper-left; highlights and shadows must agree across the surface.
- Active controls are convex, glossy and clearly actionable; inactive surfaces are flatter.
- Labels and engraved text are visually recessed, but maintain readable contrast.
- ICQ2003 information density with modern iOS softness and spacing.
- No glassmorphism. No `backdrop-filter` blur on primary surfaces.
- No decorative treatment may imitate a security badge, trusted-device seal or authority indicator.

## Application frame

**Window:** “Mother Desktop”. Use a stable desktop window with a compact title bar, persistent navigation and a content workspace. Avoid modal-first navigation.

**Sidebar**
- Workspace: Overview, Tasks, Memory.
- Control: Bridge, Models, Agents, Diagnostics, Settings.
- Keep section labels quiet and navigation labels explicit.
- Active item receives a restrained raised porcelain treatment and a visible focus state.

**Content region**
- Page title and short explanatory subtitle.
- Primary work surface with cards, tables and task lists.
- Contextual inspector at the right where space permits; collapse it on narrow windows.
- Avoid hidden state changes from hover alone.

## Screens and information architecture

| Screen | Primary content | Boundary |
|---|---|---|
| Overview | Owner card, service status, task queue summary, device freshness, recent safe events | Read-only status projection |
| Tasks | Task queue, status, owner-approved action, progress, durable receipt | Mother Core owns operation lifecycle |
| Memory | Owner memory overview, safe metadata, explicit view/edit affordances | Owner-controlled; no private content in diagnostics |
| Bridge | Bridge connection, enrolled devices, safe session state, transport health | Transport only; device/session authority remains Mother Core |
| Models | Model Router, configured adapters, availability and consent state | Model output is untrusted; no provider authority |
| Agents | Agent list, assigned scope, task status and permission boundary | Agent cannot grant itself authority |
| Diagnostics | Local health, bounded event summaries, redaction status and export consent | Local-first; no payload or secret display |
| Settings | Owner-controlled preferences and explicit policy controls | Never imply that UI preference changes server policy unless Core confirms |

## Reusable components

### Owner card
Show owner label, safe account status and current server connection. Do not expose recovery material, credentials or private identifiers. Use “Owner-controlled” as a boundary label, not as a badge implying successful authentication.

### Task queue
Columns: task, source, status, progress, updated. Keep payloads and prompts out of row previews. Distinguish queued, running, awaiting owner confirmation, completed with durable receipt, failed and cancelled. Pending transport is not completion.

### Model Router
Show selected local model/provider, availability, capability summary and egress/consent state. “No provider connected” is a valid empty state. Never silently switch to a cloud provider.

### Bridge and devices
Show device display name, safe status, last verified freshness and session state. Pairing requires explicit owner confirmation. Transport connectivity does not imply device trust or permission.

### Owner memory
Show memory categories and safe metadata. Private memory content is displayed only in an owner-authorized view. No memory content in diagnostics, export previews, prompts or telemetry by default.

### Diagnostics inspector
Show safe event identifiers, timestamps as supplied by trusted sources, status and redaction outcome. Never expose secrets, raw payloads, prompts, model outputs or owner memory.

## Component states

- **Status chips:** text + icon/shape; never color alone. Distinguish active, pending, stale, blocked, failed and unknown.
- **Buttons:** clear verb labels; primary raised lacquer; secondary recessed; destructive actions separated and explicitly confirmed.
- **Progress:** label plus determinate value when known; indeterminate only when genuinely unknown. Never invent a percentage.
- **Tables/lists:** stable columns, readable density, keyboard navigation, empty/loading/error states.
- **Empty:** explain what is absent and the safe next step; no fake sample data.
- **Loading:** preserve layout; announce status accessibly; do not imply success.
- **Error:** short message, safe recovery guidance and retry only when contract permits.
- **Disabled:** show why an action is unavailable; do not use disabled styling as the only explanation.
- **Focus-visible:** strong, persistent outline with adequate contrast.
- **Hover/active:** subtle lift/press only; never hide essential affordances behind hover.
- **Reduced motion:** respect OS preference and preserve state comprehension without animation.

## Persistent privacy note

“Local-first logs. Redaction before export. Consent-gated telemetry.”

Place this near Diagnostics and export controls, not as a dismissible toast.

## Required authority copy

- “Mother Core authority”
- “Core Lite: dev/test harness”
- “Transport only”
- “Owner-controlled”

Do not describe Core Lite as task-state authority or production fallback. Do not imply that Desktop, renderer, Bridge, Model Router, agents or local cache can accept shared state independently of Mother Core.

## Accessibility and responsive behavior

- Keyboard access to every navigation item and action; logical focus order.
- Visible focus indicators; no focus traps except standard accessible modal behavior.
- Text and icon labels for all statuses; support scaling and high contrast.
- Minimum 44×44 CSS px desktop targets, with larger targets where touch input is expected.
- Reduced-motion support; no flashing or continuous decorative animation.
- At narrow widths, collapse inspector before truncating primary action labels.

## Change boundary

No application code, production UI, runtime dependency, lockfile, CI/workflow, ADR status, BLOCK_REGISTRY status or architecture mechanism is changed. Mother Core remains sole authority; Core Lite remains dev/test harness only; Bridge remains transport only.