# GLAFIRA Mother Core — Stage 1 Core Lite foundation

**Status: executable Core Lite persistence foundation.** Windows Desktop is the Stage 1 host: Tauri is the UI shell, this separate Python process owns shared business logic and SQLite, and Android will be an authenticated client. This package is not a second product or a Rust business core.

## Current executable slice

- Python 3.14.11 + FastAPI.
- Windows-hosted Core Lite process profile; the owner/admin control listener remains loopback-only. Core also contains an optional, separate restricted TLS Bridge listener, but the packaged Desktop supervisor does not currently pass its explicit host/port/certificate/key configuration, so the Bridge remains disabled in the shipped launch path.
- SQLite in the configured owner-local data directory, with transactional schema migrations.
- Task retry policy: per-task-type RetryPolicy overrides with an explicit default of five attempts and capped exponential backoff.
- Loopback-only liveness and database-readiness endpoints.
- SQLite schema v13 operation journal: stable operation/idempotency identifiers, canonical payload fingerprints, per-device sequence and base-version causal metadata, 90-day idempotency horizon, durable pending records, atomic domain-write + terminal receipt, quarantine and tombstones. Secret-bearing payload fields are rejected; expired receipts/payloads are purged at Core startup and on new operation intake.
- No PostgreSQL, Redis/Valkey, Docker, cloud dependency or model required.

