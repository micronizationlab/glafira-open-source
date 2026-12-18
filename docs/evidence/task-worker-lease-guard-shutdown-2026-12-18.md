# Mother Core lease-guard shutdown regression

**Date:** 2026-12-18
**Issue:** #1135
**Trigger:** Windows CI failure in PR #1132, Core Lite wheel and unit tests.

## Observed failure

The Windows runner completed 697 tests but failed during teardown of test_only_allowlisted_task_types_are_claimed. TemporaryDirectory.cleanup raised WinError 32 because mother.sqlite3 was still open. The test fixture called TaskWorkerRuntime.shutdown(1.0), which joined worker threads but did not track lease-guard threads after their short local join timeout.

## Root cause and correction

Each worker task creates a daemon lease-guard thread that can perform its own SQLite heartbeat operation. The worker's finally block previously joined that guard for only max(0.1, heartbeat_interval * 2) and then returned, while shutdown considered only worker-thread liveness. A guard blocked in a database operation could therefore outlive the worker and retain a file handle.

The correction:
- registers every guard thread before starting it;
- removes the guard from the tracked set in a finally block;
- joins worker and guard threads against one shared monotonic shutdown deadline;
- returns shutdown_incomplete if either class of thread remains alive;
- preserves the existing policy of never force-killing Python threads and stops heartbeat renewal when drain is incomplete;
- makes the test fixture assert successful drain before deleting the temporary SQLite directory;
- adds a regression test for guard drainage after handler completion.

## Non-goals

No database schema or SQL changes, no task claim/lease/fencing semantics changes, no new worker permissions, no external effect changes, and no Mother Core authority change.
