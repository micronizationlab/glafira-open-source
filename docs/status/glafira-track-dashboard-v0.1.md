# GLAFIRA track dashboard v0.1

**Snapshot:** 2026-12-16. Documentation-only status index. PR states are point-in-time and must be refreshed before decisions.

| Direction | Branch | HEAD | PR | Status | Owner decision needed | Next action |
|---|---|---|---|---|---|---|
| GLAFIRA 041 identity contract | docs/identity-transition-suite-v0.1 | bf36c1ff1a5a481897d59924e1a5f935d65fec9e | None; [packet issue #862](https://github.com/micronizationlab/glafira-open-source/issues/862) | READY_FOR_MANUAL_DEEPSEEK_DISPATCH; pinned/current raw identical; forbidden phrase scan 0; DeepSeek NOT_PERFORMED | Yes: actual DeepSeek verdict or explicit owner acceptance of provisional alternate review; OD-041-001…004 and OQ-041-001…015 open | Dispatch packet #862; identity PR remains blocked until gate |
| Porcelain UI v3.3 | fix/restore-canonical-glafira-flower (canonical #858); candidate docs/porcelain-ui-v3.3-single-file | 85b7d9049a38af62098d886a35c0fc4498b77e38 | [PR #858](https://github.com/micronizationlab/glafira-open-source/pull/858); [issue #860](https://github.com/micronizationlab/glafira-open-source/issues/860) | RECONCILED_IN_858; v3.3 copy + canonical inline flower; DCO and PR Gate passed; awaiting owner merge policy | No new write-access blocker; owner review/merge policy remains | Monitor #858 checks/review; publication only after policy-compliant merge |
| Block / Library Intake | docs/block-library-intake-v0.1 | 5e2c0a627481014e77349b9dc63c555ac58e0716 | [PR #861](https://github.com/micronizationlab/glafira-open-source/pull/861) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed | No new decision introduced; candidate/owner-decision statuses remain unchanged | Continue read-only PR/CI monitoring |
| ADR traceability memo | docs/identity-adr-traceability-memo | 38706a23851d0510809b0194e48844b6ed61c0b4 | [PR #864](https://github.com/micronizationlab/glafira-open-source/pull/864) | OPEN; one documentation file | Yes: exact controlling identity ADR ID/artifact | Owner selects one of the four documented dispositions |
| Android identity state spec | docs/android-identity-state-spec | 6c624971c1c1a5296ee02e0731652cbaeaa9815a | [PR #866](https://github.com/micronizationlab/glafira-open-source/pull/866) | OPEN; one documentation file | Open questions are design follow-ups; no mechanism selected | Review UX copy and accessibility contract |
| Desktop owner console spec | docs/desktop-owner-console-porcelain-spec | 8c11c2936a275f3f35ba671ae5ffdc9243838cf5 | [PR #868](https://github.com/micronizationlab/glafira-open-source/pull/868) | OPEN; one documentation file | No immediate decision; future design review | Review screens, material language and privacy boundaries |
| Operation / audit / UI mapping | docs/operation-audit-ui-mapping | a65f45d3a2385cb8da4a947ec3d64da3a16b7abf | [PR #870](https://github.com/micronizationlab/glafira-open-source/pull/870) | OPEN; one documentation file | No immediate decision; mechanisms remain unselected | Review mapping against GLAFIRA 041 contract |
| Recovery evidence plan | docs/recovery-evidence-plan | 384495b6f8df426694841bfdd42813c3ff8ec37c | [PR #872](https://github.com/micronizationlab/glafira-open-source/pull/872) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed | Yes: recovery delay 24h remains candidate; no-device evidence, mass revocation, clock safety and verifier replacement remain open | Continue read-only monitoring; no mechanism selected |
| Permission / policy version matrix | docs/permission-policy-version-matrix | e7f266d1d66852d5a6cfd52561aa2e60459a7db5 | [PR #874](https://github.com/micronizationlab/glafira-open-source/pull/874) | OPEN; one documentation file | No immediate decision; no mechanism selected | Review scope binding, no-inheritance and step-up rules |
| CI incident handoff | docs/infra-android-gradle-lockfile-baseline-issue | a4f9cad8a406b1af3ebe54a0394629b9495a7b98 | [PR #876](https://github.com/micronizationlab/glafira-open-source/pull/876) | OPEN; documentation incident record only | Yes for any separate CI/workflow repair | Owner/orchestrator approves a separate maintenance task before workflow edits |
| Track dashboard | docs/glafira-track-dashboard | recorded in this PR metadata (self-reference intentionally not embedded) | [PR #878](https://github.com/micronizationlab/glafira-open-source/pull/878) | PR_OPEN_MONITORING; mergeable; latest dashboard revision checks pending; previous revision checks were DCO running / PR Gate pending | No | Refresh this snapshot when any PR/branch status changes |

| Bridge / outbox UI semantics | docs/bridge-outbox-ui-semantics | 2697feaeadc4bb181868c3323e0359ebdeaa45ea | [PR #879](https://github.com/micronizationlab/glafira-open-source/pull/879) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed on head 2697feaeadc4bb181868c3323e0359ebdeaa45ea | No immediate decision; retry/delivery semantics remain unselected | Monitor PR Gate and review |
| Observability / redaction spec | docs/observability-redaction-spec | dafdd9212df8bcc9da3496fbc5a61744b39a5144 | [PR #880](https://github.com/micronizationlab/glafira-open-source/pull/880) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed on head dafdd9212df8bcc9da3496fbc5a61744b39a5144 | Retention durations remain UNKNOWN | Monitor PR Gate and review |
| Backup / restore identity boundaries | docs/backup-restore-identity-boundaries | 9a622884b15773b32bed0d4e889d74e890ffd382 | [PR #881](https://github.com/micronizationlab/glafira-open-source/pull/881) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed on head 9a622884b15773b32bed0d4e889d74e890ffd382 | Backup key custody and restore evidence remain UNKNOWN | Monitor PR Gate and review |
| MCP / tool permission boundaries | docs/mcp-tool-permission-boundaries | 49325c6fe5e498a93979712a2ab628fff7b45fb6 | [PR #882](https://github.com/micronizationlab/glafira-open-source/pull/882) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed on head 49325c6fe5e498a93979712a2ab628fff7b45fb6 | No mechanism selected | Monitor PR Gate and review |
| GLAFIRA evidence gate checklist | docs/glafira-evidence-gate-checklist | a2ad3a4b228ef791d722261093f6e1f59f378060 | [PR #883](https://github.com/micronizationlab/glafira-open-source/pull/883) | PR_OPEN_MONITORING; mergeable; DCO + PR Gate passed on head a2ad3a4b228ef791d722261093f6e1f59f378060 | Checklist does not approve dependencies or alter registry status | Monitor PR Gate and review |


## Current CI snapshot

- PR #861: DCO Check and PR Gate passed on head `5e2c0a627481014e77349b9dc63c555ac58e0716`.
- PR #872: DCO Check and PR Gate passed on head `384495b6e8df426694841bfdd42813c3ff8ec37c`; earlier “runs not observed” note is superseded.
- PR #878: DCO Check passed; PR Gate running on head `b0f66bf20e940b5d489ca08d020445c46cb220b7`.
- PR #858: open, mergeable, branch `fix/restore-canonical-glafira-flower`, head `85b7d9049a38af62098d886a35c0fc4498b77e38`; exactly two files (canonical SVG + HTML). HTML now contains verified v3.3 copy and canonical inline flower; DCO Check and PR Gate passed.

- PR #879: DCO Check passed; PR Gate running on head `2697feaeadc4bb181868c3323e0359ebdeaa45ea`.
- PR #880: DCO Check passed; PR Gate running on head `dafdd9212df8bcc9da3496fbc5a61744b39a5144`.
- PR #881: DCO Check passed; PR Gate running on head `9a622884b15773b32bed0d4e889d74e890ffd382`.
- PR #882: DCO Check passed; PR Gate running on head `49325c6fe5e498a93979712a2ab628fff7b45fb6`.
- PR #883: DCO Check passed; PR Gate running on head `a2ad3a4b228ef791d722261093f6e1f59f378060`.
- Porcelain reconciliation was committed to existing #858; duplicate PR avoided. #858 is not published until policy-compliant merge.
- Existing `android-gradle-lockfile-baseline` invalid YAML report around line 221 remains a separate pre-existing incident; no workflow was changed.
- PRs #861, #864, #866, #868, #870, #872, #874, #876 and #878 remain open and reported mergeable at this snapshot. No merge was performed.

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