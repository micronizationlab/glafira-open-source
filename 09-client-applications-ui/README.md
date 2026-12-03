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