The operation journal is a storage foundation, not a complete sync engine. It is deliberately not exposed over HTTP; the restricted TLS Bridge exposes only the device pairing/session routes listed below and does not expose business operations or the operation journal. This slice implements local owner authentication and loopback-only device-management endpoints. `POST /auth/setup` is gated by a one-time 256-bit bootstrap token delivered by the Server Desktop supervisor over a one-shot stdin pipe (never through environment variables, command-line arguments or files); `POST /auth/login`, `POST /auth/login/commit`, `POST /auth/login/cancel`, `GET /auth/session`, `POST /auth/logout` and `POST /auth/sessions/recover` provide the local owner session lifecycle, two-phase Desktop login handoff, and password-authenticated recovery for lost/orphaned sessions. Failed-password cooldowns slow guesses but never prevent the correct owner password from establishing a session; repeated failed attempts during an active cooldown do not extend it. The Argon2 semaphore is shared by setup, login and recovery; verifications during an active cooldown are serialized to at most one per second, with callers waiting for their slot rather than receiving a cooldown 503 before their password can be checked. Capacity exhaustion and transient SQLite busy/locked errors return retryable HTTP 503 with `Retry-After: 1`. The Desktop `/auth/login` operation is non-idempotent: after a lost response, Desktop must not automatically replay the password or attempt to recover a raw bearer token. The uncommitted session expires after 60 seconds; previously committed sessions remain active. A new manual login attempt uses a fresh random 256-bit request ID, and a newer valid attempt supersedes only older pending attempts. Desktop first protects the returned token with Windows DPAPI, then calls `/auth/login/commit` to extend that pending session to its normal lifetime. If DPAPI protection or commit fails, `/auth/login/cancel` revokes only the pending token. Desktop login supplies a stable non-secret `client_id` stored in Core metadata and validated against Core's persisted identity. A per-client login generation rejects stale attempts so an older request cannot commit after a newer valid attempt. Previously committed sessions are never evicted by login. The ten-session cap counts all active sessions, including sessions for the same Desktop installation; when the cap is reached, login returns HTTP 409 and leaves existing sessions untouched. The owner can explicitly reclaim capacity with the password-authenticated `/auth/sessions/recover` endpoint. Password-authenticated `/auth/sessions/recover` is non-idempotent too; clients must not automatically retry it after a lost response. Expired/revoked rows are cleaned on a successful login. These are private Stage 1 Core Lite loopback endpoints and do not alter frozen Contracts v1 or the Stage 2 server-facing Contracts v2. Pairing challenges are capped at five simultaneously active codes, and device-management reads have bounded admission before executor work is queued. Pairing codes are stored only as hashes; if the creation response is lost, a retry creates a new code. The owner can retire all unconsumed challenges with `POST /devices/pairing/cancel`; otherwise an unacknowledged challenge expires within five minutes. Owner-authorized pairing creation, approval and revocation revalidate the owner session after acquiring the SQLite writer lock; session revocation and expiry therefore serialize with trust changes. Unauthenticated signed claims use a separate bounded admission lane and executor from owner-controlled device revocation. Claim signatures are checked before the SQLite writer lock is taken, then pairing state is re-read under the lock so expiry, cancellation and competing claims remain authoritative. Owner mutation requests (pairing creation/cancellation, approval and revocation) pass a bounded asynchronous session preflight before acquiring owner-only body-read slots; the preflight never performs SQLite work on the ASGI event loop. Invalid or unauthenticated requests cannot occupy the reserved owner mutation lanes. Revocation has its own admission, preflight and worker lanes, isolated from pairing preflight saturation. Device reads use a separate bounded admission and worker lane, so local device traffic cannot queue unbounded identity work or occupy the existing owner-authentication workers. The packaged Tauri supervisor now generates a fresh 256-bit setup token and a separate 256-bit Core-identity secret with the operating-system CSPRNG, delivering both to Core through a one-shot stdin pipe. Core stores them in mutable byte buffers; the setup token is zeroized after setup or at startup if an owner already exists, and the identity secret is zeroized on shutdown. `GET /auth/setup/status` exposes only the owner-initialized flag. Before sending any setup token, password or bearer credential, the Rust bridge proves the listener is the actual Core process with a fresh HMAC-SHA256 challenge on the same TCP connection; a replacement local listener cannot capture credentials. Tauri IPC commands proxy setup, login, session checks and logout without returning bearer tokens to JavaScript. The setup and identity secrets are briefly present in supervisor and Core memory; the bearer session token remains Rust-only. Credential-bearing request buffers are zeroized, and the cached session is revoked during normal shutdown. The React owner setup/login/recovery gate is integrated in `apps/mother-desktop/src/App.tsx`; full owner-PC end-to-end UX acceptance remains pending. The local device-management API now exposes `POST /devices/pairing` (owner session required), `POST /devices/pairing/cancel` (owner-authorized cancellation of all unconsumed challenges), `POST /devices/claim` (one-time code plus Ed25519 proof of possession), `GET /devices`, `POST /devices/{device_id}/approve`, `POST /devices/{device_id}/revoke` and `GET /devices/{device_id}/events`. Device listing uses stable keyset pagination with `limit` (default 50, maximum 100) and an opaque `cursor`; the response returns `next_cursor` only when another page exists. Device list and event reads revalidate the owner session inside the same SQLite read transaction as the returned data. Claims enter `pending`; only the owner can approve or revoke them. Device lists/events never expose public-key bytes, and pairing responses are marked `Cache-Control: no-store`. The owner/admin device-management routes remain loopback-only. Separately, the optional TLS Bridge exposes only the following remote surface: POST /bridge/v1/pairing/claim; POST /bridge/v1/devices/{device_id}/session/challenge; POST /bridge/v1/session for one-use Ed25519 proof exchange; GET /bridge/v1/session for the presented session's own status; POST /bridge/v1/session/renew/challenge; POST /bridge/v1/session/renew for proof-bound token rotation; and POST /bridge/v1/session/logout. Device sessions are short-lived (15 minutes), renewal requires a fresh signature, and the only default scope is device:session:self; no business-operation permissions are granted. The remote boundary enforces TLS, host/port/origin/framing/body validation, bounded admission and non-cacheable responses. The listener remains disabled in the packaged Desktop launch path until explicit Bridge configuration is securely forwarded; the default owner/admin control endpoint remains loopback-only. Android QR scanning, protected installation-key generation/storage, signed claim/session client, use of TLS pinning in an actual Android network client, business-operation Bridge endpoints and offline sync remain unimplemented. Task execution, agent orchestration, memory and automated backup/restore remain outside this slice. The optional llama.cpp Model Router adapter is disabled by default and does not provide a runtime or model weights.

## Optional local llama.cpp adapter

Core Lite remains fully usable with no model runtime. The default Model Router is
`DisabledModelRouter`; no model is downloaded, bundled, selected automatically
or started by Core.

An owner may opt in to an already installed local `llama-server` by setting
these environment variables in the Windows Mother process before starting
Desktop:

