"""MCP SDK v2 server for the separately deployed isolated plugin host."""

from __future__ import annotations

import argparse
import inspect
import json
import os
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from .audit import AuditSink
from .registry import PluginRegistry, RegistryError
from .worker import WorkerError, install_worker_shutdown_handlers, invoke_worker

def validate_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> None:
    if not isinstance(arguments, dict) or set(arguments) != set(schema["properties"]):
        raise ValueError("tool arguments do not match the declared schema")
    for name, spec in schema["properties"].items():
        value = arguments[name]
        expected = spec["type"]
        if expected == "string" and (not isinstance(value, str) or len(value) > 4096):
            raise ValueError("tool string argument is invalid")
        if expected == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
            raise ValueError("tool integer argument is invalid")
        if expected == "boolean" and not isinstance(value, bool):
            raise ValueError("tool boolean argument is invalid")


def build_server(registry: PluginRegistry, audit: AuditSink | None = None) -> MCPServer:
    audit = audit or AuditSink()
    server = MCPServer(
        "GLAFIRA Isolated Plugin Host",
        instructions=(
            "Separately deployed plugin host. Tools are deny-by-default and "
            "execute in child processes. This service is not connected to Mother Core."
        ),
    )
    for plugin in registry.plugins():
        for tool in plugin.manifest.tools:
            if tool.capability not in plugin.granted_capabilities:
                continue
            properties = tool.input_schema["properties"]
            parameters = [
                inspect.Parameter(
                    name,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    annotation={"string": str, "integer": int, "boolean": bool}[spec["type"]],
                )
                for name, spec in properties.items()
            ]

            def make_handler(plugin_id: str, tool_name: str, input_schema: dict[str, Any]):
                def handler(**kwargs: Any) -> dict[str, Any]:
                    validate_arguments(input_schema, kwargs)
                    correlation_id = os.urandom(16).hex()
                    selected, _descriptor = registry.get_tool(plugin_id, tool_name)
                    try:
                        result = invoke_worker(selected.entrypoint, selected.directory, tool_name, kwargs)
                        encoded = json.dumps(result, separators=(",", ":")).encode("utf-8")
                        if len(encoded) > 65_536:
                            raise WorkerError("plugin result exceeds the size limit")
                        audit.record(
                            plugin_id=selected.manifest.plugin_id,
                            version=selected.manifest.version,
                            tool=tool_name,
                            outcome="success",
                            correlation_id=correlation_id,
                        )
                        return {"ok": True, "result": result, "correlation_id": correlation_id}
                    except (WorkerError, RegistryError, ValueError):
                        audit.record(
                            plugin_id=selected.manifest.plugin_id,
                            version=selected.manifest.version,
                            tool=tool_name,
                            outcome="failed",
                            correlation_id=correlation_id,
                        )
                        return {"ok": False, "error": "plugin_execution_failed", "correlation_id": correlation_id}
                return handler

            handler = make_handler(plugin.manifest.plugin_id, tool.name, tool.input_schema)
            handler.__name__ = f"{plugin.manifest.plugin_id.replace('-', '_')}__{tool.name}"
            handler.__doc__ = tool.description
            handler.__signature__ = inspect.Signature(parameters, return_annotation=dict[str, Any])
            server.tool(name=f"{plugin.manifest.plugin_id}.{tool.name}", description=tool.description)(handler)
    return server


def main() -> None:
    install_worker_shutdown_handlers()
    parser = argparse.ArgumentParser(description="Run the isolated GLAFIRA Python MCP plugin host")
    parser.add_argument("--plugins", type=Path, required=True, help="directory containing signed plugin folders")
    parser.add_argument("--trust-store", type=Path, required=True, help="JSON mapping publisher IDs to base64 Ed25519 public keys")
    parser.add_argument("--grants", type=Path, required=True, help="JSON mapping plugin IDs to granted capability arrays")
    args = parser.parse_args()
    trust_document = json.loads(args.trust_store.read_text(encoding="utf-8"))
    grant_document = json.loads(args.grants.read_text(encoding="utf-8"))
    if not isinstance(trust_document, dict) or not isinstance(grant_document, dict):
        raise SystemExit("trust store and grants must be JSON objects")
    import base64
    trusted = {key: base64.b64decode(value, validate=True) for key, value in trust_document.items()}
    if any(len(key_bytes) != 32 for key_bytes in trusted.values()):
        raise SystemExit("publisher public keys must be Ed25519 keys")
    grants = {}
    for plugin_id, capabilities in grant_document.items():
        if (
            not isinstance(plugin_id, str)
            or not isinstance(capabilities, list)
            or any(not isinstance(item, str) for item in capabilities)
            or len(capabilities) != len(set(capabilities))
        ):
            raise SystemExit("capability grants must map plugin IDs to unique string arrays")
        grants[plugin_id] = set(capabilities)
    registry = PluginRegistry(args.plugins, trusted_publishers=trusted, capability_grants=grants)
    build_server(registry).run(transport="stdio")


if __name__ == "__main__":
    main()
