# Integrated Component Capabilities Audit

**Scope:** the main GLAFIRA product on `main` only: Android client, Mother Server, Mother Desktop, and their already selected dependencies. This document excludes subprojects, experimental modules, and model weights. It describes capabilities evidenced by the repository; it does not claim that deployment, production operations, or unfinished domain features are already complete.

## 1. Architecture baseline

Stage 1 is server-authoritative. Android and Mother Desktop are authenticated clients; the Mother Server owns authoritative state. The Bridge/API is the transport boundary. Client-side cache and outbox support degraded operation and later reconciliation, but never become an alternative Mother Core authority.

The current implementation must preserve the identity/authorization chain **Owner → Device → Session → Permission → Operation**, idempotent operation delivery, acknowledgements and tombstones, and explicit connectivity states. Local loopback restrictions in the current server bootstrap are deliberate: do not expose the server on a network interface until authenticated TLS Bridge and its authorization controls are integrated.

## 2. Components already integrated

### 2.1 Mother Server (FastAPI / Uvicorn)

**Repository evidence:** `apps/mother-server/src/glafira_mother_server/main.py`, `pyproject.toml`, `requirements.lock`.

Capabilities:
- FastAPI application factory with injectable database runtime for tests.
- ASGI serving through Uvicorn; explicit loopback-only host validation.
- Lifespan-managed PostgreSQL startup, migration application, and orderly shutdown.
- Separate liveness and readiness endpoints. Readiness is database-dependent; liveness is not.
- Request spans with HTTP method and path attributes.
- Optional, explicitly configured model adapter is separate from the core HTTP/database lifecycle; no model weights are fetched by the server bootstrap.

Usage sketch:

```python
from glafira_mother_server.main import create_app

app = create_app()  # production lifespan reads DATABASE_URL
# Tests can inject a fake PostgresRuntime or use connect_database=False.
# GET /health/live  -> process liveness
# GET /health/ready -> 200 only after PostgreSQL and migrations are ready
```

**Next use:** mount authenticated Bridge routers behind the server boundary; keep authorization and operation validation in server-side application services. Implement domain services against repository interfaces rather than issuing SQL from HTTP handlers. Liveness/readiness should be wired into deployment supervision without treating liveness as proof of data-plane readiness.

### 2.2 asyncpg and PostgreSQL runtime

**Repository evidence:** `postgres_runtime.py`, PostgreSQL migrations packaged by `pyproject.toml`, `requirements.lock`.

Capabilities:
- Native asynchronous PostgreSQL driver and bounded connection pool (defaults 1–10; hard maximum 20).
- Loopback-only DB endpoint validation in the current runtime.
- Startup probe, bounded command timeout, pool lifecycle, and health check.
- Serialized migration execution using a PostgreSQL advisory lock.
- SHA-256 checksum stored for each migration; a changed already-applied migration is rejected.
- Transactional application and recording of each migration.

Usage sketch:

```python
settings = PostgresSettings.from_env()
db = PostgresRuntime(settings)
await db.start()
try:
    await db.apply_migrations()
    async with db.pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "SELECT device_id, status FROM glafira.device_sessions WHERE device_id = $1",
                device_id,
            )
finally:
    await db.close()
```

The example query is illustrative; the named table is not asserted to exist in the current migration set.

**Next use:** move authoritative, multi-client domain records into PostgreSQL in controlled migrations: owner/device registrations, sessions and permission grants, operation receipts/idempotency keys, synchronization acknowledgements/tombstones, and audit events. Define repository interfaces and transaction boundaries first. Enforce owner/device/session authorization in the same transaction or service boundary as the protected operation. Keep SQLite on clients as a cache/outbox, not as the server's source of truth. Add indexes based on measured query patterns and retention policies before scaling pool sizes.

### 2.3 OpenTelemetry

**Repository evidence:** `main.py` configures SDK tracer and meter providers with service resource `service.name=glafira-mother-server`; HTTP request middleware creates server spans. The dependency lock includes OpenTelemetry API and SDK.

Capabilities:
- Distributed-trace API and SDK provider setup.
- Resource attribution by service name.
- Per-request server spans with method and URL path.
- Metrics API/provider available for application instrumentation.

Usage sketch:

```python
from opentelemetry import metrics, trace

tracer = trace.get_tracer("glafira.bridge")
meter = metrics.get_meter("glafira.bridge")
operation_counter = meter.create_counter(
    "glafira.operations.accepted",
    description="Accepted owner-authorized operations",
)

with tracer.start_as_current_span("operation.accept") as span:
    span.set_attribute("operation.kind", operation_kind)
    # validate identity, permission, idempotency, then persist
    operation_counter.add(1, {"operation.kind": operation_kind})
```

**Next use:** instrument Bridge authentication and authorization outcomes, pairing/session lifecycle, operation acceptance/rejection, idempotency replay, outbox reconciliation, PostgreSQL pool wait/usage, migration duration, and readiness failures. Use bounded-cardinality labels (operation kind, result class, client platform); never use owner IDs, device IDs, tokens, raw paths containing identifiers, or user content as metric labels. Propagate trace context across authenticated client/server requests when the Bridge protocol supports it. Configure an exporter and collector as an explicit deployment decision; the current SDK provider setup alone does not prove telemetry is exported to a backend.

### 2.4 structlog

**Repository evidence:** `main.py` configures context-variable merging, log level, UTC ISO timestamp, and JSON rendering.

Capabilities:
- Machine-readable JSON logs.
- Context-variable propagation into log records.
- Consistent severity and timestamp fields.
- Service-scoped logger.

Usage sketch:

```python
import structlog

log = structlog.get_logger("glafira.operations")
log.info(
    "operation_committed",
    operation_kind=kind,
    result="accepted",
    idempotency_replay=False,
)
```

**Next use:** emit lifecycle and security-relevant events for device pairing, session changes, permission denials, operation transitions, migration outcomes, and degraded-mode reconciliation. Bind a correlation/trace ID and safe operation classification. Redact credentials, access tokens, QR secrets, private payloads, database DSNs, and personal data. Logs are diagnostic evidence, not the authorization or audit database.

### 2.5 Tauri 2 and integrated plugins

**Repository evidence:** `apps/mother-desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `tauri.conf.json`, and the frontend package lock.

Selected plugins and intended capabilities:
- **Autostart:** controlled launch at user login; enable only with an explicit user-facing setting and clear disable path.
- **Clipboard Manager:** user-initiated copy/paste flows; never silently read or exfiltrate clipboard content.
- **Dialog:** native file/open/save and confirmation dialogs.
- **Global Shortcut:** opt-in global keyboard shortcuts, with conflict handling and unregister on shutdown.
- **Notification:** local status/operation notifications; avoid exposing sensitive content on lock screens.
- **Opener:** open validated URLs/files using the operating system; allowlist or validate destinations.
- **OS:** platform/environment information for capability selection, not as an identity proof.
- **Positioner:** window placement and tray-relative positioning.
- **Single Instance:** prevent duplicate application processes and route activation to the existing instance.
- **Store:** persist non-secret UI preferences; do not treat it as a credential vault or authoritative state store.
- **Window State:** restore safe window geometry; validate bounds and monitor changes.
- **Updater:** signed update metadata and signed release requirement in Tauri configuration.

Usage sketch (Rust builder pattern; exact plugin APIs follow the pinned plugin versions):

```rust
tauri::Builder::default()
    .plugin(tauri_plugin_dialog::init())
    .plugin(tauri_plugin_notification::init())
    .plugin(tauri_plugin_opener::init())
    .plugin(tauri_plugin_store::Builder::default().build())
    .plugin(tauri_plugin_window_state::Builder::default().build())
    .plugin(tauri_plugin_updater::Builder::new().build())
    .run(tauri::generate_context!())
    .expect("failed to run GLAFIRA Mother Desktop");