- `GLAFIRA_LLAMA_CPP_URL=http://127.0.0.1:8080` (the only accepted host is
  literal IPv4 loopback; an optional `/v1` suffix is accepted).
- `GLAFIRA_LLAMA_CPP_MODEL=local-model` (optional; default shown).
- `GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS=120` (optional; integer from 1 to 600).

The Desktop supervisor forwards only these three explicit, non-secret values
into Core Lite; its normal environment isolation remains in force. Start
`llama-server` bound to `127.0.0.1` only (for example, with
`--host 127.0.0.1`); the adapter cannot inspect or constrain the server's own
listener binding, so do not expose it on LAN or public interfaces. Core
disables proxy use and redirects, checks `/health` before each request and
uses the local OpenAI-compatible `/v1/chat/completions` endpoint with bounded
request/response sizes. DNS names, LAN/public addresses, URL credentials,
non-HTTP schemes and external endpoints are rejected. If the runtime is absent
or unhealthy, model-backed work returns a normalized unavailable/timeout
error; Core does not fall back to a cloud provider. Prompts and completions
are not logged by this adapter.

This adapter does not install llama.cpp, manage its process, download or
distribute model weights, provide chat-history storage, or prove that a
particular model fits the owner's hardware. Model provenance, license,
resource admission and real-hardware performance remain separate gates.

## Database migration and process ownership

Only one Mother Core process may use a given data directory. Before replacing or upgrading the Core runtime, the supervisor/updater must stop the existing process and wait for it to exit before the new version initializes SQLite migrations. Do not run two Core versions against the same database concurrently. Schema migrations are transactional, but this does not make mixed-version concurrent writers a supported deployment mode.

## Development

