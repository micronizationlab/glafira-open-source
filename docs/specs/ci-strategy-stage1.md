# Stage 1 CI Strategy

**Status:** Proposed for Stage 1  
**Scope:** Android + Windows Desktop (Tauri) + Python Core Lite. Mother Core server deployment is Stage 2 and out of scope.

## Goals

Keep every pull request protected by a short, deterministic integration signal while moving full packaging to an explicit pre-merge lane. The warm-cache Fast CI target is 2–5 minutes; this is a target, not a wall-clock guarantee on cold runners.

## Fast CI — every pull request

Workflow: `.github/workflows/fast-ci.yml`, invoked by `.github/workflows/pr-gate.yml` for every PR. The existing required branch-protection context `required-ci` aggregates policy checks and Fast CI. If a PR has the `full-ci` label, PR Gate also calls Full CI and `required-ci` remains pending until that call succeeds.

Blocking checks:
- Android debug APK build plus AndroidTest target assembly to resolve the complete dependency graph; generated Gradle lock/verification metadata is checked against `apps/android/gradle/dependency-metadata.sha256` before the debug APK is uploaded.
- Core Lite dependency installation from `apps/mother-core/requirements.lock` with `--require-hashes`, Core Lite wheel build, and all Core Lite unit tests.
- Desktop owner-auth/regression tests (`npm test`), frontend asset build and Tauri native compile.
- All Rust unit tests except `packaged_core_process_starts_and_stops_when_artifact_is_provided`, which requires the frozen Core Lite executable.

Desktop dependency resolution is reproducible: Fast CI and Full CI bootstrap missing npm/Cargo lockfiles using pinned Node/Rust toolchains, then verify the generated files against the committed `apps/mother-desktop/dependency-locks.sha256` fingerprints before `npm ci` and `cargo build --locked`. A dependency graph change requires an intentional fingerprint update in a reviewed PR. The generated lockfile must match the committed fingerprint or the build fails closed; CI never accepts a newly resolved graph silently.

## Advisory checks — outside required-ci

Workflow: `.github/workflows/soft-ci.yml`, triggered independently on pull requests and by manual dispatch. It reports:
- `cargo fmt --check`;
- frontend `npm run typecheck`, executed even if formatting fails after dependency installation succeeds.

These checks are visible but are not in the required-check dependency chain and cannot fail `required-ci` through a job timeout. Rust unit regressions are not advisory: they run as blocking Fast CI tests. The packaged Core Lite lifecycle test runs with the actual executable in Full CI and is blocking there.

## Full CI — opt-in and main integration

Workflow: `.github/workflows/full-ci.yml`.

Triggers:
- Push to `main` (post-merge regression evidence).
- Explicit `workflow_dispatch` for diagnostics.
- A PR carrying the `full-ci` label. The label event is handled by PR Gate, which calls this reusable workflow as a dependency of `required-ci`. Full CI starts only after Fast CI succeeds, avoiding duplicate Android dependency downloads in parallel.

Full CI calls the existing Android and Windows workflows after Fast CI succeeds. Fast CI deliberately uses a clean Gradle user home and does not restore a dependency cache: Gradle's `--write-verification-metadata` output changes when artifacts are served from an existing cache. For a labeled PR, Full CI downloads the exact Gradle verification metadata and lockfiles uploaded by the successful Fast CI run, restores its own cache keyed by the committed dependency fingerprint, and builds without regenerating or mutating that reviewed baseline. For `push` to `main` and manual dispatch, where no Fast CI artifact exists in the run, Full CI skips its cache and performs a clean metadata/lock generation followed by the same fingerprint check. The Full CI cache has no broad restore prefix. It includes hash-locked dependency installation, Android lock/verification checks, Core Lite unit/process tests, compile checks, wheel and frozen executable packaging, strict Rust formatting, frontend typecheck, frontend tests, packaged lifecycle tests, and Windows NSIS/MSI installer build.

Every Full CI job is blocking when the label is applied. The PR's required `required-ci` check cannot pass while Full CI is pending, skipped unexpectedly, or failed. Removing the `full-ci` label is an explicit opt-out; the `unlabeled` PR event starts a fresh PR Gate evaluation against the updated label set and cancels the superseded gate run. Do not remove the label to bypass a failed run. A Full CI run caused by a push to `main` is post-merge evidence and cannot retroactively gate that merge.

## Merge policy and checks that remain strict

1. Fast CI is the Stage 1 per-PR build/test baseline.
2. A PR with the `full-ci` label is mergeable only after the Full CI call inside PR Gate succeeds.
3. Existing DCO, trusted policy audit, security, and contract checks remain active and are not weakened.
4. Never use advisory formatting/typecheck results to excuse a failed APK, Core Lite, Rust unit, or Tauri compile test.
5. Security, device trust, backup-key, owner identity, breaking contract, token-ledger, payment, VPN-entitlement, and production-infrastructure changes retain their existing owner-approval gates.
6. Do not enable GitHub Auto-merge for security, contracts, or production infrastructure.

## Draft PR and label usage

- Use a Draft PR while implementation or review is incomplete. Passing Fast CI is required before marking it ready.
- Add `full-ci` only when full packaging, Windows process/lifecycle validation, dependency provenance validation, or broad regression evidence is needed before merge.
- The `full-ci` label is an explicit pre-merge gate, not a cosmetic tag. The required check waits for the reusable Full CI workflow.
- Do not add `full-ci` to every PR and do not repeatedly push label-triggered runs.
- Use manual dispatch for diagnostics; use the label path when the result must gate a PR merge.

## When to restore strict checks for every PR

Review this strategy after all Stage 1 P0 workstreams are closed:
- Authority Model;
- Offline Sync;
- Security / device trust;
- Model Router.

Restore strict formatting and typecheck gates on every PR when the contracts used by Android, Desktop, and Core Lite have an owner-accepted stable baseline, generated clients and compatibility checks are reproducible, and the team can keep the fast lane within its time budget without recurrent false failures. The change back to strict per-PR checks requires a new owner-reviewed ADR or an explicit update to this ADR and a measured CI run; do not infer stability merely from a successful build.

## Operational metrics

Track median and p90 duration of Fast CI, Full CI duration, advisory-check failure rate, and regressions first detected after merge. If Fast CI regularly exceeds the 5-minute target, optimize caching and job scope before weakening blocking checks.
