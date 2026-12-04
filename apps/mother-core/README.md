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

## Development

From this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
$env:GLAFIRA_DATA_DIR = "$env:LOCALAPPDATA\GLAFIRA\Mother"
python -m glafira_core
```

The development runner binds to loopback and selects an ephemeral high port when `GLAFIRA_CORE_PORT=0`. It prints one startup JSON record containing the bound address and port so a future supervised Mother host can consume it. Do not expose this development endpoint to a LAN.

## Endpoints

- `GET /health/live` — process liveness only.
- `GET /health/ready` — readiness after the SQLite schema has been initialized and queried successfully.

Both endpoints reject non-loopback clients, non-loopback Host headers and unapproved browser Origins. The default allowed Origins are the documented Tauri local origins; override them only through an explicit local configuration.

## Data

The initial migration creates only a schema metadata table and sets SQLite `user_version=1`. It does not yet store chat history, general memory or tasks. Those domains will receive separate schemas and retention/authority contracts.

## Tests

```powershell
python -m unittest discover -s tests -v
```

A green unit suite is not evidence of Windows packaging, sidecar supervision, task execution, authentication or production security acceptance.