From this directory:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
$env:PYTHONPATH = "$PWD\src"
$env:GLAFIRA_DATA_DIR = "$env:LOCALAPPDATA\GLAFIRA\Mother"
python -m glafira_core
```

The lock file pins direct and transitive runtime, test, and build dependencies, including the exact setuptools backend, and includes SHA-256 hashes for the Windows/Python 3.14.11 artifacts. Windows CI installs it with `pip --require-hashes` into a clean virtual environment, runs `pip check`, tests and compile checks, then builds a wheel without resolving an unpinned isolated backend. This lock is target-specific; other OS/Python targets require their own verified artifact hashes. Update it only together with a deliberate dependency/toolchain review.

The development runner binds to loopback and selects an ephemeral high port when `GLAFIRA_CORE_PORT=0`. It prints one `mother_core_socket_bound` JSON record containing only the actual socket-bound address and port. This is not a readiness signal: database startup follows in the ASGI lifespan, and a supervisor must confirm `/health/ready` before treating the service as ready. Do not expose this development endpoint to a LAN.

## Endpoints

- `GET /health/live` — process liveness only.
- `GET /health/ready` — readiness after the SQLite schema has been initialized and queried successfully.
- `GET /auth/setup/status` — returns only `owner_initialized`; never exposes the setup token.
- `POST /auth/setup` — consumes the one-time bootstrap token and initializes the owner password.
- `POST /auth/login` — authenticates the owner; Desktop requests include the stable client ID and a random request ID, and the pending session expires after 60 seconds unless committed.
- `GET /auth/client-id` — returns the stable non-secret identity used to bind this Desktop installation's pending login attempts.
- `POST /auth/login/commit` — requires the pending bearer token and matching client ID/request ID; extends the new session without revoking any previously committed session.
- `POST /auth/login/cancel` — cancels an uncommitted pending session; if commit already succeeded, reports that state without revoking the committed token.
- `GET /auth/session` — validates the bearer and returns its remaining lifetime.
- `POST /auth/logout` — revokes the presented session.
- `POST /auth/sessions/recover` — verifies the owner password and revokes all active sessions to reclaim capacity.
- `GET /internal/bridge/challenge?nonce=...` — local-only HMAC-SHA256 process-identity proof; the secret is never returned.
- POST /bridge/v1/pairing/claim — remote TLS Bridge claim endpoint; claim remains pending until local owner approval.
- POST /bridge/v1/devices/{device_id}/session/challenge — creates a one-use device-session proof challenge for an approved device.
- POST /bridge/v1/session — exchanges a valid one-use Ed25519 proof for a short-lived device session.
- GET /bridge/v1/session — reads only the presented device session's own status.
- POST /bridge/v1/session/renew/challenge and POST /bridge/v1/session/renew — renew with fresh proof and atomically rotate the bearer token.
- POST /bridge/v1/session/logout — revokes only the presented device session.

Both endpoints reject non-loopback clients, non-loopback Host headers and unapproved browser Origins. Configured Tauri Origins receive CORS response headers and preflight support for GET and POST. Authentication preflights allow only Authorization, Content-Type and X-GLAFIRA-Setup-Token; authentication and device request bodies are capped at 16 KiB, have a bounded read deadline and are subject to a bounded concurrent-request limit. Slow bodies receive 408; excess concurrent auth requests receive 429.

## Data

The migration chain currently creates schema version 13. The SQLite schema stores durable task records, task-state events, checkpoints, lease metadata, an effect journal, operation records and tombstones. `TaskRepository` provides persistence and guarded state-transition operations for these records; it is not a task execution engine. There is no worker/dispatcher loop, remote Mother API, chat-history store or general-memory store in this slice. Operation handlers must apply domain writes and persist the terminal receipt in one transaction; stale writes must consult tombstones. Task/effect and operation records are local Core Lite foundations, not proof that the Android Bridge or full synchronization flow is implemented.

## SQLite snapshot primitive

Core Lite now provides a local SQLite snapshot primitive in `glafira_core.backup`:

- `create_sqlite_backup(source_path, backup_path)` creates a consistent snapshot using SQLite's backup API, including committed WAL content.
- `restore_sqlite_backup(backup_path, destination_path)` copies a snapshot into a new database path; it never replaces an existing database.
- Both operations verify `PRAGMA integrity_check` and return the destination path, SQLite schema version, file size and SHA-256 digest. A completed temporary file is published atomically, and an existing destination is never overwritten.
- The destination directory must already exist. Restore is deliberately limited to a new path; any later live-database replacement must be a separate supervised operation performed while Core is stopped.

This is a library primitive, not an automated backup/recovery service. It does not encrypt snapshots, manage recovery keys, retention or scheduling, upload to cloud storage, coordinate Core shutdown, or establish production RPO/RTO. No successful owner-PC restore drill is implied.

## Migration rollback boundary

SQLite migrations are forward-only. Reverting the executable does not remove owner credentials, session hashes or device-trust records, and an older Core version that does not understand schema v13 must not be started against the upgraded database. Before upgrading a real owner data directory, stop Core and preserve a consistent database backup. If a binary rollback is required, restore the pre-upgrade database snapshot while Core is stopped; never attempt to downgrade by dropping identity tables or editing `user_version` manually. Automated backup/restore packaging is a separate Stage 1/Stage 2 task and is not claimed by this PR.

## Windows executable packaging

The Windows workflow creates a self-contained **onedir** Core Lite runtime with PyInstaller. It bundles the Python 3.14.11 interpreter and the locked FastAPI/Uvicorn runtime, so the target PC does not need a separately installed Python. The build is x64 Windows only at this stage.

Windows bundling uses `packaging-requirements.lock`, installed with SHA-256 hash verification. It contains both build-only PyInstaller tooling and the exact identity runtime libraries that PyInstaller must collect into the executable; the latter are also pinned in `requirements.lock`.

### Identity runtime dependency review (2026-12-06)

| Package | Locked version | License | Role and review |
|---|---:|---|---|
| argon2-cffi | 25.1.0 | MIT | Argon2id password hashing; direct runtime dependency |
| argon2-cffi-bindings | 25.1.0 | MIT | Native Argon2 bindings; transitive runtime dependency |
| cryptography | 46.0.3 | Apache-2.0 OR BSD-3-Clause | Ed25519 proof-of-possession verification; direct runtime dependency |
| cffi | 2.1.1 | MIT-0 | Native interface required by cryptography/Argon2 bindings; upstream LICENSE says MIT No Attribution |
| pycparser | 2.23 | BSD-3-Clause | cffi parser dependency |

These exact pins and hashes are present in both the Core runtime lock and the Windows frozen-bundle lock. The frozen build collects their modules/native libraries explicitly. License metadata and source evidence are recorded in the dependency ledger; this is a metadata review, not legal advice or a claim of independent security certification.

### Exact build-tool review (2026-12-06)

| Package | Locked version | License | Role and review |
|---|---:|---|---|
| PyInstaller | 6.22.3 | GPL-2.0-or-later WITH Bootloader-exception; a small subset of files is Apache-2.0 | Mature Windows/Python 3.14.11 bundler; upstream supports Python 3.8–3.15. Its bootloader exception permits distributing generated executables under the application's license, subject to bundled runtime dependency licenses. [License](https://pyinstaller.org/en/stable/license.html) · [6.22.3 changelog](https://pyinstaller.org/en/stable/CHANGES.html) |
| altgraph | 0.17.5 | MIT | PyInstaller dependency-graph helper; build-only |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | Version/specifier parsing used by PyInstaller; build-only |
| pefile | 2024.8.26 | MIT | Windows PE inspection used during packaging; PyPI metadata declares no runtime dependencies; build-only |
| pyinstaller-hooks-contrib | 2026.10 | Apache-2.0 OR MIT | Maintained collection hooks; version satisfies PyInstaller's declared minimum |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause | Windows API compatibility layer used by PyInstaller; build-only |
| setuptools | 80.9.0 | MIT | Build backend dependency; already pinned by the Core build environment |

The exact versions and SHA-256 hash sets are recorded in docs/dependencies/dependency-ledger.csv. The License and Provenance workflow parses packaging-requirements.lock, checks exact pins and hashes, and requires the lock and ledger to match. PyInstaller is actively maintained and the 6.22.3 release supports the Python version used by this Windows build. The generated executable contains the PyInstaller bootloader and Core runtime dependencies, not the Python packaging toolchain itself.

**Supply-chain boundary:** the build downloads only hash-pinned packages. The pefile 2024.8.26 PyPI files do not publish provenance attestations; the accepted residual risk is limited to this build-only PE inspection tool and mitigated by the committed SHA-256 hashes. No packaging tool is downloaded or executed on the owner's target PC. The smoke test launches a fixed executable path with a minimal environment allowlist; GitHub runner tokens and arbitrary environment variables are not inherited.

The Windows packaging script serializes concurrent invocations with a named mutex before cleaning shared build outputs. CI starts the frozen executable with a temporary data directory, reads its loopback bind announcement, rejects redirects and proxies, polls /health/ready, and terminates the process. The resulting directory is uploaded as the seven-day GitHub Actions artifact GLAFIRA-Core-Lite-windows-x64.

The standalone artifact is also bundled into the Windows Server Desktop installer by the Tauri workflow. CI tests the packaged Core process under the Rust supervisor and builds NSIS/MSI installers. This proves packaging and local process lifecycle on the Windows CI runner; it does not enable the Android LAN Bridge or prove Android pairing/synchronization.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

A green unit suite is not evidence of Windows packaging, sidecar supervision, task execution, authentication or production security acceptance.

## Bridge incremental change feed

The Stage 1 Bridge exposes `GET /bridge/v1/changes/projects` and
`GET /bridge/v1/changes/tasks`. Cursors are opaque and domain-bound. Each
request is authorized against the current device session and live owner
shared-read grant. A cursor pins a global sequence watermark for the entire
page window, so writes arriving between pages are picked up only by the next
window and cannot be skipped. A completed page returns a cursor that the
client persists before beginning the next window.

The bounded change log retains a contiguous suffix of at most 10,000 events and
16 MiB of event payloads. An initial cursorless request, an expired cursor or
a cursor ahead of a restored Core watermark receives HTTP 410 with
`X-GLAFIRA-Resync: required`; the client must obtain a full snapshot first.
The snapshot returns live projects, live tasks, retained tombstones and
matching per-domain cursors from one SQLite read transaction. It is bounded
to 5,000 live records and an estimated 4 MiB total response, including
tombstones. Tombstones remain protected for the 90-day operation
idempotency horizon and expired tombstones may be reclaimed. An oversized
snapshot fails as a whole with HTTP 413 rather than returning a partial
baseline. Existing list/detail routes remain
unchanged.
