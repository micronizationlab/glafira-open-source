# ADR-0023: Owner-managed local Model Router settings

- **Status:** Accepted for Stage 1 implementation
- **Date:** 2026-12-14
- **Related issue:** #483
- **Depends on:** merged PR #475 (loopback-only llama.cpp adapter and CoreSupervisor environment boundary)

## Context

The local llama.cpp adapter already exists in Core Lite, and its Rust ModelEnvironment validates the endpoint as literal IPv4 loopback. The Desktop supervisor already owns Core Lite startup, readiness and bounded restart/rollback. The Desktop already has an owner-authenticated Bridge settings surface and a shared navigation entry for AI models. The missing block was an owner-facing persisted settings flow; adding another adapter or an independent HTTP client would duplicate existing code and weaken the boundary.

## Decision

- Reuse the existing ModelEnvironment validation and allowlisted environment forwarding from PR #475.
- Reuse CoreSupervisor startup, readiness and bounded restart/rollback. Persisted settings are loaded before Core Lite startup and applied only to the supervised Core Lite process.
- Reuse the existing owner-session command guard, serialized auth operation and active-generation guard. Settings changes are rejected during Bridge lifecycle operations or an active model generation.
- Store only schema version, enabled flag, loopback port, model identifier and bounded timeout in the Tauri per-user app config directory. No API key, token, custom host, arbitrary path, prompt or response is stored.
- Use the existing atomic pending-record replacement helper rather than introducing a new file-write library. The settings store adds bounded size, strict serde schema, unknown-field rejection, symlink/reparse checks and safe temporary-file handling.
- Add an owner-authenticated Core Lite health endpoint. It sends only a GET to the configured loopback health URL and never submits a prompt. The UI requires an explicit owner click to run the health check.
- A newly saved enabled configuration is shown as not ready until the owner explicitly checks the runtime and Core Lite reports ready. Disabled, unavailable, not-ready and error are distinct states.
- The default remains disabled. No automatic cloud, Ollama, DNS, LAN or public endpoint fallback is allowed.

## Reuse-first evaluation

| Capability | Reused block | Integration |
|---|---|---|
| Endpoint validation and environment allowlist | ModelEnvironment from PR #475 | Extended with a constructor from persisted settings; no duplicate URL parser |
| Process restart/readiness/rollback | CoreSupervisor | Extended to preserve the model environment across ordinary restarts and to rollback a failed settings restart |
| Owner authorization and serialization | Existing Tauri owner command guards | Used for get/save/health; settings changes also block active generation and Bridge lifecycle work |
| Atomic file replacement | Existing commit_pending_recovery_record helper | Reused for the per-user settings file |
| Desktop settings visual language | Existing Bridge settings panel classes and navigation | Same existing panel/status conventions; no new UI framework or component library |
| Runtime adapter and HTTP client | Existing Core Lite LlamaCppRouter | Health probe uses the same loopback-only opener; no second HTTP client |

## Alternatives considered

- **Manual environment variables:** rejected because the owner should not edit process environment or restart manually, and the active runtime must be managed by the Desktop supervisor.
- **Tauri key-value store plugin:** rejected because it would add a persistence dependency and a separate UI-facing access path; the owner-authenticated Tauri command remains the only mutation boundary.
- **Custom endpoint field or generic URL parser:** rejected; a fixed 127.0.0.1 host and numeric port are narrower and reuse the existing validator.
- **Automatic health probing on screen load or save:** rejected; the owner explicitly initiates the health check, and saving never claims readiness.
- **Cloud/Ollama fallback:** rejected by the Stage 1 local-only model boundary.
- **A new HTTP client in Desktop:** rejected; Core Lite owns the adapter connection and its loopback restrictions.

## Failure and recovery behavior

- Missing settings file means disabled defaults.
- Corrupt, oversized, unknown-version, linked or reparse-point settings fail closed to disabled at startup and are surfaced to the owner. Saving a valid replacement uses atomic replacement.
- A failed Core restart restores the previous model environment when possible. If persistence fails after restart, the previous environment is restarted before returning an error.
- A health-check failure never enables the adapter and invalidates any previously displayed ready state.
- Core Lite remains usable when the adapter is disabled, unavailable or not installed.

## Verification and limits

Rust tests cover default-disabled settings, strict schema, size bounds, symlink rejection, atomic persistence and fixed loopback environment forwarding. Python tests cover owner-only health access, status distinctions and probes without generation. Desktop tests cover parsing, validation and status rendering. No llama.cpp binary, model weights, API key or external provider is installed or downloaded by this task. Physical-device performance and model quality are not claimed.
