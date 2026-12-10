# 09. Client Applications & UI

**Status: draft; cross-platform technology choice is open.** Owns user-facing clients, desktop agent, design system and shared client logic.

## Packages
09.01 Android — interface, background work, permissions, local model/memory integration.
09.02 Windows Desktop Hub — main UI, agent/device management, diagnostics, settings.
09.03 Windows Agent — system tasks, file access, background processes, sandbox/permissions.
09.04 iOS — interface, platform integrations, sync and platform restrictions.
09.05 Design system — components, themes, adaptive layouts and accessibility.
09.06 Shared client logic — domain models, network layer, state management and platform abstraction.

## Candidate research
[Kotlin](https://github.com/JetBrains/kotlin), [Compose Multiplatform](https://github.com/JetBrains/compose-multiplatform), [Flutter](https://github.com/flutter/flutter), [Tauri](https://github.com/tauri-apps/tauri).

Compare native platform capabilities, accessibility, packaging, UI fidelity, background execution, binary size, performance and maintenance.


## Five-product application boundaries

WS09 represents distinct applications/runtimes, not one combined desktop/agent product:

- **09.01 Android and 09.04 iOS:** GLAFIRA Mobile platform deliverables.
- **09.02 Windows Desktop Hub:** GLAFIRA Desktop end-user app; not an admin console.
- **09.07 Mother Console:** separate privileged Windows administration app with its own identity, admin API, installer and update channel.
- **09.08 GLAFIRA Agent:** separately installable node runtime for approved Windows/Linux/server targets; headless by default and governed by signed task manifests and local policy.
- **GLAFIRA Mother:** server platform owned by server/application work packages, not a WS09 Windows client.

Canonical interactions and boundaries: [Product Topology](../architecture/PRODUCT_TOPOLOGY.md). Agent security and lifecycle acceptance: [Agent Security and Lifecycle](../architecture/AGENT_SECURITY_LIFECYCLE.md).
