"""Read-only sample MCP gateway for an isolated LangBot interoperability test.

This module deliberately has no imports from GLAFIRA Core and no access to
filesystem, databases, credentials, subprocesses, or external network services.
"""

from __future__ import annotations

import re
from typing import Any

from mcp.server.mcpserver import MCPServer

_ITEMS: dict[str, dict[str, str]] = {
    "demo-001": {
        "id": "demo-001",
        "name": "Offline sample record",
        "description": "Static demonstration data; not a real GLAFIRA user or record.",
    },
    "demo-002": {
        "id": "demo-002",
        "name": "Integration test fixture",
        "description": "A second static fixture for checking tool selection and lookup.",
    },
}

_ITEM_ID = re.compile(r"^[a-z0-9-]{1,32}$")


def demo_status() -> dict[str, str]:
    """Return static status metadata for the isolated demonstration gateway."""
    return {
        "service": "glafira-mcp-spike",
        "mode": "demo-only",
        "data": "static-public-fixtures",
        "production_connected": "false",
    }


def demo_catalog() -> list[dict[str, str]]:
    """List the fixed public demonstration records."""
    return [dict(_ITEMS[key]) for key in sorted(_ITEMS)]


def demo_get_item(item_id: str) -> dict[str, Any]:
    """Return one fixed sample record; arbitrary IDs and queries are not executed."""
    if not isinstance(item_id, str) or not _ITEM_ID.fullmatch(item_id):
        return {"error": "invalid_item_id"}
    item = _ITEMS.get(item_id)
    if item is None:
        return {"error": "not_found"}
    return dict(item)


def build_server() -> MCPServer:
    """Create the MCP v2 server with only the three deterministic demo tools."""
    server = MCPServer(
        "GLAFIRA Demo Gateway",
        instructions=(
            "This is a disposable interoperability fixture. It exposes only "
            "static public sample records. It is not connected to GLAFIRA Core "
            "and must not be used for real user data or production operations."
        ),
    )
    server.tool()(demo_status)
    server.tool()(demo_catalog)
    server.tool()(demo_get_item)
    return server


def main() -> None:
    """Serve bounded Streamable HTTP on loopback only."""
    build_server().run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8765,
        stateless_http=True,
        json_response=True,
        max_request_body_size=65_536,
    )


if __name__ == "__main__":
    main()
