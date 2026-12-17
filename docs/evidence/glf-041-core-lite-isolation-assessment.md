# GLAFIRA 041 — Core Lite isolation evidence assessment

**Governing issue:** #908
**Controlling owner decision:** ADR-0011 — Windows Core Lite Profile (Accepted)
**Snapshot:** 2026-12-17
**Status:** DEV/TEST-ONLY INTENT IS ACCEPTED; RUNTIME BOUNDARY HAS AN UNRESOLVED BRIDGE-LISTENER DISCREPANCY.
**Scope:** Documentation-only inspection. No runtime, configuration, CI, packaging, Android/Windows build, persistence or authority changes.

## 1. Accepted isolation contract

ADR-0011 states that Windows Core Lite is solely a development/test harness:
- Tauri is an optional presentation/OS-integration shell, not product authority.
- Python/FastAPI Core Lite is an isolated development/test process.
- SQLite is harness-local test persistence only, not shared data authority or silent failover.
- Core Lite must not expose a product Bridge listener, accept Android production traffic or authenticate production owners/devices.
- Shared accepted operations and authoritative acknowledgements belong to the server-hosted Mother Core.
- No client may silently fall back to Core Lite.

This remains the governing owner decision. This assessment does not amend ADR-0011.

## 2. Source evidence — local control plane

Current `config.py`:
- accepts only `GLAFIRA_CORE_PROFILE=local`;
- fixes `GLAFIRA_CORE_HOST` to `127.0.0.1`;
- defaults the Core HTTP port to an ephemeral port unless explicitly configured;
- derives a local `mother-core.sqlite3` path under the configured data directory.

Current `app.py` middleware:
- local-control requests must originate from a loopback client and use a loopback Host header;
- requests that do not qualify for the separately classified Bridge path are rejected with `Local access only`;
- the local liveness/readiness routes report the local profile and SQLite storage.

These controls support a loopback-only local control plane. They do not by themselves prove that every process launched from the Desktop shell is isolated from every production credential or data path.

## 3. Material discrepancy — optional non-loopback Bridge listener

The same current `config.py` also accepts an explicit `GLAFIRA_BRIDGE_HOST` when it is a specific non-loopback IPv4 address. If configured, it requires:
- an absolute certificate and private-key path;
- a valid certificate/key pair covering the configured Bridge host;
- a non-zero Bridge port (default 8765).

Invalid or incomplete TLS material disables the Bridge rather than starting it without TLS.

Current `app.py` recognizes a separate remote Bridge request class. It requires HTTPS, the exact configured Host/port, no Origin header, and the Bridge-specific request path/method constraints. The app exposes a Bridge readiness route and includes the identity, operation and shared-read routers. The Android pairing client describes its claim endpoint as the existing Core Lite Bridge pairing route.

**Finding:** Core Lite is loopback-only for its local control plane, but the code also contains an opt-in non-loopback Bridge transport path. This is stronger than a purely loopback harness and is not equivalent to the ADR-0011 statement that Core Lite does not expose a product Bridge listener or accept Android production traffic. The code inspection does not establish that the opt-in listener is production-authoritative; nor does it prove that it is technically prevented from being used by a production client.

No inference is made that the optional listener is approved for production. The mismatch must be resolved explicitly before OQ-041-015 can be called fully closed.

## 4. Packaging evidence and limits

The Core Lite candidate packager `scripts/create_core_lite_candidate.py`:
- requires the source root to contain exactly the executable and its `_internal` runtime directory;
- rejects symlinks/reparse points and unexpected files;
- rejects key containers, private-key filenames, environment files, SQLite/database files, WAL/SHM files and logs from the packaged runtime tree;
- creates a deterministic manifest with per-file SHA-256 and size metadata.

The Desktop resource README says the executable and `_internal` directory are populated by the Windows packaging workflow and are not committed as binaries.

**Limits:** these checks prove properties of the candidate archive input, not runtime network isolation, credential separation, production data separation, process supervision, or inability to configure the optional Bridge listener. Excluding mutable database files from the update archive does not mean Core Lite has no local SQLite data directory.

## 5. Evidence matrix

