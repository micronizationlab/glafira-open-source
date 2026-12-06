# GLAFIRA Mother Core — Stage 1 Core Lite foundation

**Status: executable local Core foundation; Android Bridge and device authentication are not yet implemented.**

Stage 1 topology is defined by ADR-0010 through ADR-0015: Windows Desktop hosts one Python Core Lite process; Tauri is the UI shell; SQLite is owned only by Core Lite; Android is a future authenticated client. This package is the Core Lite codebase, not a second product and not a Rust business core.

## Current executable slice

- Python 3.12 + FastAPI.
- SQLite in the owner-local data directory, with transactional schema migrations.
- Loopback-only HTTP health/readiness endpoints.
- Durable local task/effect records and retry/state-transition primitives.
- Stage 1 operation journal: stable operation/idempotency IDs, canonical payload fingerprint, 90-day validity horizon, durable pending records, atomic domain-write + terminal receipt transaction, quarantine and tombstones.
- No PostgreSQL, Redis/Valkey, Docker, cloud dependency or model required.

**Security boundary:** journal methods are not exposed over HTTP. Existing API remains loopback-only. Do not bind a LAN listener or enable Android requests until owner/device/session authentication, pairing, TLS/pinning and per-operation authorization are implemented and tested under ADR-0013. LAN membership is not trust.

## Development

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
$env:PYTHONPATH = "$PWD\src"
$env:GLAFIRA_DATA_DIR = "$env:LOCALAPPDATA\GLAFIRA\Mother"
python -m glafira_core
```

## Endpoints

- GET /health/live — process liveness only.
- GET /health/ready — readiness after SQLite schema initialization and query.

Both endpoints reject non-loopback clients, non-loopback Host headers and unapproved browser Origins. This is not the Android Bridge.

## Storage and operation journal

Only Core Lite accesses SQLite. The operation journal is storage-adapter code, not yet a network API or complete domain sync engine. A handler applies domain writes and records its durable result in the same transaction. Repeated idempotency keys with identical content return the original operation; changed content conflicts. Expired uncertain operations are never automatically replayed. Domain handlers must consult tombstones before accepting stale writes.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

A green unit suite does not prove Windows packaging, Tauri process supervision, Android pairing, LAN transport or production security acceptance.
