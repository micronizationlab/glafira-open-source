# ADR-0017: Stage 1 Fast and Full CI

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related workstreams/issues:** Stage 1 Android, Windows Core Lite, Tauri; `docs/specs/ci-strategy-stage1.md`

## Context and requirements

Stage 1 P0 architecture work and contracts remain active. Running every expensive Windows packaging, process/lifecycle, lock-generation, formatting, and frontend typecheck step on every PR creates long feedback cycles and consumes development time without improving every small change's risk profile. APK/Core Lite/Tauri buildability and Core Lite unit correctness must remain protected on every PR.

## Decision

Adopt a two-lane CI model:
- Fast CI on every PR: Android debug APK, Core Lite wheel + unit tests, frontend asset build + Tauri native compile. These build/test checks block.
- Full CI on push to `main` and when `full-ci` is applied to a PR: existing complete Android and Windows Core Lite/Tauri workflows, including strict packaging and lifecycle validation.
- Rust formatting, frontend typecheck, and lifecycle checks are soft in the fast lane and strict in Full CI.
- Existing policy, DCO, security, and contract checks remain independent and are not weakened.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Keep all expensive checks on every PR | Maximum pre-merge coverage | Long feedback, low throughput while P0/contracts are changing | Existing Android and Windows workflow scope |
| Two-lane Fast/Full CI (selected) | Fast signal on every PR; full validation remains available | Some regressions may be found only by labelled or post-merge Full CI | Existing workflows can be called as reusable workflows |
| Disable heavy checks entirely | Lowest CI cost | Unacceptable packaging, process and integration risk | Rejected by Stage 1 build requirements |
| Defer CI changes | No migration cost | Current feedback bottleneck remains | Current PR duration reports |

## Component and license evidence

- Upstream repository: GitHub Actions workflows already present in this repository.
- Exact versions/revisions: pinned action SHAs are retained from the current workflows; no new runtime dependencies are introduced.
- Direct/transitive licenses: no new application dependencies.
- Maintenance/security review: workflow permissions remain read-only; no new secrets or external services.
- Platform support: Ubuntu 24.04 Android runner; Windows 2025 Core Lite/Tauri runner.

## Consequences

### Positive
- Build and Core Lite unit regressions remain visible on every PR.
- Expensive frozen executable and installer packaging move to deliberate Full CI runs.
- Parallel implementation can proceed without waiting for Full CI.

### Negative / trade-offs
- Some packaging, formatting, type, and lifecycle regressions may be detected later than the Fast CI result.
- Warm-cache 2–5 minute duration is a target, not guaranteed on cold runners.

### Security and privacy
- No security, contract, DCO, owner-approval, or production-infrastructure gate is relaxed.
- Full CI is not a substitute for security review or owner approval.

### Accessibility and platform behavior
- Android APK and Windows Tauri/Core Lite compile remain per-PR blocking signals.

### Performance, resource use, and cost
- Fast lane uses caches and avoids lock regeneration, frozen executable packaging, and NSIS/MSI bundling.
- Full lane retains exhaustive platform validation.

## Validation and acceptance criteria

- Every PR triggers Fast CI.
- Fast CI fails on Android APK, Core Lite wheel/unit test, frontend asset build, or Tauri native compile failure.
- Fast CI reports fmt, typecheck, and lifecycle outcomes without failing the overall result.
- Full CI runs only on `main` push or `full-ci` label event.
- Full CI passes strict formatting, typecheck, lifecycle and installer packaging.
- Existing policy, DCO, security, and contract checks remain active.

## Migration and exit strategy

After Authority Model, Offline Sync, Security/device trust, and Model Router P0 work is closed and contracts are owner-accepted as stable, measure CI reliability and restore strict per-PR gates. Revert by restoring the former PR triggers and removing soft-failure behavior only after a reviewed replacement workflow is in place.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
- Conditions: Keep the Fast CI blocking checks and all security/contract approval gates.
