# Python plugin host — isolated testbed

This testbed launches the existing `apps/plugin-host` runtime as a separate process, then connects to it with the MCP Python SDK v2.3.0 over stdio.

The smoke flow:
1. Creates a temporary plugin directory.
2. Generates an ephemeral Ed25519 test publisher key.
3. Signs a strict manifest that requests one explicit demo capability.
4. Launches the host as a subprocess.
5. Discovers and invokes `test-echo.echo` through the MCP client.
6. Verifies the response from the separate bounded worker process.

Run from the repository root after syncing the plugin-host test environment:

```sh
uv sync --project apps/plugin-host --extra test
uv run --project apps/plugin-host python -m pytest apps/plugin-host/tests -q
uv run --project apps/plugin-host python experiments/python_plugin_testbed/smoke.py
```

All files and keys are temporary. No private publisher key, real trust anchor or persistent plugin is committed.

## Boundary

The host is a standalone isolated plugin runtime, not a Mother Core runtime dependency. This testbed does not connect to Core Lite APIs, Bridge, Desktop, Android identity/session/permissions, shared databases or user data.

The Python worker subprocess is **not** an OS security sandbox. It runs with the host user's OS permissions. Only trusted publishers may be enabled; arbitrary/untrusted publisher admission remains blocked until platform sandboxing (for example Windows AppContainer/restricted token and Job Object controls) is implemented and tested.
