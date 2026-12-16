# GLAFIRA track dashboard v0.1

**Snapshot:** 2026-12-16. Documentation-only status index. PR states are point-in-time and must be refreshed before decisions.

| Direction | Branch | HEAD | PR | Status | Owner decision needed | Next action |
|---|---|---|---|---|---|---|
| GLAFIRA 041 identity contract | docs/identity-transition-suite-v0.1 | bf36c1ff1a5a481897d59924e1a5f935d65fec9e | None; [packet issue #862](https://github.com/micronizationlab/glafira-open-source/issues/862) | READY_FOR_MANUAL_DEEPSEEK_DISPATCH; DeepSeek NOT_PERFORMED | Yes: DeepSeek verdict or explicit provisional alternate-review acceptance with residual risks; OD-041-001…004 open | Manual control review; no identity PR before gate |
| Porcelain UI v3.3 | docs/porcelain-ui-v3.3-single-file | 9456c32ba45728c3ef61830c50e2e9ce7880e23e | None; [issue #860](https://github.com/micronizationlab/glafira-open-source/issues/860) | VERIFIED_AWAITING_OVERLAPPING_PR_RECONCILIATION; PR #858 touches same HTML path | Yes only if #858 requires owner disposition | Reconcile #858, then create one independent PR from current main |
| Block / Library Intake | docs/block-library-intake-v0.1 | 5e2c0a627481014e77349b9dc63c555ac58e0716 | [PR #861](https://github.com/micronizationlab/glafira-open-source/pull/861) | OPEN; one documentation file | No new decision introduced; candidate/owner-decision statuses remain unchanged | Review PR; do not merge automatically |
| ADR traceability memo | docs/identity-adr-traceability-memo | 38706a23851d0510809b0194e48844b6ed61c0b4 | [PR #864](https://github.com/micronizationlab/glafira-open-source/pull/864) | OPEN; one documentation file | Yes: exact controlling identity ADR ID/artifact | Owner selects one of the four documented dispositions |
| Android identity state spec | docs/android-identity-state-spec | 6c624971c1c1a5296ee02e0731652cbaeaa9815a | [PR #866](https://github.com/micronizationlab/glafira-open-source/pull/866) | OPEN; one documentation file | Open questions are design follow-ups; no mechanism selected | Review UX copy and accessibility contract |
| Desktop owner console spec | docs/desktop-owner-console-porcelain-spec | 8c11c2936a275f3f35ba671ae5ffdc9243838cf5 | [PR #868](https://github.com/micronizationlab/glafira-open-source/pull/868) | OPEN; one documentation file | No immediate decision; future design review | Review screens, material language and privacy boundaries |
| Operation / audit / UI mapping | docs/operation-audit-ui-mapping | a65f45d3a2385cb8da4a947ec3d64da3a16b7abf | [PR #870](https://github.com/micronizationlab/glafira-open-source/pull/870) | OPEN; one documentation file | No immediate decision; mechanisms remain unselected | Review mapping against GLAFIRA 041 contract |
| Recovery evidence plan | docs/recovery-evidence-plan | 384495b6f8df426694841bfdd42813c3ff8ec37c | [PR #872](https://github.com/micronizationlab/glafira-open-source/pull/872) | OPEN; one documentation file | Yes: recovery delay 24h remains candidate; no-device evidence, mass revocation, clock safety and verifier replacement remain open | Review evidence plan; resolve owner policy questions separately |
| Permission / policy version matrix | docs/permission-policy-version-matrix | e7f266d1d66852d5a6cfd52561aa2e60459a7db5 | [PR #874](https://github.com/micronizationlab/glafira-open-source/pull/874) | OPEN; one documentation file | No immediate decision; no mechanism selected | Review scope binding, no-inheritance and step-up rules |
| CI incident handoff | docs/infra-android-gradle-lockfile-baseline-issue | a4f9cad8a406b1af3ebe54a0394629b9495a7b98 | [PR #876](https://github.com/micronizationlab/glafira-open-source/pull/876) | OPEN; documentation incident record only | Yes for any separate CI/workflow repair | Owner/orchestrator approves a separate maintenance task before workflow edits |
| Track dashboard | docs/glafira-track-dashboard | recorded in this PR metadata (self-reference intentionally not embedded) | [PR #878](https://github.com/micronizationlab/glafira-open-source/pull/878) | OPEN at creation; single-file dashboard | No | Refresh this snapshot when any PR/branch status changes |

## Repository change boundary

For all tracks in this snapshot:
- main modified directly: no;
- Settings modified: no;
- GitHub Pages settings modified: no;
- branch protection / required checks modified: no;
- CI / workflows modified: no;
- application code modified: no;
- dependencies / lockfiles modified: no;
- manual merge / auto-merge performed: no.

## Cross-track invariants

Mother Core remains the sole authority. Core Lite remains a dev/test harness only. Bridge/API remains transport only. No second authority, dual-write, silent cloud fallback or client authority failover. Stage 1 and Stage 2 remain separate. No persistence, database, token, challenge, lock, crypto, HPKE, TLS pinning, audit-storage, notification-delivery, clock-safety, fencing, authority-epoch or backup-key-custody mechanism is selected by this dashboard.

## Snapshot limitations

This is a point-in-time documentation index, not a live status feed. “OPEN” does not mean approved, mergeable, required checks passed or ready to merge. Refresh PR/check state and branch heads before any decision.