# Master Architecture Proposal

**Status: conceptual draft; no component or technology is approved.**

## Logical layers
1. **Clients:** Android, Windows Desktop Hub, Windows Agent and iOS.
2. **Access and integration:** authenticated APIs, event transport, MCP/tool adapters and external connectors.
3. **Application services:** tasks/workflows, memory/knowledge, identity/permissions, backup and observability.
4. **AI coordination:** orchestration, agent lifecycle, context handling, decision verification and model routing.
5. **Execution providers:** local runtimes, remote model APIs, tools and isolated workers.
6. **Persistence and operations:** databases, file storage, backups, logs, metrics, packaging and updates.

This is a logical separation, not a prescribed deployment topology. Small installations may combine services; larger installations may separate them.

## Boundary rules
- Define contracts before coupling implementations.
- Keep provider-specific behavior inside adapters.
- Separate authorization policy from model-generated suggestions.
- Check permissions at the point of tool execution.
- Treat external inputs, retrieved documents and model output as untrusted.
- Audit security-sensitive actions.
- Make export, backup and restore independent of one vendor.
- Version APIs and data formats; document migrations.
- Treat protocol adoption (including MCP) as independent from authorization and sandboxing.
- Keep secrets and encryption keys out of model context, logs and data-store payloads.

## High-level request flow
Client → identity/authorization → task service → orchestration/context → policy-checked model/tool routing → execution → validation → persistence/audit → response.

A model cannot grant itself permissions. Sensitive actions require deterministic policy checks and, where configured, explicit user approval. Approval must bind to the exact action, arguments and target resources.

## Deployment profiles to investigate
Single-device/local-only; personal multi-device LAN; self-hosted remote access; hybrid local/cloud providers. Cloud inference, telemetry and remote integrations remain opt-in and require explicit data-handling rules.

## Platform and resource gates
- Benchmark model/runtime choices on the weakest supported device, including RAM, context/KV cache, thermals, battery and OOM behavior.
- Validate iOS accessibility requirements (VoiceOver, Dynamic Type and semantic navigation) before selecting a shared UI framework.
- Define a platform-neutral backup/sync contract before selecting platform-specific implementations; do not assume continuous iOS background sync.
- Evaluate mobile storage encryption at the application/OS layer; databases must not receive encryption keys.

## Architecture decisions
Record alternatives, evidence, constraints, consequences, migration path, exact versions/licenses and review date for every material choice. Owner decisions are explicit and separate by block. The research update and decision log are linked from README.

## Separation from GLAFIRA AI HUB
No existing code, dependencies or design decisions are inherited automatically. Reuse requires independent provenance, license, security, fitness and maintenance review.


## Design foundation (WS09.05)

The design system is a platform-independent contract and must be defined before final UI-framework selection. It covers brand identity, principles, semantic tokens, reusable component contracts, platform adaptations, accessibility and QA. Brand colors must not encode operational success; every state needs icon + text + semantic token. Owner-controlled approval/revoke/pause/restore actions and local/cloud/offline/quota/recovery states must remain explicit. Mobile layouts target approximately 360dp width and scale to multi-pane desktop.

Accessibility is a framework-selection gate: validate VoiceOver, Dynamic Type and semantic navigation on iOS. A shared Compose Multiplatform UI is conditional on passing this spike; otherwise evaluate native SwiftUI with shared KMP domain logic. Keep Flutter and Tauri as alternatives subject to platform-specific evidence. Maintain asset provenance for icons, fonts, illustrations and identity marks. No candidate stack or asset is approved by this design proposal.


## Design system and shared client logic — detailed constraints (WS09.05/09.06)

The "Quiet Owner Console" is a research-stage visual direction, not an approved brand decision. Separate identity colors from semantic status colors; the proposed brand green (#78B83A) and success green (#238343) require contrast validation and owner review. State must be communicated by icon + text + semantic token. Local/cloud/offline/syncing, quota and persistent recovery states must remain explicit.

UI diagnostics redact PII and secrets by default. Debug unlock may expose additional authorized diagnostics but must never disable secret redaction. Sensitive approvals bind to the exact action, arguments and resources. Hold-to-confirm is not the only permitted confirmation mechanism; accessible alternatives are required. Recovery-required state remains visible until resolution is verified.

WS09.06 shared client logic may own platform-neutral domain models, use cases, typed network contracts, state/events, locality metadata, approval presentation models, platform capability interfaces and generated design-token bindings. It does not own authoritative authorization policy, secrets, or platform-specific accessibility behavior. Presentation state is never a security boundary.

KMP + CMP remains a conditional candidate. Validate iOS VoiceOver, Dynamic Type, semantics, focus, nested scrolling, modal behavior, contrast, reduced motion, performance and package size. If CMP fails agreed criteria, evaluate native SwiftUI for iOS with KMP shared logic. WCAG 2.2 AA is a target complemented by native platform tests; one spike cannot establish full application compliance.
