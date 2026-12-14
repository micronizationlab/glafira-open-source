# ADR-0025: Publish required-ci on the validated live PR merge ref

- **Status:** Accepted — within the standing Stage 1 delegation in AGENTS.md
- **Date:** 2026-12-14
- **Related issue:** #593

## Context

The PR Gate currently posts `required-ci` to the PR head SHA and `github.sha`, the synthetic merge commit captured when the pull_request event was created. GitHub may regenerate `refs/pull/{number}/merge` after the event. The regenerated commit can have a different SHA while preserving the exact same tree and the same base/head parents.

This occurred on PR #588: the run validated head `30457424be47eec9b7c32e7f2f0cccfb80d58b7c` against base `6d12250819ca6f95317f5ac39ef72e08088f45c3` and published success on event merge SHA `959240ac4c239b9a39cc9944fd8bf0a73dcf6d66`. GitHub's live merge ref later resolved to `73727c853f0949c1b7b79d56bd756b9962eda965`. Both merge commits had identical tree `fc0d0f5aef6233674bed3f1c8361e4d8fb90d080` and identical parents, but the current live merge SHA had no required-ci status. The merge endpoint therefore rejected an otherwise green PR.

## Proposed decision

1. Continue validating the exact event head and base and the latest PR Gate run/attempt.
2. Fetch the live PR state, `refs/pull/{number}/merge` and the corresponding commit after required jobs finish.
3. Accept a regenerated merge SHA only when:
   - live PR head equals the event head;
   - live PR base equals the event base;
   - live merge commit tree equals the event merge commit tree;
   - live merge commit has exactly two unique parents, equal to the event head and base.
4. Publish final `required-ci` success or failure to the PR head and the validated live merge SHA. If the live merge identity cannot be validated, fail closed and do not publish success on it.
5. Superseded head runs and superseded same-head run attempts must not overwrite the latest run's status. They publish no final status.
6. Preserve the existing `statuses:write` permission and every existing policy/build/owner-approval gate. Do not change branch protection.

## Alternatives considered

- **Remove required-ci or relax branch protection:** rejected; this would weaken the repository's merge safety.
- **Publish success to any current merge SHA without comparing tree and parents:** rejected; that could attach success to a different untested tree.
- **Trust only the event merge SHA:** rejected; it is the observed cause of the missing status on a regenerated live merge ref.
- **Manually post status from an external tool:** rejected; status publication must remain part of the audited required workflow.

## Failure behavior

- Changed head: treat the run as superseded and do not target the newer head/merge ref.
- Changed base, tree, parent set, malformed commit, or missing live merge ref: fail closed; no success is published to the live ref.
- Failed policy/build checks on the same validated tree: publish failure to the head and live merge ref.
- Superseded same-head run/attempt: do not publish stale success or failure over the latest run.

## Verification

Unit tests cover regenerated merge SHA with identical tree/parents, unchanged event merge SHA, changed head/base/tree, wrong or duplicate parents, missing/mismatched merge objects, and workflow status target selection. Workflow policy checks verify that permissions and existing required checks remain unchanged.

The standing Stage 1 delegation in `AGENTS.md` authorizes GLAFIRA to validate and merge this bounded required-workflow change without per-SHA owner attestation. All actual branch-protection rules, DCO, required checks and fail-closed merge-ref validation remain mandatory.
