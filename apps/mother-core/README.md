# GLAFIRA Mother Core — local foundation

**Status: executable foundation in progress.** This package is the local deployment profile of the single Python Core described by ADR-0007. It is not a separate product or a Windows Service.

## Scope of this first slice

- Python 3.12 + FastAPI.
- Local profile only.
- SQLite in the configured owner-local data directory.
- Loopback-only HTTP listener.
- Liveness and database-readiness endpoints.
- No PostgreSQL, Redis, Docker, cloud dependency or model required.

This slice does **not** implement authentication/session issuance, durable task execution, agent orchestration, memory, Bridge, synchronization, backup, model inference or the Mother Desktop shell. Those are separate milestones and must not be inferred from a healthy process.

## Database migration and process ownership

Only one Mother Core process may use a given data directory. Before replacing or upgrading the Core runtime, the supervisor/updater must stop the existing process and wait for it to exit before the new version initializes SQLite migrations. Do not run two Core versions against the same database concurrently. Schema migrations are transactional, but this does not make mixed-version concurrent writers a supported deployment mode.

## Development

From this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
$env:PYTHONPATH = "$PWD\src"
$env:GLAFIRA_DATA_DIR = "$env:LOCALAPPDATA\GLAFIRA\Mother"
python -m glafira_core
```

The lock file pins direct and transitive runtime, test, and build dependencies, including the exact setuptools backend, and includes SHA-256 hashes for the Windows/Python 3.12 artifacts. Windows CI installs it with `pip --require-hashes` into a clean virtual environment, runs `pip check`, tests and compile checks, then builds a wheel without resolving an unpinned isolated backend. This lock is target-specific; other OS/Python targets require their own verified artifact hashes. Update it only together with a deliberate dependency/toolchain review.

The development runner binds to loopback and selects an ephemeral high port when `GLAFIRA_CORE_PORT=0`. It prints one `mother_core_socket_bound` JSON record containing only the actual socket-bound address and port. This is not a readiness signal: database startup follows in the ASGI lifespan, and a supervisor must confirm `/health/ready` before treating the service as ready. Do not expose this development endpoint to a LAN.

## Endpoints

- `GET /health/live` — process liveness only.
- `GET /health/ready` — readiness after the SQLite schema has been initialized and queried successfully.

Both endpoints reject non-loopback clients, non-loopback Host headers and unapproved browser Origins. Configured Tauri Origins receive CORS response headers and preflight support for GET requests only.

## Data

The migration chain currently creates schema version 7. The SQLite schema stores durable task records, task-state events, checkpoints, lease metadata and an effect journal. `TaskRepository` provides persistence and guarded state-transition operations for these records; it is not a task execution engine. There is no worker/dispatcher loop, remote Mother API, chat-history store or general-memory store in this slice. Task and effect records remain a local foundation and are not the authoritative Stage 1 server runtime.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

A green unit suite is not evidence of Windows packaging, sidecar supervision, task execution, authentication or production security acceptance.


### Task retry and lease recovery

Task claims use a fair queue order (`updated_at`, `created_at`, `task_id`). Failed tasks and expired leases use capped exponential backoff, with a maximum of five attempts for ordinary work. Tasks with unresolved external effects remain eligible for reconciliation beyond that limit. Deferred expired leases have their token hash and worker identity revoked so stale workers cannot continue using them.
