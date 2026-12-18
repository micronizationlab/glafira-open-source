# Incident record: Android Gradle lockfile baseline workflow YAML failure v0.1

**Status:** YAML defect repaired in the existing maintenance PR; final required-ci validation remains pending.

## Observed report

- Workflow: `android-gradle-lockfile-baseline`
- File: `.github/workflows/android-gradle-lockfile-baseline.yml`
- GitHub Actions reported: “Invalid workflow file … #L221” with a YAML syntax error around line 221.
- The failure was observed on the base and Porcelain UI candidate contexts in the current work cycle (including workflow run 49801338814).

## Owner-approved repair

The owner explicitly authorized repair of the existing workflow on 2026-12-18.

The multiline shell variable `expected` in the `Verify and promote only the three expected files` step had two continuation lines that were not indented beneath the YAML `run: |` block. Those lines were indented consistently with the shell block. No workflow permissions, artifact identity checks, digest verification, source-SHA checks, target-branch restriction, fingerprint verification or write-path restrictions were weakened.

The repair is committed in the existing PR:
- PR: https://github.com/micronizationlab/glafira-open-source/pull/876
- Repair commit: `d6222956698820317fdaa0669a6bf66f3198e32a`
- Main synchronization commit: `935a99fa55c95d6bdfb68ba3e6c14a1b00dedbaf`

## Validation status

- Desktop advisory checks: passed on the synchronized PR head.
- DCO Sign-off: passed on the synchronized PR head.
- PR Gate: a run was superseded by a duplicate run for the same head; the earlier run marked `required-ci` failed as superseded and the later run was cancelled. This is not evidence that the YAML repair itself failed, but it is also not a successful required-ci result.
- Do not merge until a fresh PR Gate run and all required checks pass on the exact current PR head.

## Scope and non-actions

This is a single CI-maintenance task. It does not change the Android dependency versions, lockfile contents, branch protection, repository secrets or auto-merge settings. It does not authorize bypassing required checks or treating a cancelled/superseded run as success.

## Rollback

Revert the isolated workflow repair and this incident-record update together if the repaired workflow fails validation or violates an existing guardrail.

## Refreshed PR base

On 2026-12-18 the maintenance branch was synchronized with current `main` at `2a010818de535817ef693da2bf71d4ece9d82d6c`, and the PR base reference was refreshed to the same SHA. The intended diff is limited to the repaired workflow and this incident record. PR #1289 has since merged the Tauri source-catalog test alignment into main. A fresh PR Gate run on this refreshed base is required; earlier `required-ci` results were superseded and are not accepted as validation.