| Requirement | Evidence | Disposition |
|---|---|---|
| Core Lite is not the shared-data authority | Accepted ADR-0011; local SQLite path; Mother Core authority contract | Owner policy fixed; runtime isolation proof partial |
| Local control API binds to loopback | `load_settings` fixes Core host to 127.0.0.1; middleware requires loopback client and Host | Source evidence available |
| No production Bridge listener | Optional non-loopback Bridge host, TLS material and Bridge routes exist | **Discrepancy — not proven** |
| No Android production traffic to Core Lite | Android client contains a Core Lite Bridge pairing route | **Not proven by source boundary** |
| No silent client fallback to Core Lite | ADR-0011 states prohibition; this source inspection does not establish all client routing behavior | Evidence gap |
| Package contains no local DB, secrets or logs | Candidate packager rejects these file classes | Packaging input gate evidence available |
| Runtime state cannot be promoted to production authority | ADR-0011 says harness data is disposable; no promotion proof in this task | Evidence gap |

## 6. Required closure path

1. Preserve ADR-0011's accepted rule: Core Lite is dev/test-only and cannot become production authority or fallback.
2. Resolve the optional Bridge-listener discrepancy with an explicit owner decision: either disable/remove non-loopback Bridge exposure from the Core Lite profile, or define a strictly development-only, separately isolated test mode and prove it cannot authenticate production identities or receive production traffic.
3. Add focused configuration and middleware tests for the chosen boundary. Do not run Android or Windows builds as part of this evidence task.
4. Prove client routing has no silent fallback to Core Lite using source-level tests or existing contract tests; do not broaden into Android Ed25519 compatibility.
5. Keep SQLite as harness-only candidate. No production database, authority, fencing, epoch or transaction model is selected here.

## 7. Non-claims

- This document does not claim OQ-041-015 is fully closed.
- It does not select or authorize a production Bridge endpoint.
- It does not select PostgreSQL, production persistence, authority/fencing or multi-instance behavior.
- It does not change the pinned identity-transition contract, ADR-0011, runtime code, configuration, CI, branch protection, required-ci, Android/Windows builds, RRS, Voice, P0/P1/P2, CANDIDATE or GAP_CODE.
- PR #899 remains Draft; 047 remains paused until 041 is complete.


## 8. Runtime boundary implemented — PR #919 merged

**Merge commit:** `f2fd6546bd846c2e00bba0e80f7f3780662074b8`
**PR:** https://github.com/micronizationlab/glafira-open-source/pull/919

The shipped Core Lite executable now enforces the accepted ADR-0011 local-only boundary:

- `load_settings()` no longer activates a non-loopback Bridge host. Legacy `GLAFIRA_BRIDGE_HOST`, `GLAFIRA_BRIDGE_PORT` and TLS certificate/key environment variables are disabled in the local profile; the returned settings contain no Bridge host, no TLS paths and port 0, with a bounded diagnostic.
- `__main__.py` creates one socket through `_bind_local_listener`, bound to the validated `127.0.0.1` host. The second non-loopback socket and TLS Uvicorn server lifecycle have been removed.
- Regression tests cover legacy configuration being disabled and the entrypoint binding exactly one loopback socket. Existing Bridge route tests are in-process TestClient fixtures only; they do not prove or start a network listener.

**CI evidence:** required-ci, Core Lite wheel/unit tests, policy-checks, Contract Compatibility and DCO all succeeded. Android APK and Tauri native build jobs were skipped; no Android or Windows build was run.

### 8.1 Android pairing path inspection (read-only)

The inspected Android pairing/session path does not choose a default Core Lite address:
- `BridgePairingClient.claim` constructs its endpoint from the explicit `payload.bridgeUrl` supplied by the scanned QR.
- `BridgeConnectionStore` persists that explicit URL and the pin as pairing metadata.
- `BridgeSessionClient` loads the saved pairing and builds requests from its stored `bridgeUrl`.

No automatic fallback to a local Core Lite endpoint was found in these inspected files. This is source-level evidence only, not an Android build or a full deployment integration test. The Android source comment still names the historical Core Lite Bridge route; the local Core Lite executable no longer exposes that route over a non-loopback listener. A server-hosted Mother Core must supply the compatible owner-approved QR endpoint and Bridge API for Stage 1 pairing.

### 8.2 Disposition

OQ-041-015 is **CLOSED FOR THE CORE LITE EXECUTABLE NETWORK-ISOLATION BOUNDARY**: the packaged entrypoint exposes only the loopback control socket, legacy remote Bridge settings cannot activate a listener, and the inspected Android pairing/session path uses an explicit QR/saved endpoint rather than a local fallback.

This does not claim that the server-hosted Mother Core deployment or end-to-end Android pairing rollout is complete. Those are separate Stage 1 integration evidence. No Android source, Ed25519 compatibility anomaly, Android/Windows build, production persistence, authority, fencing or database selection changed.