```

**Next use:** use Dialog for explicit import/export and backup selection; Store/Window State for non-sensitive preferences; Notification for non-secret completion/status events; Global Shortcut for user-configurable commands; Single Instance to serialize desktop ownership; Updater only with protected release signing keys and validated signed manifests. Apply Tauri capability/permission allowlists to every exposed plugin command. Keep secrets in the platform credential-protection layer, not Store. Validate all URLs passed to Opener. The configured updater endpoint and `requireSignedVersion` are not, by themselves, evidence that release signing keys are provisioned or a production update has been tested.

### 2.6 Windows Native dependencies and source acquisition

**Repository evidence:** Mother Desktop's Windows-target Cargo dependencies include pinned `windows-sys=0.61.2` and `rfd=0.15.4`; Cargo.lock pins crate checksums. The selected native source catalog records exact crates.io archive URLs and SHA-256 values for the Windows API binding versions required by the dependency graph, and a pinned Win32 metadata source reference.

Capabilities:
- Direct, feature-scoped Win32 API bindings for Windows security/cryptography, process/job objects, memory, and filesystem APIs.
- Native file dialogs via rfd.
- Existing desktop dependencies can use Windows APIs without introducing a separate Windows App SDK runtime.
- Source archive acquisition records archive identity, digest, extracted metadata, and license evidence.

Usage sketch:

```rust
#[cfg(windows)]
fn apply_process_job_policy(process: windows_sys::Win32::Foundation::HANDLE) {
    // Call the narrowly enabled Job Objects APIs from windows-sys.
    // Check every Win32 return value and fail closed on policy failure.
    let _ = process;
}
```

**Next use:** wrap each native API behind a small safe Rust module; keep unsafe FFI blocks narrow, validate handles and return codes, and add Windows-only tests. Use DPAPI for appropriate local secret protection only with documented key lifecycle and recovery semantics. Use Job Objects to bound/clean up child processes. Do not equate source archives with installed native runtime binaries: the selected Windows set is principally bindings/metadata source. Native build tools and OS components remain platform prerequisites supplied by the supported Windows toolchain/OS.

### 2.7 AndroidX and Android client

**Repository evidence:** `apps/android/gradle/verification-metadata.xml`, Android app source tree, and the AndroidX source acquisition catalog. The catalog is deliberately restricted to 15 coordinates already present in the Android Gradle lockfile.

Selected AndroidX source families include Activity/Activity Compose, Compose UI/runtime/foundation/Material 3/icons, Navigation Compose/runtime/common, Lifecycle runtime/runtime-compose/ViewModel, and AndroidX Core/Core KTX. These are source counterparts to dependencies already used by the app, not a proposal to add unselected Android frameworks.

Capabilities:
- Compose-native application UI and Material 3 controls.
- Activity host and Activity Result integration.
- Navigation between app destinations.
- Lifecycle-aware UI state collection.
- AndroidX Core compatibility utilities.
- Source JAR retrieval for inspection and debugging, with SHA-256 checks against Gradle verification metadata.

Usage sketch:

```kotlin
@Composable
fun SessionRoute(viewModel: SessionViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    when (state) {
        is SessionUiState.Loading -> LoadingIndicator()
        is SessionUiState.Ready -> SessionScreen(state)
        is SessionUiState.Disconnected -> OfflineStatus(state)
    }
}
```

**Next use:** keep Compose screens as projections of ViewModel state. Use lifecycle-aware collection for session and sync status. Route pairing/navigation through the app's navigation boundary. Preserve the existing Bridge TLS pinning, device identity, owner context, outbox and reconciliation boundaries; AndroidX is UI/platform infrastructure, not an authority layer. Source JARs are developer/audit artifacts; the runtime consumes Gradle-resolved AAR/JAR artifacts, verified by Gradle dependency verification.

### 2.8 Hash-verified component acquisition

**Repository evidence:** `scripts/fetch-required-components.sh`, AndroidX and Windows native acquisition scripts/workflows, Gradle verification metadata, Cargo.lock, npm package lock, Python requirements locks.

Capabilities:
- The generic shell helper accepts one HTTPS URL, a 64-hex expected SHA-256, and a simple destination filename.
- Downloads to a temporary file; restricts protocol and redirects to HTTPS; verifies SHA-256 before atomic placement under `vendor/`.
- AndroidX acquisition checks source JAR digests against committed Gradle verification metadata before publishing inventory.
- Windows source acquisition validates pinned archive digests where supplied and emits an inventory/API index.
- Native package managers use lockfiles/integrity fields for their respective ecosystems.

Usage:

```bash
scripts/fetch-required-components.sh \
  "https://downloads.example.invalid/component-1.2.3.tar.gz" \
  "<64-hex-sha256-published-out-of-band>" \
  "component-1.2.3.tar.gz"
