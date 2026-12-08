# Stage 1 CI Strategy

**Status:** Proposed for Stage 1  
**Scope:** Android + Windows Desktop (Tauri) + Python Core Lite. Mother Core server deployment is Stage 2 and is out of scope.

## Goals

Keep every pull request protected by a short, deterministic integration signal while moving expensive packaging and exhaustive validation to explicit full runs. The target for Fast CI is 2–5 minutes with warm caches; this is a target, not a wall-clock guarantee on cold GitHub-hosted runners.

## Fast CI — every pull request

Workflow: `.github/workflows/fast-ci.yml`, invoked by `.github/workflows/pr-gate.yml` for every PR. The PR Gate's existing required check is an aggregate that waits for both policy checks and Fast CI, so the current branch-protection context `required-ci` remains intact.

Blocking checks:
- Android debug APK build and artifact existence.
- Core Lite wheel build.
- Core Lite unit tests (`unittest discover -s tests`).
- Tauri frontend asset build and native Rust application compilation.

Soft checks (visible, but do not fail the Fast CI result):
- `cargo fmt --check`.
- Frontend `npm run typecheck`.
- Rust/Core Lite lifecycle test suite when the packaged runtime is not available in the fast lane.

The fast lane does not rebuild the frozen Windows executable or NSIS/MSI installers. It compiles the Tauri Rust application and builds the Vite frontend separately; the Full CI lane remains responsible for the packaged executable and installers. It does not regenerate dependency lockfiles or dependency-verification metadata.

## Full CI — opt-in and main integration

Workflow: `.github/workflows/full-ci.yml`.

Triggers:
- Push to `main`.
- Applying the `full-ci` label to a pull request. The workflow runs once for the label event; it does not run on every subsequent PR push.

Full CI calls the existing Android and Windows workflows. It includes hash-locked dependency installation, Android lock/verification checks, Core Lite unit/process tests, compile checks, wheel and frozen executable packaging, strict Rust formatting, frontend typecheck, frontend tests, packaged lifecycle tests, and the Windows Tauri NSIS/MSI installer build.

All checks in the full lane are blocking for that full run. Before merging a PR that carries the `full-ci` label, wait for its Full CI result and resolve failures. A Full CI run caused by a push to `main` is post-merge regression evidence; it cannot retroactively gate the merge that caused the push.

## Merge policy and checks that remain strict

1. Fast CI is the Stage 1 per-PR build/test baseline.
2. Existing policy checks in PR Gate, DCO, security, and contract validation workflows remain active and are not weakened by this strategy.
3. Never use a soft check to excuse a failed APK/Core Lite/Tauri compile or Core Lite unit test.
4. Security, device trust, backup-key, owner identity, breaking contract, token-ledger, payment, VPN-entitlement, and production-infrastructure changes retain their existing owner-approval gates.
5. A failed security or contract validation is not a formatting/lint warning and must not be converted into a soft result.
6. Do not enable GitHub Auto-merge for security, contracts, or production infrastructure.

## Draft PR and label usage

- Use a Draft PR while implementation or review is incomplete. Draft state is not a substitute for passing Fast CI before marking the PR ready.
- Add `full-ci` only when the change needs full packaging, Windows process/lifecycle validation, dependency provenance validation, or broad regression evidence before merge.
- Do not add `full-ci` to every PR and do not repeatedly push label-triggered runs.
- To rerun after a later push, remove and reapply the label (or use the workflow's manual dispatch only for a deliberate diagnostic run).
- A Full CI failure is investigated and fixed; it is not bypassed by merging.

## When to restore strict checks for every PR

Review this strategy after all Stage 1 P0 workstreams are closed:
- Authority Model;
- Offline Sync;
- Security / device trust;
- Model Router.

Restore strict formatting, typecheck, and lifecycle gates on every PR when the contracts used by Android, Desktop, and Core Lite have an owner-accepted stable baseline, generated clients and compatibility checks are reproducible, and the team can keep the fast lane within its time budget without recurrent false failures. The change back to strict per-PR checks requires a new owner-reviewed ADR or an explicit update to this ADR and a measured CI run; do not infer stability merely from a successful build.

## Operational metrics

Track median and p90 duration of Fast CI, Full CI duration, flaky soft-check rate, and the number of regressions first detected after merge. If Fast CI regularly exceeds the 5-minute target, optimize caching and job scope before weakening its blocking checks.
