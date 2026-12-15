# CI known issues

## Lockfile-baseline workflow runs with zero jobs

**Status:** Known GitHub Actions event/trigger artifact; not evidence of a workflow implementation failure.

The Android Gradle lockfile-baseline workflow and the Desktop lockfile-baseline workflow may display a failed run with **0 jobs** after a push to `main`. The observed runs had no jobs created; they did not execute Gradle, Cargo, npm, or lockfile validation. The cause identified for this case is that the GitHub-created run event does not match the workflows' configured triggers.

Operational rule:

> Two lockfile-baseline workflows may show failure with 0 jobs on push to main. This is a known GitHub artifact, not a workflow error. Do not delete these workflows or change their triggers without a new, real failure.

A new, real failure means that GitHub created at least one job and that job executed a workflow step which then failed. A zero-job run alone is not a reason to edit the workflow, its event filters, permissions, or concurrency settings.

Do not add `continue-on-error` to mask this condition. It would only suppress a failure signal and would not make a non-matching event execute the intended workflow. Preserve the existing manual promotion and validation paths.

This note does not claim that lockfile promotion has been completed or that the lockfile workflows are production-ready.
