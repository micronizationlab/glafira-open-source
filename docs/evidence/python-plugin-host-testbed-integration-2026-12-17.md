# Python MCP plugin host — isolated testbed integration

**Date:** 2026-12-17
**Issue:** #1079
**Runtime package:** `apps/plugin-host`
**MCP SDK:** `mcp==2.3.0`

## Result

The existing standalone Python host now has an end-to-end testbed that launches it as a separate process over MCP stdio, discovers a signed sample tool and invokes it through the MCP SDK client. The sample manifest is signed at test time with an ephemeral Ed25519 key; no private key or real publisher trust anchor is stored in the repository.

The flow exercises:
- strict manifest schema and Ed25519 signature verification;
- trusted publisher lookup;
- entrypoint SHA-256 verification;
- explicit capability grant and closed tool input schema;
- MCP server startup, client initialization and tool discovery;
- one-shot worker subprocess request/response limits and timeout.

The test is part of `apps/plugin-host/tests` and runs in the PR Gate plugin-host test command.

## Integration boundary

- MCP SDK v2.3.0 is a runtime dependency of the separately packaged Python plugin host only.
- Mother Core, Core Lite, Desktop and Android do not acquire an MCP SDK dependency from this task.
- No TCP listener, Bridge, shared database, identity/session store, permission engine or user data is connected.
- The MCP transport is not an authorization grant. The sample capability is a test-only capability in a temporary grants file.

## Security limitation

The Python worker process is not an OS sandbox and executes under the host user's OS permissions. Signature verification proves publisher identity and verifies the signed manifest plus the declared entrypoint SHA-256; it does not verify every file in the plugin directory and does not constrain the publisher's OS access. Unknown publishers remain denied. Do not use this host for hostile third-party code or sensitive user data until platform isolation controls (Windows AppContainer/restricted token, Job Object resource limits and filesystem/network policy) are implemented and tested.
