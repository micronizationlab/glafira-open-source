# Independent Pull Request Policy

**Status:** owner-directed repository workflow rule.
**Applies to:** every human and automated contributor creating or updating pull requests in this repository.

## Mandatory rules

1. **One PR, one subject.** Each pull request must contain one coherent, independently reviewable change. Do not combine unrelated workstreams, modules, features, fixes, design, architecture, CI, governance or documentation topics.
2. **No stacked or dependent PRs.** Every new PR must be created directly from the current `main` branch. Its base must be `main`, never another unmerged feature branch or PR head.
3. **Independent validity.** A PR must be internally complete and reviewable against the current `main`. It must not require another unmerged PR to compile, pass its acceptance criteria or make sense.
4. **Split without dependencies.** If a request contains multiple subjects, create separate PRs, each directly based on `main`, only when each change can stand independently. If a change cannot be made independently, do not create a stacked PR; wait until its prerequisite is on `main`, then create the follow-up from the updated `main`.
5. **No merge-for-unblocking.** Never merge a PR solely to unblock another PR. Every PR must independently satisfy its own review, verification and approval gates.
6. **No unrelated follow-up commits.** Do not add unrelated fixes or cleanup to an existing PR. Update only the same subject; create a separate independent PR for another subject.
7. **Serialize PR creation.** Only the designated orchestrator may create a pull request. By default, the designated orchestrator is the repository owner account `@micronizationlab`; the owner may name a different orchestrator explicitly in the governing task/issue. Workers may prepare a task branch and patch but must hand the completed candidate to the orchestrator; they must not open the PR themselves. The handoff route is a comment on the governing GitHub issue/task, mentioning `@micronizationlab` and including the normalized subject, branch name, exact head SHA, changed-path list, completed checks/test evidence, and an explicit request for PR creation. If no governing issue/task exists, create one before handoff. The owner/orchestrator must explicitly accept the handoff before opening a PR. The orchestrator processes one PR-creation request at a time and records the subject reservation and candidate branch in the governing task/issue before creating the PR. It releases the reservation only after the PR number and base are recorded. If the owner declines or abandons a candidate before PR creation, the owner records an explicit `CANCELLED`/`DECLINED` decision and reason in the governing task/issue; the orchestrator records the outcome and releases the reservation without opening a PR. A reservation is not silently expired or reused without this owner decision. This is a procedural single-writer gate, not a technical atomic lock; it cannot prevent an external contributor from bypassing the process. If a same-subject PR or branch appears concurrently, stop creation and reconcile with the owner rather than creating a duplicate.
8. **Exact base and scope in every PR.** The PR description must state its single subject, `main` base, changed paths, acceptance criteria and checks. Confirm the actual base SHA and changed-file list after creation.
9. **Owner control.** These rules do not authorize merge, approval, branch protection changes or agent activation. Existing owner approval and protected-branch requirements remain in force.

## PR creation checklist

- [ ] Exactly one subject and one coherent scope.
- [ ] Branch created from the current `main` SHA.
- [ ] PR base is `main`.
- [ ] No unmerged PR is listed as a prerequisite.
- [ ] No unrelated files or changes are included.
- [ ] Acceptance criteria and verification are specific to this PR.
- [ ] The orchestrator has the exclusive subject reservation; no other PR creation is in flight.
- [ ] Existing PRs and branches checked to prevent duplication.
- [ ] The orchestrator, not the worker, creates the PR and records its number/base.

If any condition cannot be met, stop and do not create a dependent or mixed PR.
