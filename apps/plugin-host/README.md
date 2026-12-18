# GLAFIRA isolated Python MCP plugin host

**Status:** v1 standalone runtime, exercised end-to-end by the isolated Python plugin testbed. It is separately deployable and is not a Mother Core runtime dependency. It is not connected to Mother Core, Desktop, Android, Bridge, identity storage or user data.

## What it does

- Runs the official MCP Python SDK v2.3.0 server over **stdio** by default.
- Discovers plugin folders containing a signed, versioned `manifest.json`.
- Verifies Ed25519 signatures against a local publisher trust store.
- Requires explicit per-plugin capability grants; an untrusted, disabled or over-privileged plugin is not exposed.
- Starts a fresh Python child process for each tool invocation, with isolated interpreter mode, a minimal environment, a temporary working directory, a five-second timeout and bounded request/response payloads.
- Records allowlisted audit metadata only. Tool arguments, results, secrets, paths and exception text are not written to audit events.

## Install and run

From the repository root:

    uv sync --project apps/plugin-host --extra test
    uv run --project apps/plugin-host python -m pytest apps/plugin-host/tests -q
    uv run --project apps/plugin-host glafira-plugin-host --plugins ./plugin-data --trust-store ./trust-store.json --grants ./grants.json

The host uses stdio. Do not expose it through a network transport or connect it to Mother Core. Trust store and grants are operator-controlled local files; protect them with OS file permissions.

## Plugin layout

    plugin-data/
      sample-reader/
        manifest.json
        worker.py

A manifest has exactly these fields: `manifest_version`, `plugin_id`, `publisher_id`, `version`, `entrypoint`, `entrypoint_sha256`, `requested_capabilities`, `tools`, `signature`. The `entrypoint_sha256` field is the lowercase SHA-256 digest of the worker file. The Ed25519 signature is base64 over canonical UTF-8 JSON (sorted keys, compact separators) with the `signature` field omitted. The publisher public key is base64 in the trust store. The host rejects unknown fields, unsafe paths, unsupported schema types, unknown publishers, invalid signatures and ungranted capabilities.

Each tool declares a closed JSON object schema. v1 supports required string, integer and boolean parameters only. Tool names are exposed as `plugin-id.tool_name`.

A worker reads one JSON object from stdin:

    {"tool":"read_status","arguments":{}}

It writes exactly one JSON object to stdout:

    {"result":{"status":"ok"}}

Diagnostics must go to stderr. Workers must not write additional stdout lines.

## End-to-end testbed

The repository includes `experiments/python_plugin_testbed/smoke.py`, which generates an ephemeral signed sample plugin, launches this host as a separate process over MCP stdio, discovers the tool through the SDK client and invokes it. The test is included in `apps/plugin-host/tests` and runs in PR Gate. See `docs/evidence/python-plugin-host-testbed-integration-2026-12-17.md`.

## Security boundary and limitations

This is a real host process with a separate child process per invocation, not an in-process extension loader. The child does not inherit the parent's environment or working directory, and it is started with Python isolated mode. The worker request/response and execution time are bounded.

**Important limitation:** subprocess separation is not a complete OS security sandbox. POSIX workers run in a dedicated session; on systems exposing waitid(WNOWAIT), the host terminates the process group on normal exit before reaping the group leader. On POSIX systems without that API, normal-exit descendant cleanup is not guaranteed, but timeout and output-overflow cleanup still terminate the group before reaping. The host terminates registered worker groups on SIGTERM and kills immediately on output overflow so a blocked stdin write cannot hang. On Windows, workers are created suspended, assigned to a kill-on-close Job Object, and only then resumed; normal exit, timeout, output overflow and host shutdown terminate remaining descendants through the Job Object. If Job Object assignment or primary-thread resume fails, the worker is terminated and execution fails closed. Windows Job Objects provide process-tree lifecycle containment, not a complete sandbox. The host still does not enforce a distinct OS identity, filesystem ACL allowlist, network egress filter, CPU/memory quota or child-process prohibition outside the assigned Job Object. A plugin worker therefore runs with the host user's OS permissions and must be treated as trusted code even after signature verification. Do not install unknown publishers or use this host for hostile third-party code or sensitive data. Additional OS sandbox controls remain required before untrusted plugins are admitted.

MCP is transport and tool invocation only. It does not authorize a plugin, grant capabilities or provide a sandbox. No plugin tool is a Mother Core operation. No Mother Core connection or authority is implemented.
