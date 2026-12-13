# Completed autonomy task contracts

This directory contains immutable historical task contracts. It is not an execution queue and must never be scanned or dispatched as active work.

A task may be moved here only after:
1. its governing GitHub issue is confirmed closed, or, if no issue exists, the exact governing PR is merged and the task contract is traceable to that PR;
2. implementation is merged and required post-merge verification is complete;
3. no operational acceptance remains outstanding (a physical-device or owner-machine drill cannot be inferred from CI).

Preserve each archived JSON file byte-for-byte. Do not edit or reactivate archived contracts. A follow-up requires a new issue and a new task contract in `tasks/active/` or `tasks/pending-backend/`, as appropriate.

Tasks with open issues, unresolved provenance, outstanding acceptance or unverified completion remain outside this archive.
