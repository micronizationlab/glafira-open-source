# GLAFIRA Mother Core — local foundation

**Status: executable foundation in progress.** This package is the local deployment profile of the single Python Core described by ADR-0007. It is not a separate product or a Windows Service.

## Scope of this first slice

- Python 3.12 + FastAPI.
- Local profile only.
- SQLite in the configured owner-local data directory.
- Loopback-only HTTP listener.
- Liveness and database-readiness endpoints.
- Owner password authentication using Argon2id.
- Revocable 12-hour bearer sessions, with failed-login throttling.
- Five-minute one-use device pairing challenges and Ed25519 proof of possession.
- Explicit owner approval and revocation for registered devices.
- One-hour device bearer sessions issued only after a fresh Ed25519 challenge proof from an approved device.
- No PostgreSQL, Redis, Docker, cloud dependency or model required.

This slice does **not** implement full mutual TLS, LAN pairing transport, QR rendering, secure key storage in the platform keystore, agent orchestration, memory, Bridge, synchronization, backup, model inference or the Mother Desktop shell. Device sessions authenticate approved devices to the loopback API; they do not enable remote/LAN access or claim request-by-request signing.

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
- `POST /auth/setup` — one-time owner initialization; requires a 32+ character `GLAFIRA_OWNER_SETUP_TOKEN` supplied by the trusted launcher as `X-GLAFIRA-Setup-Token`.
- `POST /auth/login`, `POST /auth/logout`, `GET /auth/session` — owner session lifecycle.
- `POST /devices/pairing/start` — authenticated, short-lived pairing challenge.
- `POST /devices/pairing/claim` — unauthenticated device proof-of-possession; creates a pending device only.
- `POST /devices/auth/challenge`, `POST /devices/auth/exchange` — issue and exchange a fresh, one-use Ed25519 challenge for an approved device session.
- `GET /devices/me`, `POST /devices/auth/logout` — inspect and revoke the current device session.
- `GET /devices`, `GET /devices/{id}/events`, `POST /devices/{id}/approve`, `POST /devices/{id}/revoke` — owner-only device management and append-only trust history.

All endpoints reject non-loopback clients, non-loopback Host headers and unapproved browser Origins. Configured Tauri Origins receive CORS response headers and preflight support for the explicitly allowed GET/POST requests and headers.

## Data

SQLite schema version 8 includes the existing durable task/effect tables plus owner credentials, hashed owner and device bearer-session records, pending/trusted/revoked device identities, hashed one-time pairing codes, one-use device-auth challenges and an append-only device trust audit log. Passwords are stored only as Argon2id hashes; bearer tokens and pairing codes are stored only as SHA-256 digests. The raw device public key is stored for Ed25519 proof-of-possession verification. Private device keys remain on the device and must be protected by its platform keystore in the next client integration.

## Bootstrap and security boundary

The owner setup endpoint is fail-closed unless the trusted parent process supplies a random `GLAFIRA_OWNER_SETUP_TOKEN` of at least 32 characters. The value must be passed through the supervisor's protected process-launch channel, never committed, written to a public config file, included in a URL or logged. Until the Tauri supervisor implements that channel, owner setup intentionally remains unavailable; do not weaken this gate to make manual curl setup possible.

The local profile remains loopback-only. Device sessions are issued only to explicitly approved devices after a fresh, signed, one-use challenge. Device revocation invalidates every outstanding device session and pending auth challenge. This does not enable LAN transport, mutual TLS or remote access; do not advertise those capabilities as implemented.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

A green unit suite is not evidence of Windows packaging, sidecar supervision, device-issued sessions, real client pairing, LAN transport or production security acceptance.
