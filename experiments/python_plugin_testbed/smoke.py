"""End-to-end MCP stdio smoke test for the isolated Python plugin host."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from mcp import ClientSession, StdioServerParameters, stdio_client

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_SOURCE = REPO_ROOT / "apps" / "plugin-host" / "src"


def _canonical_payload(document: dict[str, Any]) -> bytes:
    unsigned = {key: value for key, value in document.items() if key != "signature"}
    return json.dumps(
        unsigned,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _write_signed_fixture(root: Path) -> tuple[Path, Path, Path]:
    plugin_dir = root / "plugins" / "test-echo"
    plugin_dir.mkdir(parents=True)
    worker = (
        "import json, sys\n"
        "request = json.loads(sys.stdin.readline())\n"
        "message = request['arguments']['message']\n"
        "print(json.dumps({'result': {'echo': message}}, separators=(',', ':')))\n"
    ).encode("utf-8")
    (plugin_dir / "worker.py").write_bytes(worker)

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    manifest: dict[str, Any] = {
        "manifest_version": 1,
        "plugin_id": "test-echo",
        "publisher_id": "ephemeral-test-publisher",
        "version": "1.0.0",
        "entrypoint": "worker.py",
        "entrypoint_sha256": hashlib.sha256(worker).hexdigest(),
        "requested_capabilities": ["demo.echo"],
        "tools": [
            {
                "name": "echo",
                "description": "Return the supplied message from a one-shot worker.",
                "capability": "demo.echo",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "Message to echo.",
                        }
                    },
                    "required": ["message"],
                    "additionalProperties": False,
                },
            }
        ],
        "signature": "",
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(_canonical_payload(manifest))
    ).decode("ascii")
    (plugin_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    trust_store = root / "trust-store.json"
    trust_store.write_text(
        json.dumps({"ephemeral-test-publisher": base64.b64encode(public_key).decode("ascii")}),
        encoding="utf-8",
    )
    grants = root / "grants.json"
    grants.write_text(
        json.dumps({"test-echo": ["demo.echo"]}),
        encoding="utf-8",
    )
    return root / "plugins", trust_store, grants


async def run_smoke() -> dict[str, Any]:
    """Start a fresh host process, discover the signed tool and invoke it over stdio."""
    with tempfile.TemporaryDirectory(prefix="glafira-python-plugin-testbed-") as temporary:
        root = Path(temporary)
        plugin_root, trust_store, grants = _write_signed_fixture(root)
        parameters = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "glafira_plugin_host.server",
                "--plugins",
                str(plugin_root),
                "--trust-store",
                str(trust_store),
                "--grants",
                str(grants),
            ],
            env={"PYTHONPATH": str(PLUGIN_SOURCE), "PYTHONUTF8": "1"},
            cwd=REPO_ROOT,
        )
        async with stdio_client(parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = {tool.name for tool in tools.tools}
                if "test-echo.echo" not in names:
                    raise AssertionError(f"expected signed sample tool, received {sorted(names)}")
                result = await session.call_tool(
                    "test-echo.echo",
                    {"message": "GLAFIRA isolated plugin host is running"},
                )
                if result.is_error:
                    raise AssertionError("MCP tool invocation returned an error")
                payload = result.model_dump(mode="json", by_alias=True, exclude_none=True)
                if "GLAFIRA isolated plugin host is running" not in json.dumps(payload):
                    raise AssertionError(f"unexpected plugin result: {payload}")
                return {
                    "server": "standalone Python MCP plugin host",
                    "transport": "stdio",
                    "discovered_tool": "test-echo.echo",
                    "worker": "separate bounded subprocess",
                    "result": payload,
                    "mother_core_connected": False,
                }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_smoke()), indent=2, sort_keys=True))
