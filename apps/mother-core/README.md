# GLAFIRA Mother Core — Stage 1 Core Lite foundation

**Status: executable Core Lite persistence foundation.** Windows Desktop is the Stage 1 host: Tauri is the UI shell, this separate Python process owns shared business logic and SQLite, and Android will be an authenticated client. This package is not a second product or a Rust business core.

## Current executable slice

- Python 3.12 + FastAPI.
- Windows-hosted Core Lite process profile; the HTTP listener remains loopback-only until device/session security is implemented.
- SQLite in the configured owner-local data directory, with transactional schema migrations.
- Task retry policy: per-task-type RetryPolicy overrides with an explicit default of five attempts and capped exponential backoff.
- Loopback-only liveness and database-readiness endpoints.
- SQLite schema v9 operation journal: stable operation/idempotency identifiers, canonical payload fingerprints, per-device sequence and base-version causal metadata, 90-day idempotency horizon, durable pending records, atomic domain-write + terminal receipt, quarantine and tombstones. Secret-bearing payload fields are rejected; expired receipts/payloads are purged at Core startup and on new operation intake.
- No PostgreSQL, Redis/Valkey, Docker, cloud dependency or model required.

The operation journal is a storage foundation, not an exposed Bridge API or complete sync engine. It is deliberately not exposed over HTTP. This slice does **not** implement owner/device/session authentication, QR pairing, LAN transport, Android Bridge, task execution, agent orchestration, memory, backup, model inference or Tauri process supervision. Do not enable remote access until ADR-0013 security requirements are implemented and tested.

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

The migration chain currently creates schema version 9. The SQLite schema stores durable task records, task-state events, checkpoints, lease metadata, an effect journal, operation records and tombstones. `TaskRepository` provides persistence and guarded state-transition operations for these records; it is not a task execution engine. There is no worker/dispatcher loop, remote Mother API, chat-history store or general-memory store in this slice. Operation handlers must apply domain writes and persist the terminal receipt in one transaction; stale writes must consult tombstones. Task/effect and operation records are local Core Lite foundations, not proof that the Android Bridge or full synchronization flow is implemented.

## Windows executable packaging

The Windows workflow creates a self-contained **onedir** Core Lite runtime with PyInstaller. It bundles the Python 3.12 interpreter and the locked FastAPI/Uvicorn runtime, so the target PC does not need a separately installed Python. The build is x64 Windows only at this stage.

Build tooling is isolated in packaging-requirements.lock and installed with hash verification. PyInstaller is a build-time tool, not a Core runtime dependency. Its published license exception permits distributing generated executables under the application's license, subject to the licenses of bundled runtime dependencies. See the [PyInstaller license](https://pyinstaller.org/en/stable/license.html).

The Windows CI starts the frozen executable with a temporary data directory, reads its loopback bind announcement, polls /health/ready, and terminates the process. The resulting directory is uploaded as the seven-day GitHub Actions artifact GLAFIRA-Core-Lite-windows-x64.

This artifact proves the Python Core can be packaged and run independently. It is not yet embedded in the Tauri installer and does not enable the Android LAN Bridge.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

A green unit suite is not evidence of Windows packaging, sidecar supervision, task execution, authentication or production security acceptance.
