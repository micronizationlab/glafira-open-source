# Tauri community plugin catalogue — research only

**Date:** 2026-12-18  
**Disposition:** do not acquire source archives.

The 55-entry / 49-repository community catalogue remains a discovery inventory only. The current Mother Desktop application declares and registers only the official Tauri updater, store and window-state plugins. No community plugin is part of the current production dependency graph.

The broad source-acquisition workflow has therefore been reduced to secret-free pull-request validation. It no longer has:
- a post-merge `pull_request_target` trigger;
- a main-push or manual-dispatch acquisition trigger;
- an acquisition job;
- access to the approved proxy secret;
- an artifact publication step.

The existing parser and archive-safety unit tests remain runnable without downloading or executing any candidate source.

A community plugin may be reconsidered only after a concrete accepted GLAFIRA function requires it, the exact version and platform support are established, and a separate reuse-first task selects that specific package. The former all-55 acquisition workflow is not an authorized source input.

The official current-runtime plugin source cache is handled separately and is limited to updater 2.14.1, store 2.5.1, window-state 2.5.1 and the updater JavaScript wrapper 2.14.1. This research catalogue does not overlap with that selected acquisition.
