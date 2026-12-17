# LangBot ↔ GLAFIRA MCP isolated spike

**Status:** disposable Stage 2 research fixture. This is not a production integration, does not approve LangBot or MCP for GLAFIRA, and does not change Stage 1.

## Boundary

The demo gateway is a separate Python project. It does not import glafira_core, connect to Mother Core, read a database, inspect files, access credentials, execute commands, or make outbound network requests. It exposes three deterministic read-only tools over fixed public sample data:

- demo_status
- demo_catalog
- demo_get_item(item_id)

The fixture uses the official MCP Python SDK 2.3.0 (MIT) and the v2 MCPServer API; FastMCP is not used. HTTP transport settings are passed to run(), not the server constructor. The server binds to 127.0.0.1:8765, uses MCP Streamable HTTP at /mcp and limits request bodies to 64 KiB. SDK v2 automatically enables DNS-rebinding protection for a 127.0.0.1 host. Do not override that protection or expose this fixture to a LAN/Internet. The endpoint has no application authentication because it contains no private data and is deliberately loopback-only.

## Run in a separate environment

Requirements: CPython 3.12+ and uv; CPython 3.14.11 is the recommended target.

From the repository root:

    uv sync --project experiments/langbot-mcp-spike --extra test
    uv run --project experiments/langbot-mcp-spike pytest experiments/langbot-mcp-spike/tests -q
    uv run --project experiments/langbot-mcp-spike glafira-mcp-spike

The dependency manifest is isolated under this directory. Do not install its dependencies into apps/mother-core or the Mother Desktop build environment.

Stop the gateway with Ctrl+C. Remove its generated .venv and uv.lock inside this experiment directory when the test is finished; neither is part of the production application.

## Connect a separately installed LangBot

Run LangBot as a separate application and use its MCP Client feature (not LangBot's own MCP Server):

1. Open LangBot's WebUI.
2. Go to Plugin Management → MCP Management → Add MCP Server.
3. Choose Remote.
4. Set the endpoint to http://127.0.0.1:8765/mcp.
5. Test the connection, save it, and enable it for a disposable test Chat.
6. Use the built-in Agent with a tool-capable model and ask it to list the demo catalog, then retrieve demo-001.

For this first test, run LangBot directly on the same host as the gateway. A LangBot Docker container has a different loopback interface and cannot reach the host's 127.0.0.1 endpoint. Do not solve that by exposing this unauthenticated fixture on the network.

## Manual interoperability checklist

- [ ] LangBot remote MCP connection reports connected.
- [ ] The Chat sees exactly the three demo tools.
- [ ] The Agent can list the two static sample records.
- [ ] The Agent can retrieve demo-001.
- [ ] An unknown ID returns not_found; malformed IDs return invalid_item_id.
- [ ] Stopping the gateway makes the tools unavailable; restarting it restores them.
- [ ] No real GLAFIRA account, device, session, database, key, or private data is involved.

Automated unit tests do not prove LangBot UI interoperability. Record the manual result separately.

## What this spike does not prove

- No production authentication, authorization, consent, audit, rate limiting, revocation, or multi-user isolation is implemented.
- No GLAFIRA operation API or Core MCP server is implemented.
- No Android, Desktop, Bridge, or offline synchronization integration is implemented.
- No performance, security, availability, or production-readiness claim is made.
- The prototype does not make MCP a security boundary. A future adapter must enforce GLAFIRA's own owner/device/session/permission model before any tool is callable.

## LangBot references

- LangBot MCP Client documentation: https://langbot.app/docs/en/usage/mcp/readme/
- LangBot API key authentication: https://github.com/langbot-app/LangBot/blob/master/docs/API_KEY_AUTH.md
- MCP Python SDK Streamable HTTP: https://py.sdk.modelcontextprotocol.io/run/