```

The example URL and digest are placeholders, not a real artifact pin. Never run with placeholder values. Obtain the exact upstream release URL and independently established digest first.

**Next use:** add only owner-approved, currently required runtime/build artifacts. Commit immutable version, canonical HTTPS URL, digest provenance, license evidence, and acquisition tests. Fail closed on missing/malformed hashes and never replace a failed digest check with a warning. Keep large third-party binaries out of Git unless the architecture explicitly requires vendoring them. A generated inventory proves what a workflow acquired in that run; it does not prove the bytes are checked into `main` or installed on a production host.

## 3. Cross-component flows to implement

### 3.1 Authoritative operation write

1. Android/Desktop authenticates the device and establishes a server session through the Bridge.
2. Client submits an operation with stable idempotency key and the required owner/device/session context.
3. Server validates the identity chain and permission before domain mutation.
4. Domain repository executes the mutation and stores the idempotency receipt/acknowledgement in a PostgreSQL transaction.
5. OpenTelemetry span records operation classification and outcome; structlog records a redacted structured event.
6. Response returns the canonical server result and acknowledgement; client reconciles its outbox and tombstones.

### 3.2 Offline/degraded reconciliation

Client SQLite remains a bounded cache and durable outbox. On reconnection, the client sends queued operations with their original idempotency keys. Server deduplicates and authorizes each operation; client only marks it acknowledged after receiving the server's durable acknowledgement. Never promote a local cache write to server authority.

### 3.3 Desktop platform services

Tauri plugins provide narrowly scoped operating-system affordances. Plugin permissions must be limited to the commands each screen needs. Store is for preferences, not secrets; updater is for signed releases, not arbitrary package download; opener is for validated destinations; autostart and global shortcuts require explicit user control.

## 4. Observability plan

| Area | Suggested measurements | Safe dimensions |
|---|---|---|
| HTTP/Bridge | request count, latency histogram, status class | method, route template, status class |
| Auth/session | accepted/denied counts, session lifecycle latency | outcome, reason class, client platform |
| Operations | accepted/rejected/replayed counts, processing latency | operation kind, result class |
| Sync | outbox depth, age of oldest pending item, ack latency, tombstones reconciled | client platform, result class |
| PostgreSQL | pool acquisition latency, active/idle connections, query duration, readiness failures | operation class, result class |
| Migrations | duration, applied count, checksum mismatch count | migration version only where bounded |
| Desktop | updater outcome, plugin failure class, startup duration | platform, result class |

Do not label telemetry with owner/device IDs, credentials, personal data, raw payloads, or unbounded user-supplied strings. Exporter/collector configuration, retention, access control, and alert thresholds remain deployment work.

## 5. Boundaries and gaps — do not overclaim

- The current Mother Server bootstrap binds to loopback until authenticated TLS Bridge integration is complete. It is not yet a publicly exposed production server.
- PostgreSQL runtime and checksum-protected migrations exist; this document does not claim all planned domain repositories or production data have already migrated.
- OpenTelemetry SDK providers and request spans exist; a production exporter/collector and the full domain metric set still need deployment/instrumentation.
- structlog JSON configuration exists; each domain workflow still needs safe, consistent event instrumentation and redaction review.
- Tauri plugins are pinned dependencies/configuration capabilities; each command still needs explicit capability policy and end-to-end testing.
- Windows bindings/source metadata are not the same as a complete Windows runtime installer or toolchain.
- AndroidX source acquisition is not the same as checking source archives into the product or proving all device-level acceptance tests pass.
- Lockfiles and acquisition workflows establish reproducible dependency identity; they do not prove a component is installed on a target machine.
- The model adapter is optional and loopback constrained; this audit does not authorize or perform model-weight acquisition.
- No experimental catalog or subproject is part of this audit.

## 6. Engineering acceptance checklist

- [ ] Every authoritative domain repository uses PostgreSQL transactions and server-side authorization.
- [ ] Idempotency receipts, acknowledgements, and tombstones are durable and tested under retries/concurrency.
- [ ] Authenticated TLS Bridge is completed before non-loopback server exposure.
- [ ] Trace context and bounded-cardinality metrics cover auth, operation, sync, and database paths.
- [ ] Structured logs are redacted and correlated without leaking secrets or personal data.
- [ ] Tauri plugin permissions are least-privilege and tested on supported Windows versions.
- [ ] Windows FFI wrappers validate handles and return codes; native tests run on Windows.
- [ ] Android lifecycle, reconnect, outbox, and TLS pinning behavior pass device/instrumentation tests.
- [ ] Backup/restore procedures meet the project RPO/RTO targets and are exercised against PostgreSQL.
- [ ] Every downloaded artifact has a pinned source, digest provenance, license review, and pre-use verification.
