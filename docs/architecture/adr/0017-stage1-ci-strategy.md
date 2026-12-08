# ADR-0017: Stage 1 Fast and Full CI

- **Status:** Proposed
- **Date:** 2026-12-08
- **Decision owner:** Repository owner
- **Related workstreams/issues:** Stage 1 Android, Windows Core Lite, Tauri; `docs/specs/ci-strategy-stage1.md`

## Context and requirements

Stage 1 P0 architecture work and contracts remain active. Running every expensive Windows packaging, process/lifecycle, formatting, and frontend typecheck step on every PR creates long feedback cycles. Android/Core Lite/Tauri buildability and Core Lite/Rust unit correctness must remain protected on every PR. Full packaging must be an enforceable pre-merge gate when explicitly requested.

## Decision

Adopt a two-lane CI model with a separate advisory workflow:

- Fast CI on every PR: Android debug APK plus AndroidTest dependency-target assembly, with Gradle dependency fingerprint verification; Core Lite hash-locked dependencies, wheel and unit tests; Desktop owner-auth/regression tests, frontend asset build, Tauri native compile, and non-lifecycle Rust unit tests. These checks block.
- Full CI on push to `main`, manual dispatch, and as a reusable workflow called by PR Gate when the PR has the `full-ci` label. For labeled PRs, Full CI starts after Fast CI succeeds, reuses the Gradle dependency cache populated by Fast CI, and the existing required `required-ci` check waits for Full CI success. Fast CI deliberately uses a clean Gradle user home and does not restore a dependency cache because Gradle's `--write-verification-metadata` output changes when artifacts are served from an existing cache. For labeled PRs, Full CI downloads the exact Gradle verification metadata and lockfiles uploaded by the successful Fast CI run, restores its own cache keyed by the committed dependency fingerprint, and builds without regenerating the reviewed baseline. For push to `main` and manual dispatch, Full CI skips its cache and performs clean metadata/lock generation followed by the same fingerprint check. The Full CI cache has no broad restore prefix. Label additions and removals are both PR Gate events; removal cancels the superseded gate and re-evaluates the current label set.
- Advisory `cargo fmt --check` and frontend typecheck run in a separate `soft-ci.yml` workflow outside the required-check dependency chain; typecheck still runs after a formatting failure when dependency installation succeeded.
- The packaged Core Lite lifecycle test runs with the frozen executable in Full CI and is blocking there.
- Desktop npm/Cargo lockfiles may be bootstrapped on clean runners, but the resulting dependency graphs must match the committed SHA-256 fingerprints in `apps/mother-desktop/dependency-locks.sha256`.
- Core Lite Python dependencies are installed from `requirements.lock` with `--require-hashes` and the verified build backend is reused with build isolation disabled.
- Existing policy, DCO, security, and contract checks remain independent and are not weakened.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Keep all expensive checks on every PR | Maximum pre-merge coverage | Long feedback and lower throughput while P0/contracts are changing | Existing Android and Windows workflow scope |
| Two-lane Fast/Full CI with separate advisory workflow (selected) | Fast blocking signal on every PR; requested full validation is merge-gated; optional signals cannot poison required CI | Some packaging checks run only when Full CI is requested | Existing workflows can be called as reusable workflows |
| Disable heavy checks entirely | Lowest CI cost | Unacceptable packaging, process and integration risk | Rejected by Stage 1 build requirements |
| Defer CI changes | No migration cost | Current feedback bottleneck remains | Current PR duration reports |

## Component and license evidence

- Upstream repository: GitHub Actions workflows already present in this repository.
- Exact versions/revisions: pinned action SHAs and toolchains are retained from the current workflows; no new runtime dependencies are introduced.
- Direct/transitive licenses: no new application dependencies.
- Maintenance/security review: workflow permissions remain read-only; no new secrets or external services.
- Platform support: Ubuntu 24.04 Android runner; Windows 2025 Core Lite/Tauri runner.

## Consequences

### Positive
- Android APK, Core Lite, Tauri compile, and Rust unit regressions remain visible and blocking on every PR.
- Optional formatting/typecheck signals are visible without sharing the required job timeout.
- A labeled Full CI run cannot be bypassed by a successful Fast CI result. Full CI is serialized after Fast CI to avoid concurrent duplicate Android dependency resolution.
- Dependency graphs are fingerprinted even when clean runners bootstrap lockfiles.

### Negative / trade-offs
- Frozen executable and installer packaging run only in Full CI or after integration to main.
- Advisory formatting/typecheck failures do not block merges.
- Warm-cache 2–5 minute duration remains a target, not guaranteed on cold runners.

### Security and privacy
- No security, contract, DCO, owner-approval, or production-infrastructure gate is relaxed.
- Full CI is not a substitute for security review or owner approval.

### Accessibility and platform behavior
- Android APK and Windows Tauri/Core Lite compile remain per-PR blocking signals.

### Performance, resource use, and cost
- Fast lane avoids frozen executable packaging and NSIS/MSI bundling.
- Full lane retains exhaustive platform validation.
- Advisory checks run separately and cannot consume the required Fast CI timeout budget.

## Validation and acceptance criteria

- Every PR triggers Fast CI and PR Gate.
- Fast CI fails on Android APK/dependency fingerprint, Core Lite hash/install/wheel/unit test, Desktop owner-auth test, Tauri frontend asset/native compile, Rust unit test, or Desktop dependency fingerprint failure.
- Advisory fmt/typecheck run outside `required-ci`.
- A PR with `full-ci` cannot pass `required-ci` until the Full CI reusable workflow succeeds.
- Adding or removing `full-ci` triggers a fresh PR Gate evaluation; removing it cancels the superseded gate run.
- Full CI starts only after Fast CI succeeds.
- Full CI supports push to main, manual dispatch, and workflow_call from PR Gate.
- Full CI passes strict formatting, typecheck, lifecycle, and installer packaging.
- Existing policy, DCO, security, and contract checks remain active.

## Migration and exit strategy

After Authority Model, Offline Sync, Security/device trust, and Model Router P0 work is closed and contracts are owner-accepted as stable, measure CI reliability and restore strict per-PR formatting/typecheck gates. Revert only after a reviewed replacement workflow is in place.

## Approval

- Owner decision: Proposed for review.
- Decision date: 2026-12-08.
- Conditions: Keep all Fast CI blocking checks, the labeled Full CI merge gate, and all security/contract approval gates.
